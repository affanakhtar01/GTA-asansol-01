#!/usr/bin/env python3
"""
Pure-Python glTF 2.0 binary (.glb) asset compiler with embedded PBR PNG textures,
beveled extrusions, swept tubes, lathe revolutions, arched profiles, curved leaf cards,
and automatic bounding-box / normal / UV generation.
"""

import io
import json
import math
import os
import struct
from typing import List, Optional, Tuple
from PIL import Image

Vec3 = Tuple[float, float, float]
Vec2 = Tuple[float, float]


def v_add(a: Vec3, b: Vec3) -> Vec3:
    return (a[0] + b[0], a[1] + b[1], a[2] + b[2])


def v_sub(a: Vec3, b: Vec3) -> Vec3:
    return (a[0] - b[0], a[1] - b[1], a[2] - b[2])


def v_mul(a: Vec3, s: float) -> Vec3:
    return (a[0] * s, a[1] * s, a[2] * s)


def v_dot(a: Vec3, b: Vec3) -> float:
    return a[0] * b[0] + a[1] * b[1] + a[2] * b[2]


def v_cross(a: Vec3, b: Vec3) -> Vec3:
    return (
        a[1] * b[2] - a[2] * b[1],
        a[2] * b[0] - a[0] * b[2],
        a[0] * b[1] - a[1] * b[0],
    )


def v_len(a: Vec3) -> float:
    return math.sqrt(a[0] * a[0] + a[1] * a[1] + a[2] * a[2])


def v_norm(a: Vec3) -> Vec3:
    ln = v_len(a)
    if ln < 1e-9:
        return (0.0, 1.0, 0.0)
    return (a[0] / ln, a[1] / ln, a[2] / ln)


def rot_x(p: Vec3, a: float) -> Vec3:
    c, s = math.cos(a), math.sin(a)
    return (p[0], p[1] * c - p[2] * s, p[1] * s + p[2] * c)


def rot_y(p: Vec3, a: float) -> Vec3:
    c, s = math.cos(a), math.sin(a)
    return (p[0] * c + p[2] * s, p[1], -p[0] * s + p[2] * c)


def rot_z(p: Vec3, a: float) -> Vec3:
    c, s = math.cos(a), math.sin(a)
    return (p[0] * c - p[1] * s, p[0] * s + p[1] * c, p[2])


def apply_xform(p: Vec3, pos=(0, 0, 0), rot=(0, 0, 0), scale=(1, 1, 1)) -> Vec3:
    x, y, z = p[0] * scale[0], p[1] * scale[1], p[2] * scale[2]
    if rot[0]:
        x, y, z = rot_x((x, y, z), rot[0])
    if rot[1]:
        x, y, z = rot_y((x, y, z), rot[1])
    if rot[2]:
        x, y, z = rot_z((x, y, z), rot[2])
    return (x + pos[0], y + pos[1], z + pos[2])


def apply_rot(n: Vec3, rot=(0, 0, 0)) -> Vec3:
    x, y, z = n
    if rot[0]:
        x, y, z = rot_x((x, y, z), rot[0])
    if rot[1]:
        x, y, z = rot_y((x, y, z), rot[1])
    if rot[2]:
        x, y, z = rot_z((x, y, z), rot[2])
    return v_norm((x, y, z))


class MeshBuffer:
    """Accumulates indexed triangle geometry for a single glTF material primitive."""

    def __init__(self, material_idx: int):
        self.material_idx = material_idx
        self.positions: List[Vec3] = []
        self.normals: List[Vec3] = []
        self.uvs: List[Vec2] = []
        self.indices: List[int] = []

    def add_vert(self, p: Vec3, n: Vec3, uv: Vec2) -> int:
        idx = len(self.positions)
        self.positions.append((float(p[0]), float(p[1]), float(p[2])))
        nn = v_norm(n)
        self.normals.append((float(nn[0]), float(nn[1]), float(nn[2])))
        self.uvs.append((float(uv[0]), float(uv[1])))
        return idx

    def add_tri(self, a: int, b: int, c: int):
        self.indices.extend((a, b, c))

    def add_quad(self, a: int, b: int, c: int, d: int):
        self.indices.extend((a, b, c, a, c, d))


