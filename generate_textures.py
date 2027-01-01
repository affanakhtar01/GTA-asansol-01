#!/usr/bin/env python3
"""
Procedural PBR texture, sky panorama, botanical alpha-card, and HarfBuzz Bengali
signboard generator for GTA Asansol (Stage 1).

Generates seamless albedo, tangent-space normal, and ORM (AO/Roughness/Metallic)
maps using Pillow's fast C imaging backend so no numpy/blender dependency is required.
"""

import math
import os
import random
from PIL import Image, ImageDraw, ImageFilter, ImageFont, ImageChops

OUT_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "public", "textures")
os.makedirs(OUT_DIR, exist_ok=True)

FONT_SANS = "/usr/share/fonts/truetype/freefont/FreeSans.ttf"
FONT_SANS_OBL = "/usr/share/fonts/truetype/freefont/FreeSansOblique.ttf"
FONT_SERIF = "/usr/share/fonts/truetype/freefont/FreeSerif.ttf"
FONT_LIB_BOLD = "/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf"


def make_tileable_noise(size: int, grid: int, seed: int, min_v: int = 0, max_v: int = 255) -> Image.Image:
    """Create seamless tileable smooth value noise by periodic grid upsampling."""
    rng = random.Random(seed)
    base = [[rng.randint(min_v, max_v) for _ in range(grid)] for _ in range(grid)]
    # Pad periodically by 1 cell on each side so bicubic resize wraps seamlessly
    pad = grid + 2
    img = Image.new("L", (pad, pad))
    px = img.load()
    for y in range(pad):
        sy = (y - 1) % grid
        for x in range(pad):
            sx = (x - 1) % grid
            px[x, y] = base[sy][sx]
    scale = size / grid
    up = img.resize((int(round(pad * scale)), int(round(pad * scale))), Image.BICUBIC)
    off = int(round(scale))
    return up.crop((off, off, off + size, off + size))


def make_fbm(size: int, seed: int, octaves=((8, 0.45), (16, 0.25), (32, 0.18), (64, 0.12))) -> Image.Image:
    """Combine multiple tileable noise octaves into an L-mode fBm height map."""
    acc = [0.0] * (size * size)
    for idx, (grid, weight) in enumerate(octaves):
        layer = make_tileable_noise(size, min(grid, size), seed + idx * 97)
        data = layer.tobytes()
        for i, b in enumerate(data):
            acc[i] += b * weight
    out = bytes(max(0, min(255, int(v))) for v in acc)
    return Image.frombytes("L", (size, size), out)


def height_to_normal(height_img: Image.Image, strength: float = 2.5) -> Image.Image:
    """Convert seamless L-mode height map into an OpenGL tangent-space RGB normal map."""
    w, h = height_img.size
    src = height_img.tobytes()
    out = bytearray(w * h * 3)
    k = 0
    inv = 1.0 / 255.0
    for y in range(h):
        ym = ((y - 1) % h) * w
        yc = y * w
        yp = ((y + 1) % h) * w
        for x in range(w):
            xm = (x - 1) % w
            xp = (x + 1) % w
            tl = src[ym + xm] * inv
            t = src[ym + x] * inv
            tr = src[ym + xp] * inv
            l = src[yc + xm] * inv
            r = src[yc + xp] * inv
            bl = src[yp + xm] * inv
            b = src[yp + x] * inv
            br = src[yp + xp] * inv
            dx = (tr + 2.0 * r + br - tl - 2.0 * l - bl) * strength
            dy = (bl + 2.0 * b + br - tl - 2.0 * t - tr) * strength
            nx = -dx
            ny = dy  # OpenGL Y+ up
            nz = 1.0
            ln = math.sqrt(nx * nx + ny * ny + nz * nz)
            out[k] = max(0, min(255, int((nx / ln * 0.5 + 0.5) * 255.0)))
            out[k + 1] = max(0, min(255, int((ny / ln * 0.5 + 0.5) * 255.0)))
            out[k + 2] = max(0, min(255, int((nz / ln * 0.5 + 0.5) * 255.0)))
            k += 3
    return Image.frombytes("RGB", (w, h), bytes(out))


def pack_orm(ao: Image.Image, rough: Image.Image, metal: Image.Image) -> Image.Image:
    """glTF 2.0 metallicRoughness/occlusion texture: R=AO, G=Roughness, B=Metallic."""
    return Image.merge("RGB", (ao.convert("L"), rough.convert("L"), metal.convert("L")))


def tint_image(gray: Image.Image, dark_rgb, light_rgb) -> Image.Image:
    """Remap L-mode grayscale to an RGB gradient between dark_rgb and light_rgb."""
    data = gray.tobytes()
    out = bytearray(len(data) * 3)
    dr, dg, db = dark_rgb
    lr, lg, lb = light_rgb
    for i, v in enumerate(data):
        t = v / 255.0
        j = i * 3
        out[j] = int(dr + (lr - dr) * t)
        out[j + 1] = int(dg + (lg - dg) * t)
        out[j + 2] = int(db + (lb - db) * t)
    return Image.frombytes("RGB", gray.size, bytes(out))


