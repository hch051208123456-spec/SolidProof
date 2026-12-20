"""Subdivide a triangle at a collinear boundary vertex in a temporary SDK mesh.
Never move vertices, weld nearby solids, plug a hole, or write the model."""
import numpy as np


def subdivide_flat(v, f, eps=1e-8):
    f = np.asarray(f, dtype=np.int64).copy()
    flips = 0
    for _ in range(len(f)+1):
        d = v[f] - v[np.roll(f, -1, axis=1)]
        lengths = np.linalg.norm(d, axis=2)
        if lengths.min() <= eps:
            raise ValueError("zero edge in SDK output")
        alt = np.linalg.norm(np.cross(d[:,0], d[:,1]), axis=1)/lengths.max(axis=1)
        flat = np.flatnonzero(alt <= eps)
        if not len(flat):
            return f, flips
        owner = {(a,b):(i,c) for i,(x,y,z) in enumerate(f)
                 for a,b,c in ((x,y,z),(y,z,x),(z,x,y))}
        touched = set()
        for i in flat:
            if i in touched:
                continue
            a,b,c = np.roll(f[i], -lengths[i].argmax())
            if (b,a) not in owner:
                continue
            j,e = owner[b,a]
            if j in touched or alt[j] <= eps or (c,e) in owner or (e,c) in owner:
                continue
            if np.dot(v[c]-v[a],v[c]-v[b]) >= 0:
                continue
            f[[i,j]] = [[a,e,c],[e,b,c]]
            flips += 1
            touched.update((i,j))
        if not touched:
            break
    raise ValueError("unresolved degenerate SDK triangle")
