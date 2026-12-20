"""Read face meshes in world mm from a local SKP. Does not call setters or save."""
import argparse
import ctypes as C
import hashlib
import json
import os
from pathlib import Path
import re
import numpy as np
from tessellation import subdivide_flat

Ref, Size, ptr = C.c_void_p, C.c_size_t, C.byref


class Reader:
    def __init__(self, install):
        if os.name != "nt" or C.sizeof(Ref) != 8:
            raise RuntimeError("Requires 64-bit Windows, Python and SketchUp C API")
        root = install.resolve(strict=True)
        self.cookie = os.add_dll_directory(str(root))
        self.dll = C.CDLL(str(root / "SketchUpAPI.dll"))

    def call(self, name, *args):
        rc = getattr(self.dll, "SU" + name)(*args)
        if rc:
            raise RuntimeError(f"SU{name} failed ({rc})")

    def ref(self, name, *args):
        val = Ref()
        self.call(name, *args, ptr(val))
        return val

    def count(self, name, obj):
        n = Size()
        self.call(name, obj, ptr(n))
        return n.value

    def values(self, name, obj):
        n = self.count("EntitiesGetNum" + name, obj)
        if n:
            array, got = (Ref * n)(), Size()
            self.call("EntitiesGet" + name, obj, Size(n), array, ptr(got))
            if got.value != n:
                raise RuntimeError("incomplete entity enumeration")
            for item in array:
                yield Ref(item)

    def name(self, obj, kind):
        st = self.ref("StringCreate")
        try:
            self.call(kind + "GetName", obj, ptr(st))
            n = self.count("StringGetUTF8Length", st)
            buf = C.create_string_buffer(n+1)
            self.call("StringGetUTF8", st, Size(n+1), buf, ptr(Size()))
            return buf.value.decode()
        finally:
            self.call("StringRelease", ptr(st))

    def transform(self, obj, kind):
        matrix = (C.c_double*16)()
        self.call(kind + "GetTransform", obj, ptr(matrix))
        t = np.array(matrix).reshape(4, 4).T
        if not t[3, 3] or np.any(t[3, :3]):
            raise ValueError("unsupported transform")
        return t / t[3, 3]

    def geometry(self, entities):
        xyz, indices, start = [], [], 0
        for face in self.values("Faces", entities):
            helper = Ref()
            self.call("MeshHelperCreate", ptr(helper), face)
            try:
                n = self.count("MeshHelperGetNumVertices", helper)
                k = 3*self.count("MeshHelperGetNumTriangles", helper)
                points, faces, got = (C.c_double*(3*n))(), (Size*k)(), Size()
                self.call("MeshHelperGetVertices", helper, Size(n), points, ptr(got))
                if got.value != n:
                    raise ValueError("incomplete vertices")
                self.call("MeshHelperGetVertexIndices", helper, Size(k), faces, ptr(got))
                if got.value != k or not k:
                    raise ValueError("incomplete triangulation")
                xyz.append(np.asarray(points).reshape(-1, 3))
                indices.append(np.asarray(faces).astype(np.int64).reshape(-1, 3)+start)
                start += n
            finally:
                self.call("MeshHelperRelease", ptr(helper))
        # Stitch only exactly coincident face vertices in local inches.
        raw = np.concatenate(xyz)
        v, inv = np.unique(raw, axis=0, return_inverse=True)
        return v, inv.ravel()[np.concatenate(indices)]

    def scan(self, model, pattern, zones):
        cache, parts = {}, []
        def visit(e, t, path, key):
            if pattern.search(path) and self.count("EntitiesGetNumFaces", e):
                if e.value not in cache:
                    cache[e.value] = self.geometry(e)
                v, f = cache[e.value]
                world = (v @ t[:3, :3].T + t[:3, 3]) * 25.4
                if np.linalg.det(t[:3, :3]) < 0:
                    f = f[:, ::-1]
                lo, hi = world.min(axis=0), world.max(axis=0)
                if not zones or any(np.all(hi>=b[:3]) and np.all(lo<=b[3:]) for b in zones):
                    try:
                        triangles, splits = subdivide_flat(world, f)
                        parts.append(dict(id=key, path=path, vertices=world.tolist(),
                                          faces=triangles.tolist(), sdk_subdivisions=splits))
                    except ValueError as exc:
                        raise ValueError(f"{key} {path}: {exc}") from exc
            for kind, plural in (("Group", "Groups"), ("ComponentInstance", "Instances")):
                for i, obj in enumerate(self.values(plural, e)):
                    name = self.name(obj, kind)
                    if kind == "Group":
                        sub = self.ref("GroupGetEntities", obj)
                    else:
                        definition = self.ref("ComponentInstanceGetDefinition", obj)
                        sub = self.ref("ComponentDefinitionGetEntities", definition)
                        if not name:
                            name = self.name(definition, "ComponentDefinition")
                    visit(sub, t @ self.transform(obj, kind), path+"/"+name,
                          key+"."+kind[0]+str(i))
        self.dll.SUInitialize()
        m = Ref()
        try:
            self.call("ModelCreateFromFile", ptr(m), str(model).encode())
            visit(self.ref("ModelGetEntities", m), np.eye(4), "", "root")
        finally:
            if m.value:
                self.call("ModelRelease", ptr(m))
            self.dll.SUTerminate()
        return parts


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("model", type=Path)
    parser.add_argument("--install", required=True, type=Path)
    parser.add_argument("--include", default=".")
    parser.add_argument("--zone", type=float, nargs=6, action="append", default=[])
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    if args.out.exists():
        raise FileExistsError(args.out)
    model = args.model.resolve(strict=True)
    digest = hashlib.sha256(model.read_bytes()).hexdigest()
    parts = Reader(args.install).scan(model, re.compile(args.include), args.zone)
    if hashlib.sha256(model.read_bytes()).hexdigest() != digest or not parts:
        raise RuntimeError("file changed or no matching geometry")
    with args.out.open("x", encoding="utf8") as dst:
        json.dump(dict(units="mm", sha256=digest, parts=parts), dst,
                  ensure_ascii=False, allow_nan=False, separators=(",", ":"))
    print(len(parts), "face sets. Add interfaces and routes before checking connectivity.")


if __name__ == "__main__":
    main()