def save_jpg_or_png(img: Image.Image, name: str, optimize: bool = True):
    path = os.path.join(OUT_DIR, name)
    img.save(path, optimize=optimize)
    return path


def build_asphalt():
    print("  [1/10] Road asphalt PBR (512x512 seamless)...")
    size = 512
    macro = make_fbm(size, 101, ((4, 0.45), (10, 0.3), (24, 0.25)))
    grain = make_tileable_noise(size, 128, 202, 40, 220)
    fine = make_tileable_noise(size, 256, 303, 70, 200)
    # Combine aggregate + macro weathering
    m_b, g_b, f_b = macro.tobytes(), grain.tobytes(), fine.tobytes()
    h_buf = bytearray(size * size)
    for i in range(size * size):
        h_buf[i] = max(0, min(255, int(m_b[i] * 0.35 + g_b[i] * 0.38 + f_b[i] * 0.27)))
    height = Image.frombytes("L", (size, size), bytes(h_buf))

    # Subtle tar cracks
    crack_layer = Image.new("L", (size, size), 255)
    cd = ImageDraw.Draw(crack_layer)
    rng = random.Random(404)
    for _ in range(7):
        x = rng.randint(0, size - 1)
        y = rng.randint(0, size - 1)
        pts = [(x, y)]
        ang = rng.uniform(0, math.tau)
        for _ in range(rng.randint(10, 26)):
            ang += rng.uniform(-0.55, 0.55)
            step = rng.uniform(10, 24)
            x += math.cos(ang) * step
            y += math.sin(ang) * step
            pts.append((x, y))
        for ox in (-size, 0, size):
            for oy in (-size, 0, size):
                shifted = [(px + ox, py + oy) for px, py in pts]
                cd.line(shifted, fill=60, width=rng.choice([1, 2]))
    crack_soft = crack_layer.filter(ImageFilter.GaussianBlur(0.6))
    height = ImageChops.multiply(height, crack_soft)

    # Warm dusty Indian bituminous asphalt color
    albedo = tint_image(height, (42, 41, 40), (108, 102, 95))
    # Subtle warm aggregate flecks (sand/gravel glints)
    rng = random.Random(505)
    ad = ImageDraw.Draw(albedo)
    for _ in range(4200):
        x = rng.randint(0, size - 1)
        y = rng.randint(0, size - 1)
        c = rng.randint(88, 142)
        ad.point((x, y), fill=(c + 6, c + 2, c - 4))
    for _ in range(1800):
        x = rng.randint(0, size - 1)
        y = rng.randint(0, size - 1)
        c = rng.randint(24, 46)
        ad.point((x, y), fill=(c, c, c + 1))

    # Add subtle lighter dusty blotches
    dust = make_fbm(size, 606, ((4, 0.6), (12, 0.4)))
    dust_rgb = tint_image(dust, (0, 0, 0), (146, 124, 98))
    albedo = Image.blend(albedo, dust_rgb, 0.08)

    normal = height_to_normal(height, 3.0)
    # Roughness: mostly matte 0.78-0.93, slightly smoother along dark oil/tar spots
    rough_bytes = bytes(max(165, min(245, 232 - int(v * 0.25))) for v in height.tobytes())
    rough = Image.frombytes("L", (size, size), rough_bytes)
    ao = crack_soft
    metal = Image.new("L", (size, size), 6)
    save_jpg_or_png(albedo, "asphalt_albedo.png")
    save_jpg_or_png(normal, "asphalt_normal.png")
    save_jpg_or_png(pack_orm(ao, rough, metal), "asphalt_orm.png")


