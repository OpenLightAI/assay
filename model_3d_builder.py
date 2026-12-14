#!/usr/bin/env python3
"""
3D Model Generator for the OpenLight 开 (kāi) Optical Crystal Prism.

Builds the same glyph used by openlight/crystal_3d_viewer.html: four strokes
(top bar, lower bar, right post, sweeping left stroke) extruded as chamfered
crystal prisms with flat-shaded facets, then exports:
  1. Wavefront OBJ + MTL (openlight_kai_crystal_prism.obj / .mtl)
  2. Binary glTF 2.0 (openlight_kai_crystal_prism.glb) with a physically based
     glass material (KHR_materials_transmission / ior / volume / dispersion).
"""

from __future__ import annotations

import json
import math
import shutil
import struct
from pathlib import Path
from typing import List, Tuple

ROOT_DIR = Path(__file__).resolve().parent
Vec2 = Tuple[float, float]
Vec3 = Tuple[float, float, float]

BEVEL_SIZE = 0.065       # inset of the front/back faces (matches viewer bevelSize)
BEVEL_THICKNESS = 0.09   # depth of the chamfer (matches viewer bevelThickness)
CURVE_SEGMENTS = 28


# --------------------------------------------------------------------------- glyph outline
def _quad_bezier(p0: Vec2, c: Vec2, p1: Vec2, n: int) -> List[Vec2]:
    pts = []
    for i in range(1, n + 1):
        t = i / n
        a, b, d = (1 - t) ** 2, 2 * (1 - t) * t, t * t
        pts.append((a * p0[0] + b * c[0] + d * p1[0], a * p0[1] + b * c[1] + d * p1[1]))
    return pts


def _rect(x0: float, y0: float, x1: float, y1: float) -> List[Vec2]:
    return [(x0, y0), (x1, y0), (x1, y1), (x0, y1)]


def _sweep() -> List[Vec2]:
    """撇: the left stroke that sweeps down and to the left."""
    pts: List[Vec2] = [(-0.97, 1.40), (-0.55, 1.40), (-0.55, -0.05)]
    pts += _quad_bezier((-0.55, -0.05), (-0.58, -1.25), (-1.62, -2.00), CURVE_SEGMENTS)
    pts.append((-1.98, -1.72))
    pts += _quad_bezier((-1.98, -1.72), (-0.99, -0.95), (-0.97, -0.05), CURVE_SEGMENTS)[:-1]
    pts.append((-0.97, -0.05))
    return pts


# (outline, depth). Different depths keep overlapping strokes from z-fighting.
STROKES: List[Tuple[List[Vec2], float]] = [
    (_rect(-1.72, 1.30, 1.72, 1.72), 0.50),   # top bar
    (_rect(-2.08, 0.05, 2.08, 0.47), 0.50),   # lower bar
    (_rect(0.58, -2.00, 1.00, 1.40), 0.64),   # right post
    (_sweep(), 0.64),                          # left sweep
]


# --------------------------------------------------------------------------- polygon helpers
def _signed_area(poly: List[Vec2]) -> float:
    return 0.5 * sum(poly[i][0] * poly[(i + 1) % len(poly)][1] - poly[(i + 1) % len(poly)][0] * poly[i][1]
                     for i in range(len(poly)))


def _ccw(poly: List[Vec2]) -> List[Vec2]:
    return poly if _signed_area(poly) > 0 else list(reversed(poly))


def _inset(poly: List[Vec2], d: float) -> List[Vec2]:
    """Mitred inward offset of a CCW polygon (miter clamped for sharp corners)."""
    n = len(poly)
    out = []
    for i in range(n):
        p_prev, p, p_next = poly[i - 1], poly[i], poly[(i + 1) % n]
        normals = []
        for a, b in ((p_prev, p), (p, p_next)):
            ex, ey = b[0] - a[0], b[1] - a[1]
            l = math.hypot(ex, ey) or 1.0
            normals.append((ey / l, -ex / l))  # outward normal for CCW
        nx, ny = normals[0][0] + normals[1][0], normals[0][1] + normals[1][1]
        dot = normals[0][0] * normals[1][0] + normals[0][1] * normals[1][1]
        scale = d / max(1.0 + dot, 1e-6)
        mx, my = nx * scale, ny * scale
        ml = math.hypot(mx, my)
        if ml > 3 * abs(d):
            mx, my = mx / ml * 3 * abs(d), my / ml * 3 * abs(d)
        out.append((p[0] - mx, p[1] - my))
    return out


def _point_in_tri(p: Vec2, a: Vec2, b: Vec2, c: Vec2) -> bool:
    def s(p1, p2, p3):
        return (p1[0] - p3[0]) * (p2[1] - p3[1]) - (p2[0] - p3[0]) * (p1[1] - p3[1])
    d1, d2, d3 = s(p, a, b), s(p, b, c), s(p, c, a)
    return not ((d1 < 0 or d2 < 0 or d3 < 0) and (d1 > 0 or d2 > 0 or d3 > 0))