class GLBBuilder:
    """Builds a self-contained glTF 2.0 binary (.glb) asset."""

    def __init__(self, name: str):
        self.name = name
        self.images: List[bytes] = []
        self.image_cache = {}
        self.textures: List[dict] = []
        self.samplers: List[dict] = [
            {"magFilter": 9729, "minFilter": 9987, "wrapS": 10497, "wrapT": 10497},  # repeat + mipmap
            {"magFilter": 9729, "minFilter": 9987, "wrapS": 33071, "wrapT": 33071},  # clamp + mipmap
        ]
        self.materials: List[dict] = []
        self.mat_map = {}
        self.buffers: dict[int, MeshBuffer] = {}

    def _embed_image(self, path: str, max_size: int = 512, force_rgba: bool = False) -> int:
        key = (path, max_size, force_rgba)
        if key in self.image_cache:
            return self.image_cache[key]
        img = Image.open(path)
        if max(img.size) > max_size:
            ratio = max_size / max(img.size)
            img = img.resize((max(1, int(img.size[0] * ratio)), max(1, int(img.size[1] * ratio))), Image.LANCZOS)
        if force_rgba:
            img = img.convert("RGBA")
        elif img.mode not in ("RGB", "RGBA"):
            img = img.convert("RGB")
        bio = io.BytesIO()
        img.save(bio, format="PNG", optimize=True)
        idx = len(self.images)
        self.images.append(bio.getvalue())
        self.image_cache[key] = idx
        return idx

    def _add_texture(self, path: str, max_size: int = 512, clamp: bool = False, force_rgba: bool = False) -> int:
        img_idx = self._embed_image(path, max_size=max_size, force_rgba=force_rgba)
        tex_idx = len(self.textures)
        self.textures.append({"source": img_idx, "sampler": 1 if clamp else 0})
        return tex_idx

    def add_material(
        self,
        name: str,
        base_color=(0.8, 0.8, 0.8, 1.0),
        metallic: float = 0.0,
        roughness: float = 0.78,
        base_tex: Optional[str] = None,
        normal_tex: Optional[str] = None,
        orm_tex: Optional[str] = None,
        emissive=(0.0, 0.0, 0.0),
        alpha_mode: Optional[str] = None,
        alpha_cutoff: float = 0.42,
        double_sided: bool = False,
        clamp_tex: bool = False,
        tex_max_size: int = 512,
        normal_scale: float = 1.0,
    ) -> int:
        if name in self.mat_map:
            return self.mat_map[name]
        pbr = {
            "baseColorFactor": [float(c) for c in base_color],
            "metallicFactor": float(metallic),
            "roughnessFactor": float(roughness),
        }
        if base_tex and os.path.exists(base_tex):
            t_idx = self._add_texture(
                base_tex,
                max_size=tex_max_size,
                clamp=clamp_tex,
                force_rgba=(alpha_mode in ("MASK", "BLEND")),
            )
            pbr["baseColorTexture"] = {"index": t_idx}
        mat = {"name": name, "pbrMetallicRoughness": pbr}
        if orm_tex and os.path.exists(orm_tex):
            o_idx = self._add_texture(orm_tex, max_size=tex_max_size, clamp=clamp_tex)
            pbr["metallicRoughnessTexture"] = {"index": o_idx}
            mat["occlusionTexture"] = {"index": o_idx, "strength": 0.65}
            # Allow ORM G/B channels to drive values directly when present
            pbr["metallicFactor"] = float(max(0.0, metallic)) if metallic > 0 else 1.0
            pbr["roughnessFactor"] = 1.0
        if normal_tex and os.path.exists(normal_tex):
            n_idx = self._add_texture(normal_tex, max_size=tex_max_size, clamp=clamp_tex)
            mat["normalTexture"] = {"index": n_idx, "scale": float(normal_scale)}
        if any(c > 0 for c in emissive):
            mat["emissiveFactor"] = [float(c) for c in emissive]
        if alpha_mode:
            mat["alphaMode"] = alpha_mode
            if alpha_mode == "MASK":
                mat["alphaCutoff"] = float(alpha_cutoff)
        if double_sided:
            mat["doubleSided"] = True
        idx = len(self.materials)
        self.materials.append(mat)
        self.mat_map[name] = idx
        return idx

    def _buf(self, mat_idx: int) -> MeshBuffer:
        if mat_idx not in self.buffers:
            self.buffers[mat_idx] = MeshBuffer(mat_idx)
        return self.buffers[mat_idx]

    def add_box(self, mat_idx: int, size: Vec3, center: Vec3 = (0, 0, 0), rot=(0, 0, 0), uv_scale: float = 0.45):
        """Box with crisp per-face normals and world-scaled box UVs."""
        buf = self._buf(mat_idx)
        hx, hy, hz = size[0] * 0.5, size[1] * 0.5, size[2] * 0.5
        faces = [
            # (verts CCW from outside, normal, uv dims)
            ([(-hx, -hy, hz), (hx, -hy, hz), (hx, hy, hz), (-hx, hy, hz)], (0, 0, 1), size[0], size[1]),
            ([(hx, -hy, -hz), (-hx, -hy, -hz), (-hx, hy, -hz), (hx, hy, -hz)], (0, 0, -1), size[0], size[1]),
            ([(hx, -hy, hz), (hx, -hy, -hz), (hx, hy, -hz), (hx, hy, hz)], (1, 0, 0), size[2], size[1]),
            ([(-hx, -hy, -hz), (-hx, -hy, hz), (-hx, hy, hz), (-hx, hy, -hz)], (-1, 0, 0), size[2], size[1]),
            ([(-hx, hy, hz), (hx, hy, hz), (hx, hy, -hz), (-hx, hy, -hz)], (0, 1, 0), size[0], size[2]),
            ([(-hx, -hy, -hz), (hx, -hy, -hz), (hx, -hy, hz), (-hx, -hy, hz)], (0, -1, 0), size[0], size[2]),
        ]
        for corners, n, uw, vh in faces:
            rn = apply_rot(n, rot)
            us = max(0.01, uw * uv_scale)
            vs = max(0.01, vh * uv_scale)
            uvs = [(0, vs), (us, vs), (us, 0), (0, 0)]
            idxs = [buf.add_vert(apply_xform(c, center, rot), rn, uv) for c, uv in zip(corners, uvs)]
            buf.add_quad(*idxs)

    def add_uv_panel(self, mat_idx: int, width: float, height: float, center: Vec3, rot=(0, 0, 0), normal_sign: int = 1):
        """Single oriented panel mapped cleanly to UV [0..1] (ideal for windows, doors, shutters, signs)."""
        buf = self._buf(mat_idx)
        hw, hh = width * 0.5, height * 0.5
        if normal_sign >= 0:
            corners = [(-hw, -hh, 0), (hw, -hh, 0), (hw, hh, 0), (-hw, hh, 0)]
            n = (0, 0, 1)
            uvs = [(0, 1), (1, 1), (1, 0), (0, 0)]
        else:
            corners = [(hw, -hh, 0), (-hw, -hh, 0), (-hw, hh, 0), (hw, hh, 0)]
            n = (0, 0, -1)
            uvs = [(0, 1), (1, 1), (1, 0), (0, 0)]
        rn = apply_rot(n, rot)
        idxs = [buf.add_vert(apply_xform(c, center, rot), rn, uv) for c, uv in zip(corners, uvs)]
        buf.add_quad(*idxs)

    def add_beveled_box(self, mat_idx: int, size: Vec3, center: Vec3 = (0, 0, 0), bevel: float = 0.04, rot=(0, 0, 0), uv_scale: float = 0.45):
        """Chamfered box with beveled horizontal shoulder edges — catches golden-hour rim highlights beautifully."""
        sx, sy, sz = size
        b = min(bevel, sx * 0.22, sy * 0.22, sz * 0.22)
        if b <= 1e-4:
            self.add_box(mat_idx, size, center, rot, uv_scale)
            return
        hx, hy, hz = sx * 0.5, sy * 0.5, sz * 0.5
        # Build 2D chamfered XY profile extruded along Z
        poly = [
            (-hx + b, -hy), (hx - b, -hy),
            (hx, -hy + b), (hx, hy - b),
            (hx - b, hy), (-hx + b, hy),
            (-hx, hy - b), (-hx, -hy + b),
        ]
        self.add_extrude_z(mat_idx, poly, -hz, hz, center, rot, uv_scale, smooth_sides=False)

    def add_extrude_z(
        self,
        mat_idx: int,
        poly_xy: List[Vec2],
        z0: float,
        z1: float,
        center: Vec3 = (0, 0, 0),
        rot=(0, 0, 0),
        uv_scale: float = 0.4,
        smooth_sides: bool = False,
        cap_front: bool = True,
        cap_back: bool = True,
    ):
        """Extrude a CCW 2D polygon in the XY plane from z0 to z1 with proper outward normals & caps."""
        buf = self._buf(mat_idx)
        n = len(poly_xy)
        if n < 3:
            return
        # Ensure CCW winding using signed area
        area = 0.0
        for i in range(n):
            x1, y1 = poly_xy[i]
            x2, y2 = poly_xy[(i + 1) % n]
            area += x1 * y2 - x2 * y1
        if area < 0:
            poly_xy = list(reversed(poly_xy))

        # Side walls
        perim = 0.0
        for i in range(n):
            p0 = poly_xy[i]
            p1 = poly_xy[(i + 1) % n]
            dx, dy = p1[0] - p0[0], p1[1] - p0[1]
            elen = math.sqrt(dx * dx + dy * dy)
            if elen < 1e-6:
                continue
            fn = apply_rot((dy / elen, -dx / elen, 0.0), rot)
            v0 = apply_xform((p0[0], p0[1], z0), center, rot)
            v1 = apply_xform((p1[0], p1[1], z0), center, rot)
            v2 = apply_xform((p1[0], p1[1], z1), center, rot)
            v3 = apply_xform((p0[0], p0[1], z1), center, rot)
            u0, u1 = perim * uv_scale, (perim + elen) * uv_scale
            vz0, vz1 = 0.0, (z1 - z0) * uv_scale
            i0 = buf.add_vert(v0, fn, (u0, vz0))
            i1 = buf.add_vert(v1, fn, (u1, vz0))
            i2 = buf.add_vert(v2, fn, (u1, vz1))
            i3 = buf.add_vert(v3, fn, (u0, vz1))
            buf.add_quad(i0, i1, i2, i3)
            perim += elen

        # End caps via fan from centroid (safe for convex/star-shaped silhouettes)
        cx = sum(p[0] for p in poly_xy) / n
        cy = sum(p[1] for p in poly_xy) / n
        if cap_front:
            fn = apply_rot((0, 0, 1), rot)
            ic = buf.add_vert(apply_xform((cx, cy, z1), center, rot), fn, (cx * uv_scale, cy * uv_scale))
            ring = [buf.add_vert(apply_xform((p[0], p[1], z1), center, rot), fn, (p[0] * uv_scale, p[1] * uv_scale)) for p in poly_xy]
            for i in range(n):
                buf.add_tri(ic, ring[i], ring[(i + 1) % n])
        if cap_back:
            bn = apply_rot((0, 0, -1), rot)
            ic = buf.add_vert(apply_xform((cx, cy, z0), center, rot), bn, (cx * uv_scale, cy * uv_scale))
            ring = [buf.add_vert(apply_xform((p[0], p[1], z0), center, rot), bn, (p[0] * uv_scale, p[1] * uv_scale)) for p in poly_xy]
            for i in range(n):
                buf.add_tri(ic, ring[(i + 1) % n], ring[i])

    def add_extrude_x(self, mat_idx: int, poly_zy: List[Vec2], x0: float, x1: float, center: Vec3 = (0, 0, 0), rot=(0, 0, 0), uv_scale: float = 0.4):
        """Extrude a 2D (z, y) side-silhouette polygon along X (ideal for sculpted car bodies, scooters, canopies!)."""
        buf = self._buf(mat_idx)
        n = len(poly_zy)
        if n < 3:
            return
        area = sum(poly_zy[i][0] * poly_zy[(i + 1) % n][1] - poly_zy[(i + 1) % n][0] * poly_zy[i][1] for i in range(n))
        if area < 0:
            poly_zy = list(reversed(poly_zy))

        # Ensure side-wall normals point strictly outward from polygon centroid
        cz = sum(p[0] for p in poly_zy) / n
        cy = sum(p[1] for p in poly_zy) / n
        perim = 0.0
        for i in range(n):
            p0, p1 = poly_zy[i], poly_zy[(i + 1) % n]
            dz, dy = p1[0] - p0[0], p1[1] - p0[1]
            elen = math.sqrt(dz * dz + dy * dy)
            if elen < 1e-6:
                continue
            # Perpendicular normal in (z, y) plane; flip if pointing toward centroid
            nz_cand, ny_cand = dy / elen, -dz / elen
            mz, my = (p0[0] + p1[0]) * 0.5, (p0[1] + p1[1]) * 0.5
            if (mz - cz) * nz_cand + (my - cy) * ny_cand < 0:
                nz_cand, ny_cand = -nz_cand, -ny_cand
            fn = apply_rot((0.0, ny_cand, nz_cand), rot)
            v0 = apply_xform((x0, p0[1], p0[0]), center, rot)
            v1 = apply_xform((x1, p0[1], p0[0]), center, rot)
            v2 = apply_xform((x1, p1[1], p1[0]), center, rot)
            v3 = apply_xform((x0, p1[1], p1[0]), center, rot)
            e1 = v_sub(v1, v0)
            e2 = v_sub(v3, v0)
            cr = v_cross(e1, e2)
            i0 = buf.add_vert(v0, fn, (0, perim * uv_scale))
            i1 = buf.add_vert(v1, fn, ((x1 - x0) * uv_scale, perim * uv_scale))
            i2 = buf.add_vert(v2, fn, ((x1 - x0) * uv_scale, (perim + elen) * uv_scale))
            i3 = buf.add_vert(v3, fn, (0, (perim + elen) * uv_scale))
            if v_dot(cr, fn) >= 0:
                buf.add_quad(i0, i1, i2, i3)
            else:
                buf.add_quad(i0, i3, i2, i1)
            perim += elen
        for side_x, nx_s in ((x1, 1.0), (x0, -1.0)):
            fn = apply_rot((nx_s, 0, 0), rot)
            ic = buf.add_vert(apply_xform((side_x, cy, cz), center, rot), fn, (cz * uv_scale, cy * uv_scale))
            ring = [buf.add_vert(apply_xform((side_x, p[1], p[0]), center, rot), fn, (p[0] * uv_scale, p[1] * uv_scale)) for p in poly_zy]
            for i in range(n):
                a, b, c = ic, ring[i], ring[(i + 1) % n]
                e1 = v_sub(buf.positions[b], buf.positions[a])
                e2 = v_sub(buf.positions[c], buf.positions[a])
                if v_dot(v_cross(e1, e2), fn) >= 0:
                    buf.add_tri(a, b, c)
                else:
                    buf.add_tri(a, c, b)

    def add_lathe(self, mat_idx: int, profile_ry: List[Vec2], segments: int = 16, center: Vec3 = (0, 0, 0), rot=(0, 0, 0), uv_u_scale: float = 1.0, uv_v_scale: float = 1.0):
        """Revolve a (radius, y) profile around local Y axis (ideal for wheels, rims, water tanks, insulators, lamps)."""
        buf = self._buf(mat_idx)
        rows = len(profile_ry)
        if rows < 2:
            return
        # Precompute profile tangents for smooth radial normals
        p_norms = []
        for i in range(rows):
            r0, y0 = profile_ry[max(0, i - 1)]
            r1, y1 = profile_ry[min(rows - 1, i + 1)]
            dr, dy = r1 - r0, y1 - y0
            ln = math.sqrt(dr * dr + dy * dy) or 1.0
            p_norms.append((dy / ln, -dr / ln))  # outward assuming bottom->top profile

        # Check overall outward direction
        grid = []
        for j in range(segments + 1):
            u = j / segments
            ang = u * math.tau
            ca, sa = math.cos(ang), math.sin(ang)
            col = []
            for i in range(rows):
                r, y = profile_ry[i]
                nr, ny = p_norms[i]
                lp = (r * ca, y, r * sa)
                ln = (nr * ca, ny, nr * sa)
                wp = apply_xform(lp, center, rot)
                wn = apply_rot(ln, rot)
                v = i / (rows - 1)
                col.append(buf.add_vert(wp, wn, (u * uv_u_scale, v * uv_v_scale)))
            grid.append(col)

        for j in range(segments):
            for i in range(rows - 1):
                a = grid[j][i]
                b = grid[j + 1][i]
                c = grid[j + 1][i + 1]
                d = grid[j][i + 1]
                e1 = v_sub(buf.positions[b], buf.positions[a])
                e2 = v_sub(buf.positions[c], buf.positions[a])
                if v_dot(v_cross(e1, e2), buf.normals[a]) >= 0:
                    buf.add_quad(a, b, c, d)
                else:
                    buf.add_quad(a, d, c, b)

    def add_tube(
        self,
        mat_idx: int,
        points: List[Vec3],
        radii: List[float],
        segments: int = 8,
        cap_start: bool = True,
        cap_end: bool = True,
        uv_scale: float = 0.6,
    ):
        """Sweep a circular cross-section along a 3D polyline with parallel-transport framing."""
        buf = self._buf(mat_idx)
        npts = len(points)
        if npts < 2:
            return
        # Build stable frames along polyline
        rings = []
        up_ref = (0.0, 0.0, 1.0)
        dist = 0.0
        for i in range(npts):
            if i == 0:
                t = v_norm(v_sub(points[1], points[0]))
            elif i == npts - 1:
                t = v_norm(v_sub(points[-1], points[-2]))
            else:
                t = v_norm(v_add(v_sub(points[i], points[i - 1]), v_sub(points[i + 1], points[i])))
            if abs(v_dot(t, up_ref)) > 0.92:
                up_ref = (1.0, 0.0, 0.0)
            right = v_norm(v_cross(t, up_ref))
            up_ref = v_norm(v_cross(right, t))
            if i > 0:
                dist += v_len(v_sub(points[i], points[i - 1]))
            r = radii[i]
            ring = []
            for s in range(segments + 1):
                ang = (s / segments) * math.tau
                ca, sa = math.cos(ang), math.sin(ang)
                nvec = v_add(v_mul(right, ca), v_mul(up_ref, sa))
                wp = v_add(points[i], v_mul(nvec, r))
                ring.append(buf.add_vert(wp, nvec, (s / segments, dist * uv_scale)))
            rings.append(ring)

        for i in range(npts - 1):
            for s in range(segments):
                a, b, c, d = rings[i][s], rings[i][s + 1], rings[i + 1][s + 1], rings[i + 1][s]
                e1 = v_sub(buf.positions[b], buf.positions[a])
                e2 = v_sub(buf.positions[c], buf.positions[a])
                if v_dot(v_cross(e1, e2), buf.normals[a]) >= 0:
                    buf.add_quad(a, b, c, d)
                else:
                    buf.add_quad(a, d, c, b)

        if cap_start:
            tn = v_norm(v_sub(points[0], points[1]))
            ic = buf.add_vert(points[0], tn, (0.5, 0.5))
            for s in range(segments):
                p1, p2 = buf.positions[rings[0][s]], buf.positions[rings[0][s + 1]]
                v1 = v_sub(p1, points[0])
                v2 = v_sub(p2, points[0])
                if v_dot(v_cross(v1, v2), tn) >= 0:
                    buf.add_tri(ic, rings[0][s], rings[0][s + 1])
                else:
                    buf.add_tri(ic, rings[0][s + 1], rings[0][s])
        if cap_end:
            tn = v_norm(v_sub(points[-1], points[-2]))
            ic = buf.add_vert(points[-1], tn, (0.5, 0.5))
            for s in range(segments):
                p1, p2 = buf.positions[rings[-1][s]], buf.positions[rings[-1][s + 1]]
                v1 = v_sub(p1, points[-1])
                v2 = v_sub(p2, points[-1])
                if v_dot(v_cross(v1, v2), tn) >= 0:
                    buf.add_tri(ic, rings[-1][s], rings[-1][s + 1])
                else:
                    buf.add_tri(ic, rings[-1][s + 1], rings[-1][s])

    def add_leaf_card(self, mat_idx: int, width: float, height: float, center: Vec3, rot=(0, 0, 0), bend: float = 0.22):
        """Gently curved 2x2 alpha-cutout botanical foliage card for airy organic tree canopies."""
        buf = self._buf(mat_idx)
        hw, hh = width * 0.5, height * 0.5
        grid = []
        for iy in range(3):
            vy = -hh + height * (iy / 2.0)
            v = 1.0 - (iy / 2.0)
            row = []
            for ix in range(3):
                vx = -hw + width * (ix / 2.0)
                u = ix / 2.0
                # Cupped arch away from center
                nx_u = (ix - 1)
                ny_u = (iy - 1)
                vz = -(nx_u * nx_u * 0.55 + ny_u * ny_u * 0.45) * bend
                wp = apply_xform((vx, vy, vz), center, rot)
                wn = apply_rot((-nx_u * bend * 0.4, -ny_u * bend * 0.35, 1.0), rot)
                row.append(buf.add_vert(wp, wn, (u, v)))
            grid.append(row)
        for iy in range(2):
            for ix in range(2):
                buf.add_quad(grid[iy][ix], grid[iy][ix + 1], grid[iy + 1][ix + 1], grid[iy + 1][ix])

    def add_cylinder_y(self, mat_idx: int, radius: float, height: float, center: Vec3 = (0, 0, 0), segments: int = 12, rot=(0, 0, 0)):
        hh = height * 0.5
        self.add_tube(
            mat_idx,
            [apply_xform((0, -hh, 0), center, rot), apply_xform((0, hh, 0), center, rot)],
            [radius, radius],
            segments=segments,
        )

    def add_wheel_x(self, tire_mat: int, rim_mat: int, radius: float, width: float, center: Vec3, segments: int = 16):
        """Detailed lathe tire with rounded sidewalls + recessed metallic alloy rim along X axis."""
        hw = width * 0.5
        r_rim = radius * 0.58
        profile = [
            (r_rim, -hw * 0.72),
            (radius * 0.86, -hw),
            (radius, -hw * 0.72),
            (radius, hw * 0.72),
            (radius * 0.86, hw),
            (r_rim, hw * 0.72),
        ]
        self.add_lathe(tire_mat, profile, segments=segments, center=center, rot=(0, 0, math.pi * 0.5))
        rim_prof = [
            (0.005, -hw * 0.62),
            (r_rim * 0.92, -hw * 0.62),
            (r_rim * 1.02, -hw * 0.2),
            (r_rim * 0.62, 0.0),
            (r_rim * 1.02, hw * 0.2),
            (r_rim * 0.92, hw * 0.62),
            (0.005, hw * 0.62),
        ]
        self.add_lathe(rim_mat, rim_prof, segments=max(10, segments - 2), center=center, rot=(0, 0, math.pi * 0.5))

    def save(self, out_path: str) -> dict:
        """Compile all geometry buffers and embedded images into a strict glTF 2.0 .glb binary."""
        os.makedirs(os.path.dirname(out_path), exist_ok=True)
        bin_data = bytearray()
        buffer_views = []
        accessors = []

        def push_bytes(raw: bytes, target: Optional[int] = None) -> int:
            # 4-byte alignment
            pad = (4 - (len(bin_data) % 4)) % 4
            if pad:
                bin_data.extend(b"\x00" * pad)
            offset = len(bin_data)
            bin_data.extend(raw)
            bv = {"buffer": 0, "byteOffset": offset, "byteLength": len(raw)}
            if target is not None:
                bv["target"] = target
            idx = len(buffer_views)
            buffer_views.append(bv)
            return idx

        # Embed images first
        gltf_images = []
        for raw_png in self.images:
            bv_idx = push_bytes(raw_png)
            gltf_images.append({"bufferView": bv_idx, "mimeType": "image/png"})

        # Build mesh primitives
        primitives = []
        total_tris = 0
        global_min = [1e9, 1e9, 1e9]
        global_max = [-1e9, -1e9, -1e9]

        for mat_idx in sorted(self.buffers.keys()):
            buf = self.buffers[mat_idx]
            if not buf.indices:
                continue
            vcount = len(buf.positions)
            p_min = [min(p[k] for p in buf.positions) for k in range(3)]
            p_max = [max(p[k] for p in buf.positions) for k in range(3)]
            for k in range(3):
                global_min[k] = min(global_min[k], p_min[k])
                global_max[k] = max(global_max[k], p_max[k])

            pos_raw = b"".join(struct.pack("<fff", *p) for p in buf.positions)
            nrm_raw = b"".join(struct.pack("<fff", *n) for n in buf.normals)
            uv_raw = b"".join(struct.pack("<ff", *u) for u in buf.uvs)

            use_u32 = vcount > 65535
            idx_fmt = "<I" if use_u32 else "<H"
            idx_comp = 5125 if use_u32 else 5123
            idx_raw = b"".join(struct.pack(idx_fmt, i) for i in buf.indices)

            bv_pos = push_bytes(pos_raw, 34962)
            bv_nrm = push_bytes(nrm_raw, 34962)
            bv_uv = push_bytes(uv_raw, 34962)
            bv_idx = push_bytes(idx_raw, 34963)

            acc_pos = len(accessors)
            accessors.append({
                "bufferView": bv_pos, "componentType": 5126, "count": vcount,
                "type": "VEC3", "min": p_min, "max": p_max,
            })
            acc_nrm = len(accessors)
            accessors.append({
                "bufferView": bv_nrm, "componentType": 5126, "count": vcount, "type": "VEC3",
            })
            acc_uv = len(accessors)
            accessors.append({
                "bufferView": bv_uv, "componentType": 5126, "count": vcount, "type": "VEC2",
            })
            acc_idx = len(accessors)
            accessors.append({
                "bufferView": bv_idx, "componentType": idx_comp, "count": len(buf.indices), "type": "SCALAR",
            })

            primitives.append({
                "attributes": {"POSITION": acc_pos, "NORMAL": acc_nrm, "TEXCOORD_0": acc_uv},
                "indices": acc_idx,
                "material": mat_idx,
            })
            total_tris += len(buf.indices) // 3

        gltf = {
            "asset": {"version": "2.0", "generator": "GTA-Asansol Procedural GLB Compiler"},
            "scene": 0,
            "scenes": [{"name": self.name, "nodes": [0]}],
            "nodes": [{"name": self.name, "mesh": 0}],
            "meshes": [{"name": self.name, "primitives": primitives}],
            "materials": self.materials,
            "buffers": [{"byteLength": len(bin_data)}],
            "bufferViews": buffer_views,
            "accessors": accessors,
        }
        if gltf_images:
            gltf["images"] = gltf_images
            gltf["textures"] = self.textures
            gltf["samplers"] = self.samplers

        json_bytes = json.dumps(gltf, separators=(",", ":")).encode("utf-8")
        j_pad = (4 - (len(json_bytes) % 4)) % 4
        json_bytes += b" " * j_pad

        b_pad = (4 - (len(bin_data) % 4)) % 4
        bin_data += b"\x00" * b_pad

        total_len = 12 + 8 + len(json_bytes) + 8 + len(bin_data)
        with open(out_path, "wb") as f:
            f.write(struct.pack("<III", 0x46546C67, 2, total_len))
            f.write(struct.pack("<II", len(json_bytes), 0x4E4F534A))
            f.write(json_bytes)
            f.write(struct.pack("<II", len(bin_data), 0x004E4942))
            f.write(bin_data)

        return {
            "file": os.path.basename(out_path),
            "bytes": total_len,
            "triangles": total_tris,
            "materials": len(self.materials),
            "boundsMin": [round(x, 2) for x in global_min],
            "boundsMax": [round(x, 2) for x in global_max],
        }
