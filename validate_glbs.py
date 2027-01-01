#!/usr/bin/env python3
"""
Validates every .glb file in public/models/ against strict glTF 2.0 invariants
and renders a crisp software-shaded 3D turntable contact sheet so geometry
silhouettes, proportions, and winding can be visually audited.
"""

import io
import json
import math
import os
import struct
import sys
from PIL import Image, ImageDraw

ROOT_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
MODEL_DIR = os.path.join(ROOT_DIR, "public", "models")


def parse_glb(path: str):
    with open(path, "rb") as f:
        raw = f.read()
    if len(raw) < 20:
        raise ValueError("File too small")
    magic, version, length = struct.unpack_from("<III", raw, 0)
    if magic != 0x46546C67:
        raise ValueError(f"Bad magic: {hex(magic)}")
    if version != 2:
        raise ValueError(f"Bad version: {version}")
    if length != len(raw):
        raise ValueError(f"Length mismatch: header {length} != actual {len(raw)}")
    j_len, j_type = struct.unpack_from("<II", raw, 12)
    if j_type != 0x4E4F534A:
        raise ValueError("First chunk is not JSON")
    gltf = json.loads(raw[20:20 + j_len].decode("utf-8"))
    b_off = 20 + j_len
    b_len, b_type = struct.unpack_from("<II", raw, b_off)
    if b_type != 0x004E4942:
        raise ValueError("Second chunk is not BIN")
    bin_chunk = raw[b_off + 8:b_off + 8 + b_len]
    return gltf, bin_chunk


def read_accessor(gltf, bin_chunk, acc_idx):
    acc = gltf["accessors"][acc_idx]
    bv = gltf["bufferViews"][acc["bufferView"]]
    off = bv.get("byteOffset", 0) + acc.get("byteOffset", 0)
    cnt = acc["count"]
    ctype = acc["componentType"]
    tmap = {"SCALAR": 1, "VEC2": 2, "VEC3": 3, "VEC4": 4}
    ncomp = tmap[acc["type"]]
    fmap = {5123: ("H", 2), 5125: ("I", 4), 5126: ("f", 4)}
    fc, sz = fmap[ctype]
    fmt = "<" + fc * ncomp
    step = sz * ncomp
    out = []
    for i in range(cnt):
        vals = struct.unpack_from(fmt, bin_chunk, off + i * step)
        out.append(vals[0] if ncomp == 1 else vals)
    return out


def validate_one(path: str):
    gltf, bin_chunk = parse_glb(path)
    issues = []
    total_tris = 0
    mats = gltf.get("materials", [])
    imgs = gltf.get("images", [])
    # Verify embedded PNGs decode cleanly
    for ii, im in enumerate(imgs):
        bv = gltf["bufferViews"][im["bufferView"]]
        s = bv.get("byteOffset", 0)
        blob = bin_chunk[s:s + bv["byteLength"]]
        try:
            pi = Image.open(io.BytesIO(blob))
            pi.load()
        except Exception as e:
            issues.append(f"Image {ii} decode failed: {e}")

    tris_for_render = []
    bmin = [1e9, 1e9, 1e9]
    bmax = [-1e9, -1e9, -1e9]

    for mesh in gltf.get("meshes", []):
        for prim in mesh.get("primitives", []):
            pos = read_accessor(gltf, bin_chunk, prim["attributes"]["POSITION"])
            nrm = read_accessor(gltf, bin_chunk, prim["attributes"]["NORMAL"])
            uv = read_accessor(gltf, bin_chunk, prim["attributes"]["TEXCOORD_0"])
            idx = read_accessor(gltf, bin_chunk, prim["indices"])
            if len(pos) != len(nrm) or len(pos) != len(uv):
                issues.append("Attribute count mismatch")
            if len(idx) % 3 != 0:
                issues.append("Index count not multiple of 3")
            for p in pos:
                for k in range(3):
                    if not math.isfinite(p[k]):
                        issues.append("Non-finite vertex position")
                    bmin[k] = min(bmin[k], p[k])
                    bmax[k] = max(bmax[k], p[k])
            for n in nrm:
                ln = n[0] * n[0] + n[1] * n[1] + n[2] * n[2]
                if not math.isfinite(ln) or ln < 1e-6:
                    issues.append("Degenerate normal")
            max_i = max(idx) if idx else -1
            if max_i >= len(pos):
                issues.append(f"Index out of bounds: {max_i} >= {len(pos)}")
            total_tris += len(idx) // 3
            mat = mats[prim["material"]]
            col = mat["pbrMetallicRoughness"].get("baseColorFactor", [0.75, 0.75, 0.75, 1.0])
            # Approximate tint from base texture average when textured
            if "baseColorTexture" in mat["pbrMetallicRoughness"] and mat.get("alphaMode") != "MASK":
                tex_i = mat["pbrMetallicRoughness"]["baseColorTexture"]["index"]
                src_i = gltf["textures"][tex_i]["source"]
                bv = gltf["bufferViews"][imgs[src_i]["bufferView"]]
                blob = bin_chunk[bv.get("byteOffset", 0):bv.get("byteOffset", 0) + bv["byteLength"]]
                im_s = Image.open(io.BytesIO(blob)).convert("RGB").resize((1, 1))
                r, g, b = im_s.getpixel((0, 0))
                col = [r / 255.0, g / 255.0, b / 255.0, 1.0]
            elif mat.get("alphaMode") == "MASK":
                col = [0.28, 0.50, 0.18, 1.0]
            for t in range(0, len(idx), 3):
                a, b, c = idx[t], idx[t + 1], idx[t + 2]
                tris_for_render.append((pos[a], pos[b], pos[c], col))

    return {
        "file": os.path.basename(path),
        "bytes": os.path.getsize(path),
        "tris": total_tris,
        "mats": len(mats),
        "imgs": len(imgs),
        "min": bmin,
        "max": bmax,
        "issues": issues,
        "render_tris": tris_for_render,
    }