def _earcut(poly: List[Vec2]) -> List[Tuple[int, int, int]]:
    """Simple ear clipping for a CCW simple polygon. Returns CCW index triples."""
    idx = list(range(len(poly)))
    tris = []
    guard = 0
    while len(idx) > 3 and guard < 10000:
        guard += 1
        for k in range(len(idx)):
            i0, i1, i2 = idx[k - 1], idx[k], idx[(k + 1) % len(idx)]
            a, b, c = poly[i0], poly[i1], poly[i2]
            if (b[0] - a[0]) * (c[1] - a[1]) - (b[1] - a[1]) * (c[0] - a[0]) <= 1e-12:
                continue  # reflex
            if any(_point_in_tri(poly[j], a, b, c) for j in idx if j not in (i0, i1, i2)):
                continue
            tris.append((i0, i1, i2))
            idx.pop(k)
            break
    tris.append(tuple(idx))  # type: ignore[arg-type]
    return tris


# --------------------------------------------------------------------------- mesh
class MeshBuilder:
    """Flat-shaded triangle soup (faceted crystal look)."""

    def __init__(self) -> None:
        self.vertices: List[Vec3] = []
        self.normals: List[Vec3] = []
        self.uvs: List[Tuple[float, float]] = []
        self.indices: List[int] = []

    def tri(self, a: Vec3, b: Vec3, c: Vec3) -> None:
        ux, uy, uz = b[0] - a[0], b[1] - a[1], b[2] - a[2]
        vx, vy, vz = c[0] - a[0], c[1] - a[1], c[2] - a[2]
        nx, ny, nz = uy * vz - uz * vy, uz * vx - ux * vz, ux * vy - uy * vx
        l = math.sqrt(nx * nx + ny * ny + nz * nz)
        if l < 1e-12:
            return
        n = (nx / l, ny / l, nz / l)
        base = len(self.vertices)
        for p in (a, b, c):
            self.vertices.append(p)
            self.normals.append(n)
            self.uvs.append(((p[0] + 2.2) / 4.4, (p[1] + 2.2) / 4.4))
        self.indices.extend([base, base + 1, base + 2])

    def quad(self, a: Vec3, b: Vec3, c: Vec3, d: Vec3) -> None:
        self.tri(a, b, c)
        self.tri(a, c, d)

    def extrude_chamfered(self, outline: List[Vec2], depth: float) -> None:
        inner = _ccw(outline)                 # caps sit on the true outline (as in three.js)
        outer = _inset(inner, -BEVEL_SIZE)    # side walls are pushed out by bevelSize
        zf, zb = depth / 2 + BEVEL_THICKNESS, -depth / 2 - BEVEL_THICKNESS  # cap planes
        zs_f, zs_b = depth / 2, -depth / 2                                   # side-wall extent
        n = len(outer)
        tris = _earcut(inner)
        for i0, i1, i2 in tris:  # front cap (+z, CCW)
            self.tri((*inner[i0], zf), (*inner[i1], zf), (*inner[i2], zf))
        for i0, i1, i2 in tris:  # back cap (-z, reversed)
            self.tri((*inner[i0], zb), (*inner[i2], zb), (*inner[i1], zb))
        for i in range(n):
            j = (i + 1) % n
            oa, ob, ia, ib = outer[i], outer[j], inner[i], inner[j]
            self.quad((*oa, zs_b), (*ob, zs_b), (*ob, zs_f), (*oa, zs_f))   # side wall
            self.quad((*oa, zs_f), (*ob, zs_f), (*ib, zf), (*ia, zf))       # front chamfer
            self.quad((*ia, zb), (*ib, zb), (*ob, zs_b), (*oa, zs_b))       # back chamfer


def build_kai_crystal_mesh() -> MeshBuilder:
    mesh = MeshBuilder()
    for outline, depth in STROKES:
        mesh.extrude_chamfered(outline, depth)
    return mesh


# --------------------------------------------------------------------------- exporters
def export_obj_mtl(mesh: MeshBuilder, obj_path: Path, mtl_path: Path) -> None:
    mtl_path.write_text(
        "# OpenLight 开 Optical Crystal material\n"
        "newmtl KaiOpticalCrystal\nKa 0.05 0.08 0.12\nKd 0.92 0.97 1.0\nKs 1.0 1.0 1.0\n"
        "Ns 900\nNi 1.62\nd 0.25\nTr 0.75\nTf 0.85 0.95 1.0\nillum 7\n",
        encoding="utf-8",
    )
    lines = ["# OpenLight 3D brand mark: 开 Optical Crystal Prism", f"mtllib {mtl_path.name}", "o OpenLight_Kai_Crystal"]
    lines += [f"v {x:.6f} {y:.6f} {z:.6f}" for x, y, z in mesh.vertices]
    lines += [f"vt {u:.5f} {v:.5f}" for u, v in mesh.uvs]
    lines += [f"vn {x:.6f} {y:.6f} {z:.6f}" for x, y, z in mesh.normals]
    lines += ["usemtl KaiOpticalCrystal", "s off"]
    for i in range(0, len(mesh.indices), 3):
        a, b, c = (mesh.indices[i + k] + 1 for k in range(3))
        lines.append(f"f {a}/{a}/{a} {b}/{b}/{b} {c}/{c}/{c}")
    obj_path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(f"Exported OBJ: {obj_path} ({len(mesh.vertices)} vertices, {len(mesh.indices) // 3} triangles)")


