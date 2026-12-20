"""Named interfaces. Paths are explicit ordered walks, not spatial coincidence graphs."""
import math
import numpy as np
from manifold3d import Manifold as Solid, Error

PASS, BREAK, JOINT, UNKNOWN = "通过", "缺接", "设计留缝", "证据不足"


def positive(v):
    return isinstance(v, (int, float)) and math.isfinite(v) and v > 0


def valid(b):
    if b.status() != Error.NoError:
        raise ValueError(str(b.status()))
    return b


def local_clip(body, window):
    box = np.asarray(window, dtype=float)
    if box.shape != (6,) or not np.all(np.isfinite(box)) or not np.all(box[3:] > box[:3]):
        raise ValueError("invalid window_mm")
    return valid(body ^ Solid.cube(box[3:]-box[:3]).translate(box[:3]))


def measure(a, b):
    bounds = np.array([a.bounding_box(), b.bounding_box()]).reshape(-1,3)
    limit = float(np.linalg.norm(np.ptp(bounds, axis=0))) + 1
    vol = valid(a ^ b).volume()
    if not math.isfinite(vol) or vol < -1e-5:
        raise ValueError("invalid intersection volume")
    overlap = max(0., vol)
    gap = 0. if overlap > 1e-6 else float(a.min_gap(b, limit))
    if not math.isfinite(gap) or gap < 0 or gap >= limit:
        raise ValueError("invalid minimum distance")
    area = None
    if overlap <= 1e-6 and gap <= 1e-7:
        # For disjoint interiors only, erased face area appears twice on the separate solids.
        area = max(0., (a.surface_area()+b.surface_area()-valid(a+b).surface_area())/2)
    return dict(gap_mm=gap, overlap_mm3=overlap, area_mm2=area)


def interface(t, bodies, piece_counts):
    result = {k: t.get(k) for k in ("id","a","b","window_mm","intent","evidence","position")}
    result.update(gap_mm=None, overlap_mm3=None, area_mm2=None)
    def done(status, reason):
        return dict(result, status=status, reason=reason, connected=status==PASS,
                    ok=status in (JOINT, PASS))
    if not t.get("a") or not t.get("b") or t["a"] == t["b"]:
        return done(UNKNOWN, "接口两侧需要不同的构件 ID")
    if any(k not in bodies for k in (t["a"], t["b"])):
        return done(UNKNOWN, "缺少构件几何")
    try:
        x,y = [local_clip(bodies[t[k]], t.get("window_mm")) for k in ("a","b")]
        if x.is_empty() or y.is_empty():
            return done(UNKNOWN, "测区未同时覆盖两个构件，扩大测区后复测")
        result.update(measure(x,y))
    except (TypeError, ValueError, RuntimeError) as exc:
        return done(UNKNOWN, f"测量未完成 {exc}")
    if any(piece_counts[k] != 1 for k in (t["a"], t["b"])):
        return done(UNKNOWN, "存在多块独立体，须拆分编号并追踪实际接触的那一块")
    mode, gap = t.get("intent"), result["gap_mm"]
    volume, area = result["overlap_mm3"], result["area_mm2"]
    if not isinstance(t.get("evidence"), str) or not t["evidence"].strip():
        return done(UNKNOWN, "无设计关系或检查假设依据")
    if mode == "clearance":
        bounds = t.get("range_mm")
        if not isinstance(bounds,list) or len(bounds)!=2 or not all(map(positive,bounds)) or bounds[0]>bounds[1]:
            return done(UNKNOWN, "未给出有效设计缝宽范围")
        if bounds[0] <= gap <= bounds[1] and volume <= 1e-6:
            return done(JOINT, "实测净距在指定留缝范围内，未建立连通边")
        return done(UNKNOWN, "实测与设计留缝不符，须复核，未通过")
    if mode == "lap":
        if not positive(t.get("min_mm3")):
            return done(UNKNOWN, "缺少搭接体积下限")
        if volume >= t["min_mm3"]:
            return done(PASS, "局部搭接体积达到指定阈值")
        return done(BREAK, "指定搭接不足")
    if mode != "joint":
        return done(UNKNOWN, "未证实构件应当直接连接，仅报告实测")
    tol = t.get("max_gap_mm")
    if not (tol == 0 or positive(tol)) or not positive(t.get("min_area_mm2")):
        return done(UNKNOWN, "需要净距上限和有效接触面积下限")
    if gap > tol:
        return done(BREAK, "局部实测间隙超出指定容差")
    if volume > 1e-6:
        return done(UNKNOWN, "面接触处存在体积相交，需确认搭接或穿插")
    if area is None:
        return done(UNKNOWN, "微小正间隙在容差内，仍未证实接触面积")
    if area < t["min_area_mm2"]:
        return done(BREAK, "共面接触面积不足，点线接触不计")
    return done(PASS, "测区内存在足够的实体面接触")


def trace(route, edges):
    walk, statuses = [route.get("start")], []
    reasons = []
    links = route.get("links", [])
    for key in links:
        edge = edges.get(key)
        if not edge or walk[-1] not in (edge["a"], edge["b"]):
            reasons.append("缺少接口或相邻构件 ID 不连续")
            break
        walk.append(edge["b"] if walk[-1] == edge["a"] else edge["a"])
        statuses.append(edge["status"])
    if not links or not walk[0] or walk[-1] != route.get("end") or len(set(walk)) != len(walk):
        reasons.append("路径未到达指定终点或存在回路")
    if reasons:
        status = UNKNOWN
    elif BREAK in statuses:
        status = BREAK
    elif UNKNOWN in statuses:
        status = UNKNOWN
    elif JOINT in statuses:
        status = JOINT
    else:
        status = PASS
    return dict(id=route["id"], links=links, walk=walk, status=status,
                connected=status==PASS, ok=status in (JOINT,PASS), reasons=reasons,
                unresolved=[k for k in links if k in edges and edges[k]["status"]==UNKNOWN],
                breaks=[k for k in links if k in edges and edges[k]["status"]==BREAK])


def evaluate_routes(doc, bodies, piece_counts):
    for section in ("interfaces", "routes"):
        ids = [x["id"] for x in doc.get(section, [])]
        if len(set(ids))!=len(ids) or any(not isinstance(i,str) or not i.strip() for i in ids):
            raise ValueError(f"{section} needs unique nonempty IDs")
    edges = {t["id"]: interface(t, bodies, piece_counts) for t in doc.get("interfaces", [])}
    routes = [trace(t, edges) for t in doc.get("routes", [])]
    return list(edges.values()), routes