def render_model_tile(info: dict, tile_w: int = 360, tile_h: int = 270) -> Image.Image:
    """Simple painter's-algorithm golden-hour shaded 3/4 preview of a GLB asset."""
    img = Image.new("RGB", (tile_w, tile_h), (232, 206, 174))
    draw = ImageDraw.Draw(img)
    # Soft sky backdrop gradient
    for y in range(tile_h):
        t = y / tile_h
        r = int(124 + 118 * t)
        g = int(156 + 64 * t)
        b = int(198 - 44 * t)
        draw.line((0, y, tile_w, y), fill=(r, g, b))

    bmin, bmax = info["min"], info["max"]
    cx = (bmin[0] + bmax[0]) * 0.5
    cy = (bmin[1] + bmax[1]) * 0.5
    cz = (bmin[2] + bmax[2]) * 0.5
    sx = max(0.01, bmax[0] - bmin[0])
    sy = max(0.01, bmax[1] - bmin[1])
    sz = max(0.01, bmax[2] - bmin[2])
    radius = math.sqrt(sx * sx + sy * sy + sz * sz) * 0.5
    scale = min(tile_w, tile_h) * 0.62 / max(0.5, radius)

    yaw = math.radians(38)
    pitch = math.radians(18)
    cyw, syw = math.cos(yaw), math.sin(yaw)
    cp, sp = math.cos(pitch), math.sin(pitch)
    lx, ly, lz = 0.52, 0.72, 0.46
    ll = math.sqrt(lx * lx + ly * ly + lz * lz)
    lx, ly, lz = lx / ll, ly / ll, lz / ll

    def xform(p):
        x, y, z = p[0] - cx, p[1] - cy, p[2] - cz
        x1 = x * cyw + z * syw
        z1 = -x * syw + z * cyw
        y2 = y * cp - z1 * sp
        z2 = y * sp + z1 * cp
        return (x1, y2, z2)

    # Pixel Z-buffer rasterizer for accurate occlusion of large hull polygons
    zbuf = [-1e9] * (tile_w * tile_h)
    pixels = bytearray(tile_w * tile_h * 3)
    for y in range(tile_h):
        t = y / tile_h
        r = int(124 + 118 * t)
        g = int(156 + 64 * t)
        b = int(198 - 44 * t)
        row_off = y * tile_w * 3
        for x in range(tile_w):
            pixels[row_off + x * 3] = r
            pixels[row_off + x * 3 + 1] = g
            pixels[row_off + x * 3 + 2] = b

    for p0, p1, p2, col in info["render_tris"]:
        q0, q1, q2 = xform(p0), xform(p1), xform(p2)
        ux, uy, uz = q1[0] - q0[0], q1[1] - q0[1], q1[2] - q0[2]
        vx, vy, vz = q2[0] - q0[0], q2[1] - q0[1], q2[2] - q0[2]
        nx = uy * vz - uz * vy
        ny = uz * vx - ux * vz
        nz = ux * vy - uy * vx
        nl = math.sqrt(nx * nx + ny * ny + nz * nz)
        if nl < 1e-8:
            continue
        nx, ny, nz = nx / nl, ny / nl, nz / nl
        diff = max(0.0, nx * lx + ny * ly + nz * lz)
        if nz < 0:
            diff = max(diff, max(0.0, -nx * lx - ny * ly - nz * lz) * 0.55)
        shade = 0.34 + 0.72 * diff
        rr = max(0, min(255, int(col[0] * shade * 255 * 1.04)))
        gg = max(0, min(255, int(col[1] * shade * 255 * 0.99)))
        bb = max(0, min(255, int(col[2] * shade * 255 * 0.92)))

        sx0, sy0, sz0 = tile_w * 0.5 + q0[0] * scale, tile_h * 0.52 - q0[1] * scale, q0[2]
        sx1, sy1, sz1 = tile_w * 0.5 + q1[0] * scale, tile_h * 0.52 - q1[1] * scale, q1[2]
        sx2, sy2, sz2 = tile_w * 0.5 + q2[0] * scale, tile_h * 0.52 - q2[1] * scale, q2[2]
        area = (sx1 - sx0) * (sy2 - sy0) - (sy1 - sy0) * (sx2 - sx0)
        if abs(area) < 0.05:
            continue
        inv_a = 1.0 / area
        minx = max(0, int(min(sx0, sx1, sx2)))
        maxx = min(tile_w - 1, int(max(sx0, sx1, sx2)) + 1)
        miny = max(0, int(min(sy0, sy1, sy2)))
        maxy = min(tile_h - 1, int(max(sy0, sy1, sy2)) + 1)
        for py in range(miny, maxy + 1):
            row = py * tile_w
            for px in range(minx, maxx + 1):
                w0 = ((sx1 - px) * (sy2 - py) - (sy1 - py) * (sx2 - px)) * inv_a
                w1 = ((sx2 - px) * (sy0 - py) - (sy2 - py) * (sx0 - px)) * inv_a
                w2 = 1.0 - w0 - w1
                if w0 >= -1e-4 and w1 >= -1e-4 and w2 >= -1e-4:
                    z = w0 * sz0 + w1 * sz1 + w2 * sz2
                    idx = row + px
                    if z > zbuf[idx]:
                        zbuf[idx] = z
                        pi = idx * 3
                        pixels[pi] = rr
                        pixels[pi + 1] = gg
                        pixels[pi + 2] = bb

    img = Image.frombytes("RGB", (tile_w, tile_h), bytes(pixels))
    draw = ImageDraw.Draw(img)

    # Subtle bottom label bar
    draw.rectangle((0, tile_h - 26, tile_w, tile_h), fill=(24, 24, 28))
    draw.text((10, tile_h - 19), f"{info['file']}  ({info['tris']} tris, {info['bytes']//1024} KB)", fill=(244, 224, 178))
    return img