def export_glb(mesh: MeshBuilder, glb_path: Path) -> None:
    def pad4(b: bytearray, fill: bytes = b"\x00") -> None:
        while len(b) % 4:
            b.extend(fill)

    buf = bytearray()
    views = []

    def add_view(data: bytes, target: int) -> int:
        offset = len(buf)
        buf.extend(data)
        pad4(buf)
        views.append({"buffer": 0, "byteOffset": offset, "byteLength": len(data), "target": target})
        return len(views) - 1

    pos = b"".join(struct.pack("<3f", *v) for v in mesh.vertices)
    nor = b"".join(struct.pack("<3f", *n) for n in mesh.normals)
    uv = b"".join(struct.pack("<2f", *t) for t in mesh.uvs)
    idx = b"".join(struct.pack("<I", i) for i in mesh.indices)
    v_pos, v_nor, v_uv, v_idx = add_view(pos, 34962), add_view(nor, 34962), add_view(uv, 34962), add_view(idx, 34963)

    mins = [min(v[k] for v in mesh.vertices) for k in range(3)]
    maxs = [max(v[k] for v in mesh.vertices) for k in range(3)]
    gltf = {
        "asset": {"version": "2.0", "generator": "OpenLight model_3d_builder.py"},
        "extensionsUsed": ["KHR_materials_transmission", "KHR_materials_ior",
                           "KHR_materials_volume", "KHR_materials_dispersion"],
        "scene": 0,
        "scenes": [{"name": "OpenLight", "nodes": [0]}],
        "nodes": [{"name": "KaiOpticalCrystal", "mesh": 0}],
        "materials": [{
            "name": "KaiOpticalCrystalGlass",
            "pbrMetallicRoughness": {"baseColorFactor": [0.92, 0.97, 1.0, 1.0],
                                     "metallicFactor": 0.0, "roughnessFactor": 0.03},
            "doubleSided": False,
            "extensions": {
                "KHR_materials_transmission": {"transmissionFactor": 1.0},
                "KHR_materials_ior": {"ior": 1.62},
                "KHR_materials_volume": {"thicknessFactor": 0.7, "attenuationDistance": 4.5,
                                         "attenuationColor": [0.85, 0.95, 1.0]},
                "KHR_materials_dispersion": {"dispersion": 10.0},
            },
        }],
        "meshes": [{"name": "KaiCrystalMesh", "primitives": [{
            "attributes": {"POSITION": 0, "NORMAL": 1, "TEXCOORD_0": 2},
            "indices": 3, "material": 0, "mode": 4}]}],
        "accessors": [
            {"bufferView": v_pos, "componentType": 5126, "count": len(mesh.vertices), "type": "VEC3", "min": mins, "max": maxs},
            {"bufferView": v_nor, "componentType": 5126, "count": len(mesh.normals), "type": "VEC3"},
            {"bufferView": v_uv, "componentType": 5126, "count": len(mesh.uvs), "type": "VEC2"},
            {"bufferView": v_idx, "componentType": 5125, "count": len(mesh.indices), "type": "SCALAR",
             "min": [min(mesh.indices)], "max": [max(mesh.indices)]},
        ],
        "bufferViews": views,
        "buffers": [{"byteLength": len(buf)}],
    }
    js = bytearray(json.dumps(gltf, separators=(",", ":")).encode("utf-8"))
    pad4(js, b" ")
    total = 12 + 8 + len(js) + 8 + len(buf)
    out = struct.pack("<4sII", b"glTF", 2, total) + struct.pack("<II", len(js), 0x4E4F534A) + bytes(js) \
        + struct.pack("<II", len(buf), 0x004E4942) + bytes(buf)
    glb_path.write_bytes(out)
    print(f"Exported GLB: {glb_path} ({len(out):,} bytes)")


def main() -> None:
    assets = ROOT_DIR / "openlight" / "assets"
    assets.mkdir(parents=True, exist_ok=True)
    mesh = build_kai_crystal_mesh()
    obj, mtl, glb = (assets / f"openlight_kai_crystal_prism.{e}" for e in ("obj", "mtl", "glb"))
    export_obj_mtl(mesh, obj, mtl)
    export_glb(mesh, glb)
    for target in (Path("/Users/luke/Desktop"), Path("/Users/luke/Desktop/Torke"), ROOT_DIR / "google_drive_pack" / "logos"):
        if target.is_dir():
            for f in (obj, mtl, glb):
                shutil.copy(f, target / f.name)
            print(f"Copied 3D models to: {target}")


if __name__ == "__main__":
    main()
