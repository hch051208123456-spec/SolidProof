"""Dimensioned boolean and joint checks. Coordinates and tolerances are millimetres."""
import json
import math
import argparse
from pathlib import Path
import numpy as np
from manifold3d import Manifold as Solid, Mesh64, Error, OpType


def require(condition, message):
    if not condition:
        raise ValueError(message)


def check_body(b, name):
    require(b.status() == Error.NoError and not b.is_empty(), f"{name}: invalid/empty")
    require(math.isfinite(b.volume()) and b.volume() > 0, f"{name}: orientation/volume")
    return b


def as_mesh(b):
    q = b.to_mesh64()
    return {"vertices": q.vert_properties[:, :3].tolist(), "faces": q.tri_verts.tolist()}


def mesh_body(record):
    v = np.asarray(record["vertices"], dtype=np.float64)
    f = np.asarray(record["faces"])
    require(v.ndim == 2 and v.shape[1] == 3 and np.isfinite(v).all(), "invalid vertices")
    require(f.ndim == 2 and f.shape[1] == 3 and f.dtype.kind in "iu", "need triangle indices")
    require(f.min() >= 0 and f.max() < len(v), "face index out of range")
    require(len(np.unique(f)) == len(v), "unreferenced vertex")
    require(len(np.unique(v, axis=0)) == len(v), "duplicate coordinates")
    require(len(np.unique(np.sort(f, axis=1), axis=0)) == len(f), "duplicate triangle")
    e = np.concatenate((f[:, [0, 1]], f[:, [1, 2]], f[:, [2, 0]]))
    _, counts = np.unique(np.sort(e, axis=1), axis=0, return_counts=True)
    require((counts == 2).all() and len(np.unique(e, axis=0)) == len(e),
            "open, nonmanifold or inconsistent winding")
    t = v[f]
    area2 = np.linalg.norm(np.cross(t[:, 1]-t[:, 0], t[:, 2]-t[:, 0]), axis=1)
    require((area2 > 0).all(), "collapsed triangle")
    return Solid(Mesh64(v.copy(), f.astype(np.uint64)))


def distance(a, b):
    # Any two points on these solids are closer than the combined box diagonal + 1 mm.
    coords = np.array([a.bounding_box(), b.bounding_box()]).reshape(-1, 3)
    limit = float(np.linalg.norm(np.ptp(coords, axis=0))) + 1.0
    return a.min_gap(b, limit)