def main():
    files = sorted(f for f in os.listdir(MODEL_DIR) if f.endswith(".glb"))
    if not files:
        print("No GLB files found!")
        sys.exit(1)
    results = []
    errors = 0
    for f in files:
        path = os.path.join(MODEL_DIR, f)
        info = validate_one(path)
        results.append(info)
        status = "OK" if not info["issues"] else f"ISSUES: {info['issues']}"
        if info["issues"]:
            errors += 1
        print(f"  [{status}] {f:28s} {info['tris']:5d} tris | {info['mats']:2d} mats | {info['imgs']:2d} imgs | {info['bytes']/1024:6.1f} KB | Y:[{info['min'][1]:.2f},{info['max'][1]:.2f}]")

    # Render contact sheet of 9 hero assets
    picks = [
        "shophouse_3f_heritage.glb", "commercial_4f_modern.glb", "corner_bazaar_2f.glb",
        "auto_rickshaw.glb", "toto_erickshaw.glb", "indian_sedan.glb",
        "neem_tree.glb", "ashoka_tree.glb", "vendor_cart.glb",
    ]
    by_name = {r["file"]: r for r in results}
    sheet = Image.new("RGB", (360 * 3, 270 * 3), (24, 24, 28))
    for i, name in enumerate(picks):
        if name in by_name:
            tile = render_model_tile(by_name[name])
            sheet.paste(tile, ((i % 3) * 360, (i // 3) * 270))
    out_sheet = os.path.join(ROOT_DIR, "scripts", "asset_preview_sheet.png")
    sheet.save(out_sheet)
    print(f"\nValidated {len(results)} GLB files ({errors} with issues). Contact sheet saved to {out_sheet}")
    if errors:
        sys.exit(2)


if __name__ == "__main__":
    main()
