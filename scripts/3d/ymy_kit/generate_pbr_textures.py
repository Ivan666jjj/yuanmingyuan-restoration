#!/usr/bin/env python3
"""
Shared tileable PBR texture generator for Yuanmingyuan 3D restorations (ymy_kit).
Zero external assets — pure Python + Pillow with deterministic seeds.

Generates into scripts/3d/ymy_kit/textures/:
- 512x512 seamless JPEG PBR triplets (*_alb.jpg, *_nrm.jpg, *_rgh.jpg) for stone,
  masonry, walls, lacquered timber, corrugated gray/glazed barrel tiles, bronze,
  early-autumn turf, and fissured tree bark.
- 1024x256 seamless-X Qing blue-green-gold Hexi architrave painted band.
- 3 layered 512x512 RGBA feathered foliage cutout sprays (pine, willow, ginkgo)
  with edge-matched RGB backgrounds (zero bilinear black/white halos) + normal maps.

License: MIT (script) / CC BY-SA 4.0 (generated textures).
"""

import math
import random
from pathlib import Path
from PIL import Image, ImageChops, ImageDraw

OUT_DIR = Path(__file__).resolve().parent / "textures"
OUT_DIR.mkdir(parents=True, exist_ok=True)
S = 512


def _clamp(v):
    return 0 if v < 0 else (255 if v > 255 else int(v))


def _save_jpg(im, name, quality=82):
    p = OUT_DIR / f"{name}.jpg"
    im.convert("RGB").save(p, "JPEG", quality=quality, optimize=True)
    return p


def _save_png(im, name):
    p = OUT_DIR / f"{name}.png"
    im.save(p, "PNG", optimize=True)
    return p