def evaluate(doc):
    bodies, metrics, tests, meshes = {}, {}, [], {}
    require(doc.get("units") == "mm", "flatten transforms and convert to mm first")
    require(doc.get("parts"), "no solids")
    for p in doc["parts"]:
        name = p["id"]
        require(name and name not in bodies, f"duplicate id {name}")
        if "box" in p:
            require(len(p["box"])==3 and all(x > 0 for x in p["box"]), "invalid box")
            b = Solid.cube(p["box"])
        elif "cylinder" in p:
            radius, height, segments = p["cylinder"]
            require(radius > 0 and height > 0 and isinstance(segments, int) and segments >= 3,
                    "cylinder expects radius, height, segment count")
            b = Solid.cylinder(height, radius, radius, segments)
        elif "vertices" in p:
            b = mesh_body(p)
        else:
            pieces = [bodies[k] for k in p["union"]]
            require(pieces, "empty union")
            b = Solid.batch_boolean(pieces, OpType.Add)
            for tool in p.get("subtract", []):
                b = b - bodies[tool]
        b = check_body(b.translate(p.get("origin", [0, 0, 0])), name)
        bodies[name] = b
        chunks = b.decompose()
        v = b.to_mesh64()
        d = v.vert_properties[v.tri_verts]
        edges = np.linalg.norm(d - np.roll(d, 1, axis=1), axis=2)
        area = np.linalg.norm(np.cross(d[:, 1]-d[:, 0], d[:, 2]-d[:, 0]), axis=1)
        metrics[name] = dict(volume_mm3=b.volume(), pieces=len(chunks), shortest_mm=float(edges.min()),
                             min_altitude_mm=float((area/edges.max(axis=1)).min()))
        tests.append({"name": name, "ok": len(chunks) == p.get("pieces", 1)})
        if p.get("export"):
            meshes[name] = as_mesh(b)
            check_body(mesh_body(meshes[name]), name)
    for t in doc.get("checks", []):
        a = bodies[t["a"]]
        mode = t["type"]
        result = {"name": t["name"], "type": mode}
        if mode == "ray":
            require(np.linalg.norm(np.subtract(t["end"], t["start"])) > 0, "empty ray")
            n = len(a.ray_cast(t["start"], t["end"]))
            result.update(hits=n, ok=n == t["hits"])
        elif mode in ("seat", "lap", "clearance", "keepout"):
            b = bodies[t["b"]]
            vol = (a ^ b).volume()
            result.update(overlap_mm3=vol)
            if mode == "lap":
                require(t["min_mm3"] > 0, "set a positive overlap")
                result.update(ok=vol >= t["min_mm3"])
            elif mode == "keepout":
                require(t["max_mm3"] >= 0, "set a nonnegative volume limit")
                result.update(ok=abs(vol) <= t["max_mm3"])
            elif mode == "clearance":
                require(0 < t["min_mm"] <= t["max_mm"], "invalid clearance")
                gap = distance(a, b)
                result.update(gap_mm=gap, ok=t["min_mm"] <= gap <= t["max_mm"])
            else:
                tol = t["max_gap_mm"]
                require(tol >= 0 and t["min_probe_mm3"] > 0 and t["max_overlap_mm3"] >= 0, "invalid tolerances")
                gap = distance(a, b)
                trial = (a.translate(t["probe_mm"]) ^ b).volume()
                result.update(gap_mm=gap, trial_mm3=trial,
                              ok=gap <= tol and abs(vol) <= t["max_overlap_mm3"]
                              and trial - vol >= t["min_probe_mm3"])
        else:
            raise ValueError(f"unknown check {mode}")
        tests.append(result)
    from interfaces import evaluate_routes
    edges, routes = evaluate_routes(doc, bodies, {k:v["pieces"] for k,v in metrics.items()})
    return dict(ok=all(item["ok"] for item in tests+edges+routes), units="mm",
                metrics=metrics, tests=tests, meshes=meshes, interfaces=edges, routes=routes,
                route_scope="explicit_only" if routes else "not_checked")


if __name__ == "__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("input", type=Path)
    parser.add_argument("--out", type=Path)
    parser.add_argument("--plan", type=Path, help="Additional interfaces and routes for an extracted model")
    args=parser.parse_args()
    try:
        doc=json.loads(args.input.read_text(encoding="utf-8-sig"))
        if args.plan:
            plan=json.loads(args.plan.read_text(encoding="utf-8-sig"))
            require(plan.get("interfaces") and plan.get("routes"), "plan must name interfaces and routes")
            require(not (set(plan)-{"interfaces","routes","sha256"}), "unknown plan fields")
            if doc.get("sha256"):
                require(plan.get("sha256")==doc["sha256"], "plan must match extracted SKP hash")
            for k in ("interfaces","routes"):
                doc.setdefault(k,[]).extend(plan[k])
        result=evaluate(doc)
        if doc.get("sha256"):
            result["sha256"]=doc["sha256"]
    except (KeyError, ValueError, TypeError, RuntimeError, IndexError) as exc:
        result={"ok": False, "error": str(exc)}
    data=json.dumps(result, ensure_ascii=False, indent=2, allow_nan=False)
    if args.out:
        with args.out.open("x", encoding="utf-8") as output:
            output.write(data)
    else:
        print(data)
    raise SystemExit(0 if result["ok"] else 1)
