"""Small Embree ray tracer: smooth/flat shading, one shadowed key light, soft sky light with occlusion."""
import math, time
import numpy as np, trimesh
from trimesh.ray.ray_pyembree import RayMeshIntersector
from PIL import Image

class Mat:
    def __init__(s, color, spec=0.25, shin=40, smooth=True, metal=False, emit=None, occluder=True):
        s.color = np.array(color, float); s.spec = spec; s.shin = shin; s.smooth = smooth; s.metal = metal
        s.emit = None if emit is None else np.array(emit, float); s.occluder = occluder

def look_at(eye, target, up=(0, 0, 1)):
    eye, target, up = map(lambda v: np.asarray(v, float), (eye, target, up))
    f = target - eye; f /= np.linalg.norm(f)
    r = np.cross(f, up); r /= np.linalg.norm(r); u = np.cross(r, f)
    return eye, f, r, u

def render(parts, eye, target, out, size=(1400, 1000), fov=32, ss=2, key=(-0.5, -0.8, 1.0), sky_n=10,
           bg=((0.93, 0.94, 0.96), (0.80, 0.83, 0.87)), exposure=1.0, seed=1, edges=0.45):
    t0 = time.time()
    meshes, mats = [], []
    for m, mat in parts:
        if mat.smooth:
            m = m.smooth_shaded if hasattr(m, "smooth_shaded") else m
        meshes.append(m); mats.append(mat)
    face_mat = np.concatenate([np.full(len(m.faces), i) for i, m in enumerate(meshes)])
    scene = trimesh.util.concatenate(meshes)
    # smooth normals per part (so sharp parts don't bleed into each other)
    vn = scene.vertex_normals
    rt = RayMeshIntersector(scene)
    occ = [m for m, mat in zip(meshes, mats) if mat.occluder]
    rto = RayMeshIntersector(trimesh.util.concatenate(occ)) if len(occ) < len(meshes) else rt
    W, H = size[0] * ss, size[1] * ss
    eye, f, r, u = look_at(eye, target)
    tanh = math.tan(math.radians(fov) / 2); aspect = W / H
    px = (np.arange(W) + 0.5) / W * 2 - 1; py = 1 - (np.arange(H) + 0.5) / H * 2
    X, Y = np.meshgrid(px * tanh * aspect, py * tanh)
    d = f[None, None, :] + X[..., None] * r[None, None, :] + Y[..., None] * u[None, None, :]
    d = d.reshape(-1, 3); d /= np.linalg.norm(d, axis=1)[:, None]
    o = np.tile(eye, (len(d), 1))
    loc, iray, itri = rt.intersects_location(o, d, multiple_hits=False)
    # background gradient
    img = np.zeros((H * W, 3))
    t = (np.repeat(np.arange(H), W) / H)[:, None]
    img[:] = np.asarray(bg[0]) * (1 - t) + np.asarray(bg[1]) * t
    if len(iray) == 0:
        Image.fromarray((img.reshape(H, W, 3) * 255).astype(np.uint8)).save(out); return
    tri = scene.triangles[itri]
    fn = scene.face_normals[itri]
    bary = trimesh.triangles.points_to_barycentric(tri, loc)
    sn = (vn[scene.faces[itri]] * bary[:, :, None]).sum(axis=1)
    sn /= np.maximum(np.linalg.norm(sn, axis=1)[:, None], 1e-9)
    mi = face_mat[itri]
    smooth = np.array([mats[i].smooth for i in range(len(mats))])[mi]
    n = np.where(smooth[:, None], sn, fn)
    # face the viewer
    flip = (n * d[iray]).sum(1) > 0; n[flip] *= -1
    col = np.array([m.color for m in mats])[mi]
    spec = np.array([m.spec for m in mats])[mi]; shin = np.array([m.shin for m in mats])[mi]
    metal = np.array([m.metal for m in mats])[mi]
    p = loc + n * 0.02
    L = np.asarray(key, float); L /= np.linalg.norm(L)
    lit = ~rto.intersects_any(p, np.tile(L, (len(p), 1)))
    ndl = np.clip((n * L).sum(1), 0, 1) * lit
    # sky light: cosine-weighted directions around the normal, occluded if they hit anything
    rng = np.random.default_rng(seed); sky = np.zeros(len(p))
    for s in range(sky_n):
        u1, u2 = rng.random(len(p)), rng.random(len(p))
        rr = np.sqrt(u1); ph = 2 * math.pi * u2
        a = np.where(np.abs(n[:, 0:1]) < 0.9, np.array([[1, 0, 0]]), np.array([[0, 1, 0]]))
        t1 = np.cross(n, a); t1 /= np.linalg.norm(t1, axis=1)[:, None]; t2 = np.cross(n, t1)
        dirs = (t1 * (rr * np.cos(ph))[:, None] + t2 * (rr * np.sin(ph))[:, None] + n * np.sqrt(1 - u1)[:, None])
        up = np.clip(dirs[:, 2], 0, 1) * 0.6 + 0.4          # brighter from above
        vis = ~rto.intersects_any(p, dirs)
        sky += vis * up
    sky /= sky_n
    h = L[None, :] - d[iray]; h /= np.linalg.norm(h, axis=1)[:, None]
    sp = np.clip((n * h).sum(1), 0, 1) ** shin * lit * spec
    # fresnel-ish rim for glossy parts
    rim = (1 - np.clip(-(n * d[iray]).sum(1), 0, 1)) ** 3 * 0.15 * spec
    diffuse = col * (0.78 * ndl[:, None] + 0.55 * sky[:, None])
    spc = np.where(metal[:, None], col * sp[:, None] * 1.6, sp[:, None]) + rim[:, None]
    c = (diffuse + spc) * exposure
    em = np.array([m.emit if m.emit is not None else np.full(3, -1.0) for m in mats])[mi]
    has = em[:, 0] >= 0
    c[has] = em[has] + spc[has] * 0.5
    img[iray] = c
    if edges:
        # outline: depth and normal discontinuities in image space
        depth = np.full(H * W, np.inf); depth[iray] = np.linalg.norm(loc - eye, axis=1)
        nrm = np.zeros((H * W, 3)); nrm[iray] = n
        mid = np.full(H * W, -1); mid[iray] = mi
        D = depth.reshape(H, W); Nn = nrm.reshape(H, W, 3); M = mid.reshape(H, W)
        e = np.zeros((H, W), bool)
        for dy, dx in ((0, 1), (1, 0)):
            a = D[: H - dy, : W - dx]; b = D[dy:, dx:]
            fin = np.isfinite(a) & np.isfinite(b)
            jump = np.where(fin, np.abs(a - b) / np.maximum(np.minimum(a, b), 1e-6) > 0.012, np.isfinite(a) != np.isfinite(b))
            crease = (Nn[: H - dy, : W - dx] * Nn[dy:, dx:]).sum(-1) < 0.6
            matb = M[: H - dy, : W - dx] != M[dy:, dx:]
            ee = jump | (crease & fin) | (matb & fin)
            e[: H - dy, : W - dx] |= ee
        img = img.reshape(H, W, 3); img[e] *= (1 - edges); img = img.reshape(-1, 3)
    img = np.clip(img, 0, 1) ** (1 / 1.15)
    im = Image.fromarray((img.reshape(H, W, 3) * 255).astype(np.uint8))
    if ss > 1: im = im.resize(size, Image.LANCZOS)
    im.save(out, optimize=True)
    print(f"rendered {out} {size} in {time.time() - t0:.0f}s ({len(scene.faces)} faces)", flush=True)