def tileable_fbm(size, base_freq=4, octaves=4, seed=1744):
    """Fast tileable value noise FBM returned as float list in [0, 1]."""
    rng = random.Random(seed)
    acc = [0.0] * (size * size)
    amp = 0.5
    norm = 0.0
    freq = base_freq
    for _ in range(octaves):
        grid = [rng.random() for _ in range(freq * freq)]
        layer = Image.new("L", (freq, freq))
        layer.putdata([int(v * 255) for v in grid])
        # Wrap padding by 1 cell so bilinear resize is seamlessly tileable
        pad = Image.new("L", (freq + 2, freq + 2))
        pad.paste(layer, (1, 1))
        pad.paste(layer.crop((freq - 1, 0, freq, freq)), (0, 1))
        pad.paste(layer.crop((0, 0, 1, freq)), (freq + 1, 1))
        pad.paste(layer.crop((0, freq - 1, freq, freq)), (1, 0))
        pad.paste(layer.crop((0, 0, freq, 1)), (1, freq + 1))
        pad.putpixel((0, 0), layer.getpixel((freq - 1, freq - 1)))
        pad.putpixel((freq + 1, 0), layer.getpixel((0, freq - 1)))
        pad.putpixel((0, freq + 1), layer.getpixel((freq - 1, 0)))
        pad.putpixel((freq + 1, freq + 1), layer.getpixel((0, 0)))
        up = pad.resize((size + int(size / freq) * 2, size + int(size / freq) * 2), Image.Resampling.BICUBIC)
        off = int(size / freq)
        crop = up.crop((off, off, off + size, off + size))
        data = list(crop.getdata())
        for i, val in enumerate(data):
            acc[i] += (val / 255.0) * amp
        norm += amp
        amp *= 0.5
        freq = min(size // 2, freq * 2)
    inv = 1.0 / max(1e-6, norm)
    return [v * inv for v in acc]


def height_to_normal(height_im, strength=2.5):
    """Wrap-around Sobel tangent-space normal map."""
    w, h = height_im.size
    px = list(height_im.getdata())

    def at(x, y):
        return px[(y % h) * w + (x % w)] / 255.0

    out = []
    for y in range(h):
        for x in range(w):
            dx = (at(x + 1, y - 1) + 2.0 * at(x + 1, y) + at(x + 1, y + 1)) - (
                at(x - 1, y - 1) + 2.0 * at(x - 1, y) + at(x - 1, y + 1)
            )
            dy = (at(x - 1, y + 1) + 2.0 * at(x, y + 1) + at(x + 1, y + 1)) - (
                at(x - 1, y - 1) + 2.0 * at(x, y - 1) + at(x + 1, y - 1)
            )
            nx = -dx * strength
            ny = dy * strength
            nz = 1.0
            ln = math.sqrt(nx * nx + ny * ny + nz * nz)
            out.append((_clamp((nx / ln * 0.5 + 0.5) * 255), _clamp((ny / ln * 0.5 + 0.5) * 255), _clamp((nz / ln * 0.5 + 0.5) * 255)))
    nm = Image.new("RGB", (w, h))
    nm.putdata(out)
    return nm


def write_triplet(prefix, alb, h_data, rgh, norm_strength=2.6, size=S, jpg_q=82):
    im_a = Image.new("RGB", (size, size))
    im_a.putdata(alb)
    _save_jpg(im_a, f"{prefix}_alb", jpg_q)
    im_r = Image.new("L", (size, size))
    im_r.putdata(rgh)
    _save_jpg(im_r, f"{prefix}_rgh", jpg_q)
    im_h = Image.new("L", (size, size))
    im_h.putdata(h_data)
    _save_jpg(height_to_normal(im_h, norm_strength), f"{prefix}_nrm", jpg_q)


def gen_stone_and_masonry():
    # 1. Fangshan white marble (汉白玉)
    n1 = tileable_fbm(S, 5, 4, 1701)
    n2 = tileable_fbm(S, 14, 3, 1702)
    alb, h, rgh = [], [], []
    for y in range(S):
        row_j = 1.0 if (y % 128 < 2 or y % 128 > 126) else 0.0
        shift = 128 if (y // 128) % 2 else 0
        for x in range(S):
            i = y * S + x
            col_j = 1.0 if ((x + shift) % 256 < 2 or (x + shift) % 256 > 254) else 0.0
            j = max(row_j, col_j)
            vein = abs(math.sin((x * 0.018 + y * 0.011 + n1[i] * 3.8) * math.pi))
            vein_m = (1.0 - vein) ** 5
            if j > 0.5:
                alb.append((150, 145, 136))
                h.append(62)
                rgh.append(212)
            else:
                base = 204 + (n1[i] - 0.5) * 26 + (n2[i] - 0.5) * 14 - vein_m * 26
                alb.append((_clamp(base + 3), _clamp(base), _clamp(base - 8)))
                h.append(_clamp(165 + (n2[i] - 0.5) * 44 - vein_m * 24))
                rgh.append(_clamp(108 + (1.0 - n2[i]) * 46 + vein_m * 28))
    write_triplet("marble_white", alb, h, rgh, norm_strength=2.2)

    # 2. Aged carved limestone/marble (陈年汉白玉 / 西洋楼雕石)
    n1 = tileable_fbm(S, 6, 4, 1703)
    n2 = tileable_fbm(S, 16, 3, 1704)
    alb, h, rgh = [], [], []
    for y in range(S):
        for x in range(S):
            i = y * S + x
            w = n1[i] * 0.65 + n2[i] * 0.35
            row_j = 1.0 if y % 128 < 2 else 0.0
            col_j = 1.0 if ((x + (64 if (y // 128) % 2 else 0)) % 128 < 2) else 0.0
            j = max(row_j, col_j)
            if j > 0.5:
                alb.append((110, 106, 98))
                h.append(55)
                rgh.append(228)
            else:
                b = 172 + (w - 0.5) * 42
                alb.append((_clamp(b + 4), _clamp(b - 1), _clamp(b - 12)))
                h.append(_clamp(142 + (n2[i] - 0.5) * 72))
                rgh.append(_clamp(136 + (1.0 - w) * 64))
    write_triplet("marble_aged", alb, h, rgh, norm_strength=2.8)

    # 3. Coursed ashlar water-bank masonry (青石驳岸)
    n1 = tileable_fbm(S, 6, 4, 1705)
    rng = random.Random(1705)
    rows, cols = 8, 4
    rh, cw = S // rows, S // cols
    shift_b = {(r, c): rng.randint(-14, 14) for r in range(rows) for c in range(cols)}
    alb, h, rgh = [], [], []
    for y in range(S):
        r = y // rh
        ry = y % rh
        off = (cw // 2) if (r % 2) else 0
        for x in range(S):
            i = y * S + x
            xx = (x + off) % S
            c = xx // cw
            rx = xx % cw
            j = 1.0 if (ry < 3 or rx < 3) else 0.0
            n = n1[i]
            if j > 0.5:
                alb.append((72, 70, 65))
                h.append(48)
                rgh.append(236)
            else:
                v = 114 + shift_b[(r, c)] + (n - 0.5) * 32
                alb.append((_clamp(v + 3), _clamp(v + 1), _clamp(v - 6)))
                h.append(_clamp(160 + (n - 0.5) * 62))
                rgh.append(_clamp(182 + (1.0 - n) * 52))
    write_triplet("stone_revetment", alb, h, rgh, norm_strength=3.6)

    # 4. Staggered Qing courtyard gray paving brick (青砖墁地)
    n1 = tileable_fbm(S, 8, 4, 1707)
    rng = random.Random(1707)
    rows, cols = 16, 8
    rh, cw = S // rows, S // cols
    shift_c = {(r, c): rng.randint(-12, 12) for r in range(rows) for c in range(cols)}
    alb, h, rgh = [], [], []
    for y in range(S):
        r = y // rh
        ry = y % rh
        off = (cw // 2) if (r % 2) else 0
        for x in range(S):
            i = y * S + x
            xx = (x + off) % S
            c = xx // cw
            rx = xx % cw
            j = 1.0 if (ry < 2 or rx < 2) else 0.0
            n = n1[i]
            if j > 0.5:
                alb.append((64, 62, 58))
                h.append(55)
                rgh.append(238)
            else:
                v = 104 + shift_c[(r, c)] + (n - 0.5) * 24
                alb.append((_clamp(v + 1), _clamp(v), _clamp(v - 3)))
                h.append(_clamp(162 + (n - 0.5) * 44))
                rgh.append(_clamp(188 + (1.0 - n) * 46))
    write_triplet("courtyard_brick", alb, h, rgh, norm_strength=3.2)

    # 5. Imperial dressed limestone/bluestone plaza slabs (青石御道 / 西洋楼铺地)
    n1 = tileable_fbm(S, 5, 4, 1709)
    rng = random.Random(1709)
    rows, cols = 4, 2
    rh, cw = S // rows, S // cols
    shift_r = {(r, c): rng.randint(-10, 12) for r in range(rows) for c in range(cols)}
    alb, h, rgh = [], [], []
    for y in range(S):
        r = y // rh
        ry = y % rh
        off = (cw // 2) if (r % 2) else 0
        for x in range(S):
            i = y * S + x
            xx = (x + off) % S
            c = xx // cw
            rx = xx % cw
            j = 1.0 if (ry < 3 or rx < 3) else 0.0
            n = n1[i]
            if j > 0.5:
                alb.append((94, 92, 86))
                h.append(58)
                rgh.append(225)
            else:
                v = 148 + shift_r[(r, c)] + (n - 0.5) * 26
                alb.append((_clamp(v + 4), _clamp(v + 1), _clamp(v - 5)))
                h.append(_clamp(168 + (n - 0.5) * 38))
                rgh.append(_clamp(146 + (1.0 - n) * 52))
    write_triplet("imperial_road", alb, h, rgh, norm_strength=2.9)

    # 6. Fine ground-joint Qing gray brick wall (干摆磨砖灰墙)
    n1 = tileable_fbm(S, 9, 4, 1711)
    rng = random.Random(1711)
    rows, cols = 24, 12
    rh, cw = max(1, S // rows), max(1, S // cols)
    shift_g = {(r, c): rng.randint(-10, 10) for r in range(rows + 2) for c in range(cols + 2)}
    alb, h, rgh = [], [], []
    for y in range(S):
        r = (y // rh) % rows
        ry = y % rh
        off = (cw // 2) if (r % 2) else 0
        for x in range(S):
            i = y * S + x
            xx = (x + off) % S
            c = (xx // cw) % cols
            rx = xx % cw
            j = 1.0 if (ry < 1 or rx < 1) else 0.0
            n = n1[i]
            if j > 0.5:
                alb.append((78, 76, 73))
                h.append(72)
                rgh.append(232)
            else:
                v = 114 + shift_g[(r, c)] + (n - 0.5) * 22
                alb.append((_clamp(v), _clamp(v), _clamp(v + 2)))
                h.append(_clamp(158 + (n - 0.5) * 36))
                rgh.append(_clamp(192 + (1.0 - n) * 38))
    write_triplet("gray_brick_wall", alb, h, rgh, norm_strength=2.8)

    # 7. Taihu karst limestone rockery (太湖石)
    n1 = tileable_fbm(S, 6, 4, 1713)
    n2 = tileable_fbm(S, 16, 4, 1714)
    alb, h, rgh = [], [], []
    for y in range(S):
        for x in range(S):
            i = y * S + x
            v = n1[i] * 0.6 + n2[i] * 0.4
            pit = 1.0 if v < 0.36 else 0.0
            moss = max(0.0, (0.45 - n1[i]) * 2.0) * (0.4 + 0.6 * n2[i])
            r_c = 104 + (v - 0.5) * 58 - pit * 28 - moss * 22
            g_c = 101 + (v - 0.5) * 56 - pit * 24 + moss * 12
            b_c = 95 + (v - 0.5) * 52 - pit * 22 - moss * 28
            alb.append((_clamp(r_c), _clamp(g_c), _clamp(b_c)))
            h.append(_clamp(132 + (v - 0.5) * 145 - pit * 45))
            rgh.append(_clamp(198 + (1.0 - v) * 44))
    write_triplet("rock_taihu", alb, h, rgh, norm_strength=4.2)


def gen_walls_timber_and_tiles():
    # 8. Cinnabar palace wall plaster (宫廷朱红粉墙)
    n1 = tileable_fbm(S, 6, 4, 1721)
    n2 = tileable_fbm(S, 20, 2, 1722)
    alb, h, rgh = [], [], []
    for y in range(S):
        for x in range(S):
            i = y * S + x
            streak = 0.87 + 0.14 * math.sin(x * 2.0 * math.pi / 128.0 + n1[i] * 2.4) * 0.45 + 0.14 * n1[i]
            alb.append((_clamp(128 * streak + (n2[i] - 0.5) * 16), _clamp(34 * streak + (n2[i] - 0.5) * 7), _clamp(26 * streak + (n2[i] - 0.5) * 6)))
            h.append(_clamp(128 + (n1[i] - 0.5) * 48 + (n2[i] - 0.5) * 46))
            rgh.append(_clamp(196 + (1.0 - n1[i]) * 42))
    write_triplet("palace_wall_red", alb, h, rgh, norm_strength=2.2)

    # 9. Warm Jiangnan plaster wall (粉白灰墙)
    n1 = tileable_fbm(S, 6, 4, 1723)
    n2 = tileable_fbm(S, 18, 2, 1724)
    alb, h, rgh = [], [], []
    for y in range(S):
        for x in range(S):
            i = y * S + x
            v = 198 + (n1[i] - 0.5) * 28 + (n2[i] - 0.5) * 14
            alb.append((_clamp(v + 3), _clamp(v - 2), _clamp(v - 14)))
            h.append(_clamp(128 + (n1[i] - 0.5) * 42 + (n2[i] - 0.5) * 40))
            rgh.append(_clamp(202 + (1.0 - n1[i]) * 38))
    write_triplet("wall_plaster_warm", alb, h, rgh, norm_strength=2.0)

    # 10. Crimson lacquered timber (朱红漆柱木构)
    n1 = tileable_fbm(S, 8, 3, 1725)
    alb, h, rgh = [], [], []
    for y in range(S):
        for x in range(S):
            i = y * S + x
            grain = 0.5 + 0.5 * math.sin(x * 0.24 + n1[i] * 5.0 + y * 0.012)
            alb.append((_clamp(120 + 24 * grain - 14 * n1[i]), _clamp(24 + 8 * grain), _clamp(19 + 6 * grain)))
            h.append(_clamp(128 + 36 * grain))
            rgh.append(_clamp(78 + 42 * (1.0 - grain * 0.6)))
    write_triplet("crimson_lacquer", alb, h, rgh, norm_strength=1.5)

    # 11. Dark jujube/mahogany lattice timber (深枣红隔扇木棂)
    n1 = tileable_fbm(S, 9, 3, 1727)
    alb, h, rgh = [], [], []
    for y in range(S):
        for x in range(S):
            i = y * S + x
            grain = 0.5 + 0.5 * math.sin(x * 0.28 + n1[i] * 4.5 + y * 0.015)
            alb.append((_clamp(58 + 20 * grain), _clamp(20 + 9 * grain), _clamp(15 + 6 * grain)))
            h.append(_clamp(128 + 38 * grain))
            rgh.append(_clamp(108 + 46 * (1.0 - grain * 0.5)))
    write_triplet("dark_timber", alb, h, rgh, norm_strength=1.7)

    # 12. Corrugated barrel roof tiles (4 families: gray / imperial yellow / emerald green / peacock blue)
    tile_specs = [
        ("roof_gray_tile", (64, 68, 74), (24, 26, 30), 124, 1731),
        ("glaze_yellow_tile", (196, 140, 28), (112, 72, 10), 62, 1733),
        ("glaze_green_tile", (34, 108, 66), (14, 52, 30), 66, 1735),
        ("glaze_blue_tile", (32, 88, 126), (14, 42, 68), 66, 1737),
    ]
    for prefix, hi, lo, base_rgh, seed in tile_specs:
        n1 = tileable_fbm(S, 8, 3, seed)
        alb, h, rgh = [], [], []
        n_cols = 16
        n_rows = 8
        cw = S / n_cols
        rh = S / n_rows
        for y in range(S):
            ry = (y % rh) / rh
            lap = 1.0 - (0.32 if ry < 0.14 else 0.0)
            row_id = int(y // rh)
            for x in range(S):
                i = y * S + x
                u = (x % cw) / cw
                # Barrel ridge profile
                arc = math.sin(u * math.pi)
                col_id = int(x // cw)
                var = 0.88 + 0.24 * n1[i] + (((row_id * 7 + col_id * 13) % 11) - 5) * 0.015
                t = max(0.0, min(1.0, (arc ** 0.72) * lap))
                r_c = (lo[0] + (hi[0] - lo[0]) * t) * var
                g_c = (lo[1] + (hi[1] - lo[1]) * t) * var
                b_c = (lo[2] + (hi[2] - lo[2]) * t) * var
                alb.append((_clamp(r_c), _clamp(g_c), _clamp(b_c)))
                h.append(_clamp(40 + 195 * t))
                rgh.append(_clamp(base_rgh + (1.0 - t) * 48 + (1.0 - n1[i]) * 22))
        write_triplet(prefix, alb, h, rgh, norm_strength=3.8)

    # 13. Seamless-X Qing blue-green-gold Hexi painted beam band (1024x256)
    W, H = 1024, 256
    im = Image.new("RGB", (W, H), (24, 58, 92))
    dr = ImageDraw.Draw(im)
    c_lapis_dk, c_lapis, c_lapis_lt = (20, 44, 78), (30, 68, 114), (58, 108, 152)
    c_green_dk, c_green, c_green_lt = (22, 76, 56), (34, 112, 78), (72, 148, 108)
    c_gold, c_gold_hi, c_red, c_white = (224, 178, 72), (246, 214, 120), (146, 36, 26), (228, 224, 212)
    for y0, y1, col in [
        (0, 14, c_lapis_dk), (14, 21, c_gold), (21, 29, c_red), (29, 36, c_white),
        (36, 43, c_green_lt), (43, 50, c_green),
        (H - 50, H - 43, c_green), (H - 43, H - 36, c_green_lt), (H - 36, H - 29, c_white),
        (H - 29, H - 21, c_red), (H - 21, H - 14, c_gold), (H - 14, H, c_lapis_dk),
    ]:
        dr.rectangle([0, y0, W, y1], fill=col)
    yt, yb, ym = 50, H - 50, H // 2
    for x0, x1 in [(0, 68), (W - 68, W)]:
        dr.rectangle([x0, yt, x1, yb], fill=c_green_dk)
        dr.rectangle([x0 + 5, yt + 7, x1 - 5, yb - 7], outline=c_gold, width=3)
        dr.rectangle([x0 + 12, yt + 14, x1 - 12, yb - 14], fill=c_lapis_dk, outline=c_gold_hi, width=2)
    for x0, x1 in [(68, 266), (W - 266, W - 68)]:
        dr.rectangle([x0, yt, x1, yb], fill=c_green)
        dr.rectangle([x0 + 4, yt + 6, x1 - 4, yb - 6], outline=c_gold, width=4)
        dr.rectangle([x0 + 10, yt + 12, x1 - 10, yb - 12], fill=c_green_dk, outline=c_green_lt, width=2)
        cx = (x0 + x1) // 2
        for dx, dy, rad in [(-48, -21, 23), (0, 0, 31), (48, 21, 23)]:
            dr.ellipse([cx + dx - rad, ym + dy - int(rad * 0.65), cx + dx + rad, ym + dy + int(rad * 0.65)], outline=c_gold, width=3)
    fx0, fx1, mx = 266, W - 266, W // 2
    dr.rectangle([fx0, yt, fx1, yb], fill=c_lapis)
    dr.rounded_rectangle([fx0 + 6, yt + 7, fx1 - 6, yb - 7], radius=24, outline=c_gold, width=4)
    dr.rounded_rectangle([fx0 + 14, yt + 14, fx1 - 14, yb - 14], radius=19, fill=c_lapis_dk, outline=c_lapis_lt, width=2)
    dr.ellipse([mx - 20, ym - 20, mx + 20, ym + 20], fill=c_red, outline=c_gold_hi, width=3)
    dr.ellipse([mx - 10, ym - 10, mx + 10, ym + 10], fill=c_gold)
    for sgn in (-1, 1):
        spine = [(mx + sgn * int(44 + (k / 16.0) * 170), ym + int(28 * math.sin((k / 16.0) * math.pi * 2.6))) for k in range(17)]
        dr.line(spine, fill=c_gold, width=8)
        dr.line(spine, fill=c_gold_hi, width=3)
    _save_jpg(im, "hexi_beam_band_alb", 84)


def gen_metals_and_nature():
    # 14. Patinated antique bronze (青铜雕塑/器物)
    n1 = tileable_fbm(S, 7, 4, 1741)
    n2 = tileable_fbm(S, 18, 3, 1742)
    alb, h, rgh = [], [], []
    for y in range(S):
        for x in range(S):
            i = y * S + x
            patina = max(0.0, (n1[i] - 0.56) * 2.1)
            v = 0.72 + 0.45 * n2[i]
            r_c = (72 * v) * (1 - patina) + 56 * patina
            g_c = (54 * v) * (1 - patina) + 96 * patina
            b_c = (32 * v) * (1 - patina) + 78 * patina
            alb.append((_clamp(r_c), _clamp(g_c), _clamp(b_c)))
            h.append(_clamp(128 + (n2[i] - 0.5) * 60 + patina * 35))
            rgh.append(_clamp(84 + patina * 96 + (1.0 - n2[i]) * 26))
    write_triplet("bronze_patina", alb, h, rgh, norm_strength=2.4)

    # 15. Early-autumn garden turf (初秋园林草地, natural muted olive-green)
    n1 = tileable_fbm(S, 6, 4, 1743)
    n2 = tileable_fbm(S, 24, 3, 1744)
    alb, h, rgh = [], [], []
    for y in range(S):
        for x in range(S):
            i = y * S + x
            m = n1[i] * 0.65 + n2[i] * 0.35
            warm = max(0.0, (n1[i] - 0.52) * 1.4)
            r_c = 54 + 44 * m + 22 * warm
            g_c = 76 + 48 * m + 6 * warm
            b_c = 34 + 18 * m
            alb.append((_clamp(r_c), _clamp(g_c), _clamp(b_c)))
            h.append(_clamp(100 + (n2[i] - 0.5) * 120))
            rgh.append(_clamp(212 + (1.0 - m) * 34))
    write_triplet("grass_ground", alb, h, rgh, norm_strength=2.6)

    # 16. Deep-fissured ancient tree bark (古松/垂柳老树皮)
    n1 = tileable_fbm(S, 9, 4, 1745)
    alb, h = [], []
    for y in range(S):
        for x in range(S):
            i = y * S + x
            n = n1[i]
            fiss = 0.5 + 0.5 * math.sin(x * 0.16 + n * 7.2 + math.sin(y * 0.045) * 1.6)
            plate = 1.0 if fiss > 0.34 else (fiss / 0.34)
            alb.append((_clamp(48 + 54 * plate * (0.7 + 0.45 * n)), _clamp(35 + 36 * plate * (0.7 + 0.45 * n)), _clamp(25 + 24 * plate)))
            h.append(_clamp(38 + 190 * plate))
    im_k = Image.new("RGB", (S, S))
    im_k.putdata(alb)
    _save_jpg(im_k, "tree_bark_alb", 82)
    im_kh = Image.new("L", (S, S))
    im_kh.putdata(h)
    _save_jpg(height_to_normal(im_kh, 4.0), "tree_bark_nrm", 82)


def gen_pine_bough_rgba():
    """512x512 RGBA radiating oil-pine needle spray (matches ZDGM v0.6 quality)."""
    rgb = Image.new("RGB", (S, S), (30, 52, 26))
    alpha = Image.new("L", (S, S), 0)
    dr_c, dr_a = ImageDraw.Draw(rgb), ImageDraw.Draw(alpha)
    rng = random.Random(1818)
    cx, cy = S // 2, int(S * 0.52)

    tips = [(cx, cy)]
    for b_i in range(9):
        ang = (b_i / 9.0) * math.pi * 2.0 + rng.uniform(-0.22, 0.22)
        ln = rng.uniform(76, 138)
        ex, ey = cx + math.cos(ang) * ln, cy + math.sin(ang) * ln
        dr_c.line([(cx, cy), (ex, ey)], fill=(64, 46, 32), width=6)
        dr_a.line([(cx, cy), (ex, ey)], fill=255, width=7)
        tips.append((ex, ey))
        tips.append((cx + math.cos(ang) * ln * 0.55, cy + math.sin(ang) * ln * 0.55))

    for tx, ty in tips:
        dn = min(1.0, math.hypot(tx - cx, ty - cy) / 145.0)
        for _ in range(rng.randint(52, 76)):
            a = rng.uniform(0.0, math.pi * 2.0)
            ro = rng.uniform(0.0, 26.0)
            sx, sy = tx + math.cos(a) * ro, ty + math.sin(a) * ro
            nl = rng.uniform(44.0, 92.0)
            ex = max(14, min(S - 15, sx + math.cos(a) * nl))
            ey = max(14, min(S - 15, sy + math.sin(a) * nl))
            dist = math.hypot(ex - cx, ey - cy)
            if dist > S * 0.465:
                sc = (S * 0.465) / max(1e-4, dist)
                ex, ey = cx + (ex - cx) * sc, cy + (ey - cy) * sc
            sun = min(1.0, max(0.0, dn * 0.65 + rng.uniform(-0.18, 0.48)))
            col = (_clamp(22 + 44 * sun), _clamp(46 + 62 * sun), _clamp(20 + 22 * sun))
            w = rng.choice([2, 3, 3, 4])
            dr_c.line([(sx, sy), (ex, ey)], fill=col, width=w)
            dr_a.line([(sx, sy), (ex, ey)], fill=255, width=w)
            if sun > 0.55:
                mx2, my2 = sx + (ex - sx) * 0.62, sy + (ey - sy) * 0.62
                dr_c.line([(mx2, my2), (ex, ey)], fill=(_clamp(col[0] + 20), _clamp(col[1] + 24), _clamp(col[2] + 8)), width=2)

    r_ch, g_ch, b_ch = rgb.split()
    _save_png(Image.merge("RGBA", (r_ch, g_ch, b_ch, alpha)), "pine_bough_rgba")
    _save_jpg(height_to_normal(rgb.convert("L"), 3.2), "pine_bough_nrm", 82)


def gen_willow_bough_rgba():
    """512x512 RGBA graceful drooping weeping-willow leafy fronds (hangs downward in UV)."""
    rgb = Image.new("RGB", (S, S), (72, 98, 42))
    alpha = Image.new("L", (S, S), 0)
    dr_c, dr_a = ImageDraw.Draw(rgb), ImageDraw.Draw(alpha)
    rng = random.Random(1824)

    # 15 slender arching-downward willow whips starting near top center
    for i in range(17):
        t = i / 16.0 - 0.5
        sx = S * 0.5 + t * 230 + rng.uniform(-14, 14)
        sy = 26 + abs(t) * 62 + rng.uniform(0, 26)
        length = rng.uniform(260, 445) * (1.0 - 0.35 * abs(t))
        sway = t * rng.uniform(28, 86) + rng.uniform(-24, 24)
        prev = (sx, sy)
        steps = 22
        for k in range(1, steps + 1):
            u = k / steps
            px = sx + sway * (u ** 0.72) + math.sin(u * 4.5 + i) * 7.0
            py = min(S - 14, sy + length * u)
            dr_c.line([prev, (px, py)], fill=(96, 86, 44), width=3)
            dr_a.line([prev, (px, py)], fill=255, width=3)
            # Paired narrow lance-shaped willow leaves along whip
            for side in (-1, 1):
                if rng.random() < 0.88:
                    ang = math.pi * 0.5 + side * rng.uniform(0.32, 0.78)
                    ll = rng.uniform(22, 42) * (1.05 - 0.35 * u)
                    lw = rng.uniform(4.5, 7.5)
                    ex, ey = px + math.cos(ang) * ll, py + math.sin(ang) * ll
                    mx, my = (px + ex) * 0.5, (py + ey) * 0.5
                    nx, ny = -math.sin(ang) * lw, math.cos(ang) * lw
                    poly = [(px, py), (mx + nx, my + ny), (ex, ey), (mx - nx, my - ny)]
                    sun = min(1.0, max(0.0, (1.0 - u) * 0.55 + rng.uniform(-0.15, 0.45)))
                    col = (_clamp(58 + 56 * sun), _clamp(88 + 64 * sun), _clamp(28 + 26 * sun))
                    dr_c.polygon(poly, fill=col)
                    dr_a.polygon(poly, fill=255)
            prev = (px, py)

    # Extra lush crown leaves anchored smoothly onto the upper whip arches
    for _ in range(95):
        px = S * 0.5 + rng.uniform(-122, 122)
        py = rng.uniform(54, 178)
        ang = rng.uniform(0.25, math.pi - 0.25)
        ll = rng.uniform(18, 34)
        ex, ey = px + math.cos(ang) * ll, py + math.sin(ang) * ll
        sun = rng.uniform(0.2, 0.95)
        col = (_clamp(54 + 54 * sun), _clamp(86 + 60 * sun), _clamp(28 + 24 * sun))
        dr_c.line([(px, py), (ex, ey)], fill=col, width=7)
        dr_a.line([(px, py), (ex, ey)], fill=255, width=7)

    r_ch, g_ch, b_ch = rgb.split()
    _save_png(Image.merge("RGBA", (r_ch, g_ch, b_ch, alpha)), "willow_bough_rgba")
    _save_jpg(height_to_normal(rgb.convert("L"), 2.8), "willow_bough_nrm", 82)


def gen_ginkgo_bough_rgba():
    """512x512 RGBA sunlit golden-amber autumn ginkgo fan-leaf cluster."""
    rgb = Image.new("RGB", (S, S), (186, 134, 30))
    alpha = Image.new("L", (S, S), 0)
    dr_c, dr_a = ImageDraw.Draw(rgb), ImageDraw.Draw(alpha)
    rng = random.Random(1830)
    cx, cy = S // 2, S // 2

    # Subtle woody branchlets
    centers = [(cx, cy)]
    for b_i in range(7):
        ang = (b_i / 7.0) * math.pi * 2.0 + rng.uniform(-0.25, 0.25)
        ln = rng.uniform(65, 128)
        ex, ey = cx + math.cos(ang) * ln, cy + math.sin(ang) * ln
        dr_c.line([(cx, cy), (ex, ey)], fill=(78, 56, 36), width=5)
        dr_a.line([(cx, cy), (ex, ey)], fill=255, width=6)
        centers.append((ex, ey))

    # Draw radiating fan-shaped golden ginkgo leaves
    for tx, ty in centers:
        for _ in range(rng.randint(28, 38)):
            a = rng.uniform(0.0, math.pi * 2.0)
            ro = rng.uniform(4.0, 58.0)
            bx, by = tx + math.cos(a) * ro, ty + math.sin(a) * ro
            if math.hypot(bx - cx, by - cy) > S * 0.41:
                continue
            rad = rng.uniform(22, 38)
            fa = a + rng.uniform(-0.6, 0.6)
            pts = [(bx, by)]
            for k in range(7):
                u = (k / 6.0 - 0.5) * 1.35
                # Slight notch at center of ginkgo fan
                notch = 0.84 if k == 3 else 1.0
                pts.append((bx + math.cos(fa + u) * rad * notch, by + math.sin(fa + u) * rad * notch))
            sun = rng.uniform(0.0, 1.0)
            col = (_clamp(164 + 78 * sun), _clamp(112 + 78 * sun), _clamp(16 + 34 * sun))
            dr_c.polygon(pts, fill=col)
            dr_a.polygon(pts, fill=255)
            dr_c.line([(bx, by), (bx + math.cos(fa) * rad * 0.72, by + math.sin(fa) * rad * 0.72)], fill=(_clamp(col[0] - 28), _clamp(col[1] - 24), _clamp(col[2] - 8)), width=2)

    r_ch, g_ch, b_ch = rgb.split()
    _save_png(Image.merge("RGBA", (r_ch, g_ch, b_ch, alpha)), "ginkgo_bough_rgba")
    _save_jpg(height_to_normal(rgb.convert("L"), 2.6), "ginkgo_bough_nrm", 82)


def main():
    gen_stone_and_masonry()
    gen_walls_timber_and_tiles()
    gen_metals_and_nature()
    gen_pine_bough_rgba()
    gen_willow_bough_rgba()
    gen_ginkgo_bough_rgba()
    files = sorted(OUT_DIR.iterdir())
    total_kb = sum(f.stat().st_size for f in files) / 1024
    print(f"[ymy_kit] Generated {len(files)} PBR texture files ({total_kb:.0f} KB total) in {OUT_DIR}")


if __name__ == "__main__":
    main()