def build_pavers():
    print("  [2/10] Interlocking concrete sidewalk pavers...")
    size = 512
    h_img = Image.new("L", (size, size), 48)
    a_img = Image.new("RGB", (size, size), (146, 130, 108))  # sandy mortar
    hd = ImageDraw.Draw(h_img)
    ad = ImageDraw.Draw(a_img)
    rng = random.Random(707)
    rows, cols = 12, 6
    rh = size / rows
    cw = size / cols
    gap = 3
    for r in range(rows):
        off = (cw * 0.5) if (r % 2 == 1) else 0.0
        for c in range(-1, cols + 1):
            x0 = c * cw + off + gap
            y0 = r * rh + gap
            x1 = (c + 1) * cw + off - gap
            y1 = (r + 1) * rh - gap
            # Subtle warm red/ochre/grey alternating Indian sidewalk blocks
            is_terracotta = ((r + c) % 3 == 0)
            v = rng.randint(-12, 12)
            if is_terracotta:
                col = (168 + v, 114 + v // 2, 92 + v // 2)
            else:
                col = (166 + v, 158 + v, 142 + v)
            hd.rounded_rectangle((x0, y0, x1, y1), radius=4, fill=rng.randint(190, 228))
            ad.rounded_rectangle((x0, y0, x1, y1), radius=4, fill=col)

    noise = make_fbm(size, 709, ((16, 0.5), (64, 0.5)))
    noise_rgb = tint_image(noise, (115, 104, 90), (218, 204, 185))
    a_img = Image.blend(a_img, noise_rgb, 0.22)
    h_blur = h_img.filter(ImageFilter.GaussianBlur(1.2))
    h_mix = ImageChops.add(h_blur, noise.point(lambda p: p // 8))
    normal = height_to_normal(h_mix, 4.2)
    ao = h_img.filter(ImageFilter.GaussianBlur(1.8)).point(lambda p: min(255, int(115 + p * 0.55)))
    rough = tint_image(noise, (195, 195, 195), (242, 242, 242)).convert("L")
    metal = Image.new("L", (size, size), 4)
    save_jpg_or_png(a_img, "paver_albedo.png")
    save_jpg_or_png(normal, "paver_normal.png")
    save_jpg_or_png(pack_orm(ao, rough, metal), "paver_orm.png")


def build_curb():
    print("  [3/10] Hazard yellow-black concrete curb...")
    w, h = 512, 128
    img = Image.new("RGB", (w, h), (44, 44, 46))
    d = ImageDraw.Draw(img)
    stripe = w // 4
    for i in range(0, 4, 2):
        d.rectangle((i * stripe, 0, (i + 1) * stripe, h), fill=(214, 164, 46))
    noise = make_fbm(w, 808, ((8, 0.5), (32, 0.3), (64, 0.2))).crop((0, 0, w, h))
    wear = tint_image(noise, (80, 74, 64), (210, 196, 174))
    img = Image.blend(img, wear, 0.26)
    # Grime at lower edge
    gd = ImageDraw.Draw(img, "RGBA")
    for y in range(h):
        t = (y / h) ** 2.2
        gd.line((0, y, w, y), fill=(52, 46, 38, int(t * 115)))
    normal = height_to_normal(noise, 2.2)
    save_jpg_or_png(img, "curb_albedo.png")
    save_jpg_or_png(normal, "curb_normal.png")


def build_plasters():
    print("  [4/10] Weathered West Bengal stucco plaster PBR sets...")
    size = 512
    stucco = make_fbm(size, 901, ((6, 0.32), (16, 0.28), (40, 0.22), (96, 0.18)))
    streaks_small = make_tileable_noise(size, 28, 905, 50, 235)
    streaks = streaks_small.resize((size, size // 6), Image.BICUBIC).resize((size, size), Image.BILINEAR)
    # Vertical weathering darkening mask (top cornice drips + ground damp)
    damp = Image.new("L", (size, size), 255)
    dd = ImageDraw.Draw(damp)
    for y in range(size):
        tn = y / (size - 1)
        top_drip = max(0.0, 1.0 - tn / 0.18) * 0.22
        bot_damp = max(0.0, (tn - 0.72) / 0.28) * 0.38
        val = int(255 * (1.0 - top_drip - bot_damp))
        dd.line((0, y, size, y), fill=val)
    damp_noisy = ImageChops.multiply(damp, streaks.point(lambda p: 170 + int(p * 0.33)))

    palettes = {
        "cream": ((188, 168, 134), (240, 224, 192)),
        "ochre": ((176, 128, 66), (232, 188, 112)),
        "terracotta": ((148, 76, 56), (206, 122, 94)),
        "sage": ((118, 134, 112), (178, 192, 166)),
        "powder_blue": ((116, 142, 160), (178, 202, 214)),
        "concrete": ((118, 116, 110), (172, 168, 160)),
        "warm_pink": ((176, 116, 108), (226, 168, 156)),
        "mustard": ((174, 142, 62), (226, 194, 98)),
    }
    for name, (dk, lt) in palettes.items():
        base = tint_image(stucco, dk, lt)
        dirty = ImageChops.multiply(base, Image.merge("RGB", (damp_noisy, damp_noisy, damp_noisy)))
        save_jpg_or_png(dirty, f"plaster_{name}.png")

    normal = height_to_normal(stucco, 2.0)
    rough = stucco.point(lambda p: 188 + int(p * 0.22))
    ao = damp_noisy.point(lambda p: min(255, 110 + int(p * 0.57)))
    metal = Image.new("L", (size, size), 2)
    save_jpg_or_png(normal, "plaster_normal.png")
    save_jpg_or_png(pack_orm(ao, rough, metal), "plaster_orm.png")


def build_brick():
    print("  [5/10] Bengal running-bond terracotta brick PBR...")
    size = 512
    h_img = Image.new("L", (size, size), 62)
    a_img = Image.new("RGB", (size, size), (144, 132, 116))
    hd = ImageDraw.Draw(h_img)
    ad = ImageDraw.Draw(a_img)
    rng = random.Random(1101)
    rows, cols = 16, 8
    rh, cw = size / rows, size / cols
    for r in range(rows):
        off = cw * 0.5 if r % 2 else 0.0
        for c in range(-1, cols + 1):
            x0, y0 = c * cw + off + 2, r * rh + 2
            x1, y1 = (c + 1) * cw + off - 2, (r + 1) * rh - 2
            rv = rng.randint(-18, 18)
            col = (156 + rv, 82 + rv // 2, 58 + rv // 3)
            hd.rectangle((x0, y0, x1, y1), fill=rng.randint(185, 232))
            ad.rectangle((x0, y0, x1, y1), fill=col)
    noise = make_fbm(size, 1103, ((16, 0.5), (64, 0.5)))
    a_img = Image.blend(a_img, tint_image(noise, (84, 52, 40), (206, 138, 108)), 0.24)
    h_mix = ImageChops.add(h_img.filter(ImageFilter.GaussianBlur(0.8)), noise.point(lambda p: p // 8))
    save_jpg_or_png(a_img, "brick_albedo.png")
    save_jpg_or_png(height_to_normal(h_mix, 4.0), "brick_normal.png")
    ao = h_img.filter(ImageFilter.GaussianBlur(1.4)).point(lambda p: min(255, 115 + int(p * 0.55)))
    rough = noise.point(lambda p: 196 + int(p * 0.2))
    save_jpg_or_png(pack_orm(ao, rough, Image.new("L", (size, size), 4)), "brick_orm.png")


def build_shutters():
    print("  [6/10] Corrugated rolling steel shop shutters...")
    size = 256
    h_img = Image.new("L", (size, size), 128)
    hd = ImageDraw.Draw(h_img)
    slats = 16
    sh = size / slats
    for i in range(slats):
        y0 = int(i * sh)
        y1 = int((i + 1) * sh)
        for y in range(y0, min(size, y1)):
            t = (y - y0) / max(1, (y1 - y0))
            v = int(128 + 100 * math.sin(t * math.pi))
            if t < 0.08 or t > 0.92:
                v = int(v * 0.55)
            hd.line((0, y, size, y), fill=v)
    normal = height_to_normal(h_img, 4.8)
    grime = make_fbm(size, 1205, ((8, 0.5), (32, 0.5)))
    tints = {
        "teal": ((24, 68, 72), (62, 126, 130)),
        "blue": ((30, 56, 92), (72, 108, 152)),
        "maroon": ((76, 28, 34), (138, 56, 62)),
        "silver": ((104, 110, 116), (176, 182, 188)),
        "ochre": ((118, 86, 36), (186, 144, 68)),
    }
    for name, (dk, lt) in tints.items():
        col = tint_image(h_img, dk, lt)
        col = Image.blend(col, tint_image(grime, (76, 64, 52), (168, 154, 132)), 0.16)
        save_jpg_or_png(col, f"shutter_{name}.png")
    save_jpg_or_png(normal, "shutter_normal.png")
    rough = h_img.point(lambda p: 112 + int((255 - p) * 0.3))
    metal = Image.new("L", (size, size), 185)
    save_jpg_or_png(pack_orm(h_img.point(lambda p: 135 + int(p * 0.45)), rough, metal), "shutter_orm.png")


def build_windows():
    print("  [7/10] Recessed window glass & louvered shutter textures...")
    size = 256
    img = Image.new("RGB", (size, size), (28, 42, 54))
    d = ImageDraw.Draw(img)
    # Soft warm interior reflection / sky bounce gradient
    for y in range(size):
        t = y / size
        r = int(42 + 48 * (1 - t) + 28 * math.sin(t * math.pi))
        g = int(58 + 56 * (1 - t) + 18 * math.sin(t * math.pi))
        b = int(76 + 64 * (1 - t))
        d.line((0, y, size, y), fill=(r, g, b))
    # Subtle soft curtain pleats inside window
    for x in range(0, 62, 12):
        d.rectangle((x, 10, x + 7, size - 10), fill=(122, 106, 86))
    for x in range(size - 62, size, 12):
        d.rectangle((x, 10, x + 7, size - 10), fill=(116, 100, 82))
    # Diagonal crisp glass reflection band
    d.polygon([(30, 0), (88, 0), (20, size), (0, size)], fill=(214, 198, 174))
    img = Image.blend(img, Image.new("RGB", (size, size), (38, 56, 74)), 0.35)
    # Outer wood/aluminum frame + center crossbars + iron grille lines
    d = ImageDraw.Draw(img)
    d.rectangle((0, 0, size - 1, size - 1), outline=(54, 42, 34), width=14)
    d.line((size // 2, 0, size // 2, size), fill=(54, 42, 34), width=8)
    d.line((0, int(size * 0.38), size, int(size * 0.38)), fill=(54, 42, 34), width=6)
    # Traditional West Bengal window security iron grille bars
    for gx in range(32, size, 32):
        d.line((gx, 14, gx, size - 14), fill=(32, 34, 38), width=3)
    for gy in range(44, size - 14, 46):
        d.line((14, gy, size - 14, gy), fill=(32, 34, 38), width=3)
    save_jpg_or_png(img, "window_glass.png")

    # Warm shop interior glow texture (for dusk / ground floor storefronts)
    shop = Image.new("RGB", (size, size), (84, 62, 42))
    sd = ImageDraw.Draw(shop)
    for y in range(size):
        t = y / size
        sd.line((0, y, size, y), fill=(int(184 - 92 * t), int(146 - 78 * t), int(92 - 52 * t)))
    # Shelves silhouette
    for sy in (60, 118, 176):
        sd.rectangle((14, sy, size - 14, sy + 8), fill=(56, 42, 30))
        rng = random.Random(1300 + sy)
        bx = 22
        while bx < size - 32:
            bw = rng.randint(10, 22)
            bh = rng.randint(18, 36)
            col = rng.choice([(196, 86, 56), (222, 182, 66), (72, 134, 152), (218, 212, 198), (94, 146, 88)])
            sd.rectangle((bx, sy - bh, bx + bw, sy), fill=col)
            bx += bw + rng.randint(3, 8)
    sd.rectangle((0, 0, size - 1, size - 1), outline=(44, 38, 34), width=10)
    save_jpg_or_png(shop, "shop_interior.png")


def build_botanical_textures():
    print("  [8/10] Botanical cutout leaf cards (Neem & Ashoka) + bark...")
    size = 512
    # Neem / Peepal lush compound twig cluster (RGBA alpha cutout)
    neem = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    d = ImageDraw.Draw(neem)
    rng = random.Random(1401)
    # Branching woody twigs from bottom-center
    twigs = [
        [(256, 495), (252, 360), (242, 210), (248, 86)],
        [(252, 360), (168, 290), (88, 214)],
        [(252, 345), (344, 275), (422, 196)],
        [(246, 250), (156, 178), (104, 112)],
        [(246, 240), (346, 168), (398, 102)],
        [(254, 415), (144, 376), (74, 336)],
        [(254, 405), (366, 364), (438, 318)],
    ]
    for path in twigs:
        for i in range(len(path) - 1):
            w = max(3, 9 - i * 2)
            d.line((path[i], path[i + 1]), fill=(86, 66, 42, 255), width=w)
        # Draw compound leaflets along each twig
        for i in range(len(path) - 1):
            x0, y0 = path[i]
            x1, y1 = path[i + 1]
            dx, dy = x1 - x0, y1 - y0
            ang_base = math.atan2(dy, dx)
            steps = 5 if i == 0 else 4
            for s in range(1, steps + 1):
                t = s / steps
                bx = x0 + dx * t
                by = y0 + dy * t
                for side in (-1, 1):
                    ang = ang_base + side * rng.uniform(0.55, 1.05)
                    llen = rng.uniform(54, 84)
                    lwid = rng.uniform(16, 24)
                    g_val = rng.randint(88, 146)
                    r_val = rng.randint(int(g_val * 0.52), int(g_val * 0.76))
                    b_val = rng.randint(22, 44)
                    # Smooth tapered teardrop leaflet outline
                    pts = []
                    ca, sa = math.cos(ang), math.sin(ang)
                    nx, ny = -sa, ca
                    for k in range(10):
                        u = k / 9.0
                        w_prof = math.sin(u * math.pi) ** 0.75 * (1.0 - 0.25 * u) * lwid
                        pts.append((bx + ca * llen * u + nx * w_prof, by + sa * llen * u + ny * w_prof))
                    for k in range(9, -1, -1):
                        u = k / 9.0
                        w_prof = math.sin(u * math.pi) ** 0.75 * (1.0 - 0.25 * u) * lwid
                        pts.append((bx + ca * llen * u - nx * w_prof, by + sa * llen * u - ny * w_prof))
                    d.polygon(pts, fill=(r_val, g_val, b_val, 255))
                    tx, ty = bx + ca * llen * 0.94, by + sa * llen * 0.94
                    d.line((bx, by, tx, ty), fill=(min(255, r_val + 26), min(255, g_val + 30), b_val + 10, 255), width=2)
    # Extra lush inner leaves with tapered organic shape
    for _ in range(56):
        bx = rng.uniform(116, 396)
        by = rng.uniform(96, 398)
        ang = rng.uniform(0, math.tau)
        llen = rng.uniform(44, 68)
        lwid = rng.uniform(14, 21)
        ca, sa = math.cos(ang), math.sin(ang)
        nx, ny = -sa, ca
        pts = []
        for k in range(8):
            u = k / 7.0
            w_prof = math.sin(u * math.pi) ** 0.75 * (1.0 - 0.2 * u) * lwid
            pts.append((bx + ca * llen * u + nx * w_prof, by + sa * llen * u + ny * w_prof))
        for k in range(7, -1, -1):
            u = k / 7.0
            w_prof = math.sin(u * math.pi) ** 0.75 * (1.0 - 0.2 * u) * lwid
            pts.append((bx + ca * llen * u - nx * w_prof, by + sa * llen * u - ny * w_prof))
        g_val = rng.randint(96, 158)
        r_val = rng.randint(int(g_val * 0.58), int(g_val * 0.82))
        b_val = rng.randint(24, 48)
        d.polygon(pts, fill=(r_val, g_val, b_val, 255))
        d.line((bx, by, bx + ca * llen * 0.9, by + sa * llen * 0.9), fill=(min(255, r_val + 22), min(255, g_val + 26), b_val + 8, 255), width=1)
    save_jpg_or_png(neem, "leaf_neem_rgba.png")

    # Ashoka / Palm slender frond RGBA card
    frond = Image.new("RGBA", (512, 256), (0, 0, 0, 0))
    fd = ImageDraw.Draw(frond)
    fd.line((8, 128, 502, 128), fill=(78, 92, 38, 255), width=7)
    rng = random.Random(1402)
    for i in range(28):
        x = 24 + i * 16.5
        t = i / 27.0
        blen = (1.0 - abs(t - 0.35) * 1.15) * 114
        blen = max(24, blen)
        for side in (-1, 1):
            tip_x = x + 36 + rng.uniform(-6, 8)
            tip_y = 128 + side * blen
            g_val = rng.randint(86, 138)
            r_val = rng.randint(int(g_val * 0.54), int(g_val * 0.78))
            b_val = rng.randint(24, 44)
            fd.polygon([(x - 5, 128), (x + 12, 128 + side * blen * 0.42), (tip_x, tip_y), (x + 3, 128)], fill=(r_val, g_val, b_val, 255))
    save_jpg_or_png(frond, "leaf_ashoka_rgba.png")

    # Furrowed tropical tree bark
    bsize = 256
    bfbm = make_fbm(bsize, 1409, ((8, 0.4), (24, 0.35), (64, 0.25)))
    # Stretch vertically for bark fissures
    bark_h = bfbm.resize((bsize, bsize // 3), Image.BICUBIC).resize((bsize, bsize), Image.BILINEAR)
    bark_a = tint_image(bark_h, (48, 38, 28), (112, 94, 72))
    save_jpg_or_png(bark_a, "bark_albedo.png")
    save_jpg_or_png(height_to_normal(bark_h, 4.2), "bark_normal.png")


def build_sky_equirect():
    print("  [9/10] Equirectangular sky domes (Golden Hour, Afternoon, Dusk)...")
    w, h = 1024, 512

    moods = {
        "sky_golden.png": {
            "zenith": (48, 92, 152),
            "mid": (152, 168, 186),
            "horizon": (244, 186, 118),
            "ground": (92, 72, 54),
            "sun_color": (255, 232, 178),
            "sun_u": 0.28,
            "sun_v": 0.34,
            "cloud_tint": (255, 224, 182),
            "cloud_alpha": 0.34,
        },
        "sky_afternoon.png": {
            "zenith": (46, 112, 194),
            "mid": (132, 184, 228),
            "horizon": (224, 218, 198),
            "ground": (106, 94, 78),
            "sun_color": (255, 246, 214),
            "sun_u": 0.34,
            "sun_v": 0.25,
            "cloud_tint": (252, 250, 244),
            "cloud_alpha": 0.28,
        },
        "sky_dusk.png": {
            "zenith": (22, 30, 68),
            "mid": (74, 66, 112),
            "horizon": (232, 118, 72),
            "ground": (38, 32, 34),
            "sun_color": (255, 164, 92),
            "sun_u": 0.26,
            "sun_v": 0.44,
            "cloud_tint": (248, 146, 108),
            "cloud_alpha": 0.32,
        },
    }

    clouds_base = make_fbm(512, 1601, ((4, 0.48), (10, 0.28), (22, 0.24)))
    clouds_stretched = clouds_base.resize((w, h // 2), Image.BICUBIC)

    for fname, cfg in moods.items():
        buf = bytearray(w * h * 3)
        zen, mid, hor, grd = cfg["zenith"], cfg["mid"], cfg["horizon"], cfg["ground"]
        sc = cfg["sun_color"]
        su, sv = cfg["sun_u"], cfg["sun_v"]
        k = 0
        for y in range(h):
            v = y / (h - 1)
            if v < 0.5:
                elev = 1.0 - v * 2.0  # 1 at zenith, 0 at horizon
                if elev < 0.35:
                    t = elev / 0.35
                    br = hor[0] + (mid[0] - hor[0]) * (t ** 0.72)
                    bg = hor[1] + (mid[1] - hor[1]) * (t ** 0.72)
                    bb = hor[2] + (mid[2] - hor[2]) * (t ** 0.72)
                else:
                    t = (elev - 0.35) / 0.65
                    br = mid[0] + (zen[0] - mid[0]) * (t ** 0.85)
                    bg = mid[1] + (zen[1] - mid[1]) * (t ** 0.85)
                    bb = mid[2] + (zen[2] - mid[2]) * (t ** 0.85)
            else:
                t = min(1.0, (v - 0.5) / 0.22)
                br = hor[0] * 0.85 + (grd[0] - hor[0] * 0.85) * t
                bg = hor[1] * 0.82 + (grd[1] - hor[1] * 0.82) * t
                bb = hor[2] * 0.78 + (grd[2] - hor[2] * 0.78) * t
            for x in range(w):
                u = x / w
                du = u - su
                if du > 0.5:
                    du -= 1.0
                if du < -0.5:
                    du += 1.0
                dv = (v - sv) * 0.55
                dist2 = du * du + dv * dv
                # Soft solar halo + bright disc
                halo = math.exp(-dist2 * 38.0) * 0.55
                disc = math.exp(-dist2 * 2200.0) * 1.4
                glow = min(1.0, halo + disc)
                r = br + (sc[0] - br) * glow
                g = bg + (sc[1] - bg) * glow
                b = bb + (sc[2] - bb) * glow
                buf[k] = max(0, min(255, int(r)))
                buf[k + 1] = max(0, min(255, int(g)))
                buf[k + 2] = max(0, min(255, int(b)))
                k += 3
        img = Image.frombytes("RGB", (w, h), bytes(buf))
        # Overlay soft wispy high-altitude clouds in upper hemisphere
        c_rgba = Image.new("RGBA", (w, h), (0, 0, 0, 0))
        ct = cfg["cloud_tint"]
        c_data = clouds_stretched.tobytes()
        alpha_arr = bytearray(w * (h // 2) * 4)
        for y in range(h // 2):
            vfade = math.sin((y / (h // 2)) * math.pi) ** 0.8
            for x in range(w):
                idx = y * w + x
                val = c_data[idx]
                a = max(0.0, (val - 128) / 127.0)
                a = (a ** 1.35) * cfg["cloud_alpha"] * vfade
                j = idx * 4
                alpha_arr[j] = ct[0]
                alpha_arr[j + 1] = ct[1]
                alpha_arr[j + 2] = ct[2]
                alpha_arr[j + 3] = int(max(0, min(255, a * 255)))
        cloud_top = Image.frombytes("RGBA", (w, h // 2), bytes(alpha_arr))
        c_rgba.paste(cloud_top, (0, 0))
        img = Image.alpha_composite(img.convert("RGBA"), c_rgba).convert("RGB")
        save_jpg_or_png(img, fname)

    # Contact AO decal (soft dark radial gradient)
    ao_size = 128
    ao = Image.new("RGBA", (ao_size, ao_size), (0, 0, 0, 0))
    ao_d = ImageDraw.Draw(ao)
    cx = cy = ao_size / 2.0
    for y in range(ao_size):
        for x in range(ao_size):
            dx = (x - cx) / (ao_size * 0.46)
            dy = (y - cy) / (ao_size * 0.46)
            d2 = dx * dx + dy * dy
            if d2 < 1.0:
                a = int((1.0 - d2) ** 1.8 * 175)
                ao_d.point((x, y), fill=(12, 10, 8, a))
    save_jpg_or_png(ao, "contact_ao.png")


def load_font(path: str, size: int) -> ImageFont.FreeTypeFont:
    try:
        return ImageFont.truetype(path, size)
    except Exception:
        return ImageFont.load_default()


def build_signboards_and_decals():
    print("  [10/10] Bengali + English Asansol shopfront signboards & road decals...")
    f_bn_lg = load_font(FONT_SANS, 48)
    f_bn_sm = load_font(FONT_SANS, 34)
    f_en_lg = load_font(FONT_LIB_BOLD, 30)
    f_en_sm = load_font(FONT_LIB_BOLD, 20)
    f_hw_bn = load_font(FONT_SANS, 54)
    f_hw_en = load_font(FONT_LIB_BOLD, 40)

    signs = [
        ("sign_mistanna.png", (152, 22, 28), (244, 198, 62), (255, 246, 220),
         "আসানসোল মিষ্টান্ন ভাণ্ডার", "ASANSOL MISTANNA BHANDAR  •  SWEETS & SNACKS"),
        ("sign_medical.png", (236, 244, 242), (18, 118, 86), (14, 72, 54),
         "বর্ধমান মেডিক্যাল হল", "BURDWAN MEDICAL HALL  •  PHARMACY 24×7"),
        ("sign_hardware.png", (22, 58, 116), (242, 194, 48), (255, 250, 232),
         "জি. টি. রোড হার্ডওয়্যার", "G.T. ROAD HARDWARE & PAINTS"),
        ("sign_bastralaya.png", (112, 24, 68), (244, 196, 86), (255, 238, 204),
         "রবীন্দ্র বস্ত্রালয়", "RABINDRA BASTRALAYA  •  SAREES & GARMENTS"),
        ("sign_electronics.png", (18, 36, 74), (246, 134, 34), (255, 255, 255),
         "মা কালী ইলেকট্রনিক্স", "MAA KALI ELECTRONICS  •  MOBILE & SERVICE"),
        ("sign_tea.png", (232, 178, 42), (108, 32, 18), (58, 24, 12),
         "শিল্পাঞ্চল টি স্টল", "SHILPANCHAL TEA & TIFFIN HOUSE"),
        ("sign_jewellers.png", (72, 18, 22), (236, 188, 72), (252, 218, 112),
         "বৈশাখী জুয়েলার্স", "BAISAKHI JEWELLERS  •  916 HALLMARKED"),
        ("sign_books.png", (24, 88, 62), (242, 232, 196), (255, 250, 234),
         "সেন্ট্রাল বুক ডিপো", "CENTRAL BOOK DEPOT  •  BOOKS & STATIONERY"),
        ("sign_motors.png", (36, 40, 48), (228, 66, 44), (246, 244, 238),
         "নিউ কয়লাঞ্চল মোটরস", "NEW KOYLANCHAL MOTORS  •  AUTO SPARES"),
        ("sign_hotel.png", (18, 66, 98), (238, 188, 64), (255, 248, 226),
         "হোটেল সোনার বাংলা", "HOTEL SONAR BANGLA  •  FAMILY AC DINING"),
        ("sign_bakery.png", (118, 56, 28), (246, 216, 146), (255, 244, 218),
         "ইন্ডিয়ান বেকার্স", "ASANSOL BAKERS  •  CAKES & CONFECTIONERY"),
        ("sign_bank.png", (238, 242, 248), (24, 62, 134), (18, 46, 108),
         "পশ্চিমবঙ্গ বাণিজ্য ব্যাংক", "ASANSOL CITY BRANCH  •  ATM OPEN"),
    ]

    grime_tex = make_fbm(256, 1801, ((6, 0.5), (24, 0.5)))
    for fname, bg, border, fg, bn_text, en_text in signs:
        w, h = 512, 176
        img = Image.new("RGB", (w, h), bg)
        d = ImageDraw.Draw(img)
        # Double frame border
        d.rectangle((6, 6, w - 7, h - 7), outline=border, width=5)
        d.rectangle((14, 14, w - 15, h - 15), outline=border, width=2)
        # Corner ornaments
        for cx, cy in ((20, 20), (w - 20, 20), (20, h - 20), (w - 20, h - 20)):
            d.ellipse((cx - 4, cy - 4, cx + 4, cy + 4), fill=border)
        # Bengali headline (shaped via HarfBuzz/raqm, auto-fitted inside safe margins)
        bn_size = 48
        while bn_size >= 24:
            fnt = load_font(FONT_SANS, bn_size)
            bbox = d.textbbox((0, 0), bn_text, font=fnt)
            tw, th = bbox[2] - bbox[0], bbox[3] - bbox[1]
            if tw <= w - 68:
                break
            bn_size -= 2
        d.text(((w - tw) / 2, 26 + (56 - th) / 2), bn_text, font=fnt, fill=fg)
        # Divider rule
        d.line((44, 102, w - 44, 102), fill=border, width=2)
        # English subtitle (auto-fitted inside safe margins)
        en_size = 24
        while en_size >= 13:
            f_sub = load_font(FONT_LIB_BOLD, en_size)
            eb = d.textbbox((0, 0), en_text, font=f_sub)
            ew, eh = eb[2] - eb[0], eb[3] - eb[1]
            if ew <= w - 64:
                break
            en_size -= 1
        d.text(((w - ew) / 2, 118 + (28 - eh) / 2), en_text, font=f_sub, fill=border if bg != (236, 244, 242) and bg != (238, 242, 248) else fg)
        # Light sun-faded weathering
        weath = tint_image(grime_tex.resize((w, h)), (120, 108, 92), (242, 232, 214))
        img = Image.blend(img, weath, 0.11)
        save_jpg_or_png(img, fname)

    # Authentic NH-19 / G.T. Road overhead green directional highway gantry sign
    hw = Image.new("RGB", (1024, 320), (14, 102, 58))
    hd = ImageDraw.Draw(hw)
    hd.rounded_rectangle((12, 12, 1012, 308), radius=14, outline=(244, 244, 238), width=8)
    hd.text((64, 42), "↑  আসানসোল বাজার   ১.২ কিমি", font=f_hw_bn, fill=(248, 248, 242))
    hd.text((130, 114), "ASANSOL BAZAR  •  NH-19 (G.T. ROAD)", font=f_hw_en, fill=(248, 248, 242))
    hd.line((48, 178, 976, 178), fill=(240, 240, 234), width=3)
    hd.text((64, 198), "← বার্নপুর  ৫ কিমি          দুর্গাপুর  ৪২ কিমি →", font=f_bn_sm, fill=(248, 248, 242))
    hd.text((64, 248), "BURNPUR 5 KM                      DURGAPUR 42 KM", font=f_en_lg, fill=(248, 248, 242))
    save_jpg_or_png(hw, "sign_highway_gt.png")

    # Small weathered vertical/hanging shopboard accents
    chai = Image.new("RGB", (256, 384), (240, 190, 48))
    cd = ImageDraw.Draw(chai)
    cd.rectangle((8, 8, 248, 376), outline=(112, 32, 18), width=6)
    cd.text((34, 44), "গরম চা", font=f_bn_lg, fill=(104, 22, 14))
    cd.text((40, 122), "CHAI • SINGARA", font=f_en_sm, fill=(58, 24, 12))
    cd.ellipse((78, 172, 178, 272), fill=(112, 32, 18))
    cd.text((100, 204), "₹10", font=f_en_lg, fill=(248, 224, 120))
    cd.text((54, 302), "আসানসোল", font=f_bn_sm, fill=(104, 22, 14))
    save_jpg_or_png(chai, "sign_hanging_chai.png")


if __name__ == "__main__":
    print("Generating GTA Asansol PBR textures & Bengali signboards...")
    build_asphalt()
    build_pavers()
    build_curb()
    build_plasters()
    build_brick()
    build_shutters()
    build_windows()
    build_botanical_textures()
    build_sky_equirect()
    build_signboards_and_decals()
    files = sorted(os.listdir(OUT_DIR))
    total_kb = sum(os.path.getsize(os.path.join(OUT_DIR, f)) for f in files) / 1024
    print(f"Done! Wrote {len(files)} textures ({total_kb:.1f} KB total) to {OUT_DIR}")
