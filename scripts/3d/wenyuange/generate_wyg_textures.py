"""
圆明园「文源阁」v0.3 自绘程序化贴图生成器（纯 Python + Pillow，零第三方素材）
Generates 6 bespoke textures under wenyuange/detail-v03/textures/:
1. plaque_wyg.png        (1500x680)  乾隆御书「文源阁」石青地鎏金匾额（传统右起：閣源文）
2. wyg_beam_sushi.png    (2048x512)  清代皇家藏书楼冷色青绿苏式彩画额枋（水平无缝）
3. black_glaze_tile.png  (1024x1024) 官式黑琉璃筒瓦釉面肌理（无缝）
4. green_glaze_tile.png  (1024x1024) 官式绿琉璃剪边瓦釉面肌理（无缝）
5. wyg_brick_wall.png    (1024x1024) 水磨丝缝防火青砖墙（无缝）
6. wyg_marble.png        (1024x1024) 房山汉白玉/青白石台基石纹（无缝）
Plus `texture_preview_sheet.png` for visual QA.

License: MIT (script) / CC BY-SA 4.0 (generated textures).
"""

import os
import math
import random
from PIL import Image, ImageDraw, ImageFont, ImageChops

OUT_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "textures")
os.makedirs(OUT_DIR, exist_ok=True)

FONT_SERIF_BOLD = "/usr/share/fonts/opentype/noto/NotoSerifCJK-Bold.ttc"
FONT_SANS_BOLD  = "/usr/share/fonts/opentype/noto/NotoSansCJK-Bold.ttc"
FONT_SANS_REG   = "/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc"


def add_fine_grain(img, amplitude=7, seed=1775):
    rng = random.Random(seed)
    w, h = img.size
    nw, nh = min(w, 256), min(h, 256)
    noise = Image.new("L", (nw, nh))
    noise.putdata([128 + rng.randint(-amplitude, amplitude) for _ in range(nw * nh)])
    noise = noise.resize((w, h), Image.Resampling.BILINEAR)
    n_rgb = Image.merge("RGB", (noise, noise, noise))
    return Image.blend(img, ImageChops.hard_light(img, n_rgb), 0.35)


# 1. IMPERIAL PLAQUE: 乾隆御书「文源阁」 (right-to-left: 閣 源 文)
def gen_plaque():
    W, H = 1500, 680
    img = Image.new("RGB", (W, H), (20, 34, 62))
    dr = ImageDraw.Draw(img)
    for y in range(H):
        t = abs(y - H * 0.48) / (H * 0.52)
        dr.line([(0, y), (W, y)], fill=(int(18 + 8*(1-t)), int(32 + 12*(1-t)), int(58 + 16*(1-t))))

    g_hi, g_mid, g_dk, g_in = (224, 186, 98), (188, 148, 66), (118, 88, 34), (244, 214, 134)
    dr.rectangle([0, 0, W-1, H-1], outline=g_mid, width=26)
    dr.rectangle([26, 26, W-27, H-27], outline=g_dk, width=8)
    dr.rectangle([40, 40, W-41, H-41], outline=g_hi, width=8)
    dr.rectangle([58, 58, W-59, H-59], outline=g_hi, width=4)
    for cx, cy in [(94, 94), (W-94, 94), (94, H-94), (W-94, H-94)]:
        dr.ellipse([cx-20, cy-20, cx+20, cy+20], outline=g_hi, width=4)
        dr.ellipse([cx-10, cy-10, cx+10, cy+10], outline=g_in, width=2)

    font_ch = ImageFont.truetype(FONT_SERIF_BOLD, 280, index=3)
    chars = ["閣", "源", "文"]
    xs = [330, 750, 1170]
    cy = H // 2 + 16
    for ch, cx in zip(chars, xs):
        bb = dr.textbbox((0, 0), ch, font=font_ch)
        tw, th = bb[2] - bb[0], bb[3] - bb[1]
        tx, ty = cx - tw // 2 - bb[0], cy - th // 2 - bb[1]
        dr.text((tx + 8, ty + 10), ch, font=font_ch, fill=(10, 16, 30))
        dr.text((tx + 3, ty + 4), ch, font=font_ch, fill=g_dk)
        dr.text((tx - 2, ty - 2), ch, font=font_ch, fill=g_in)
        dr.text((tx, ty), ch, font=font_ch, fill=g_hi)

    # Top-center Qianlong imperial vermilion seal (乾隆御笔之宝)
    sx, sy = W // 2, 122
    dr.rectangle([sx-28, sy-34, sx+28, sy+34], fill=(166, 34, 24), outline=(218, 78, 56), width=3)
    dr.rectangle([sx-22, sy-28, sx+22, sy+28], outline=(242, 200, 166), width=2)
    f_seal = ImageFont.truetype(FONT_SERIF_BOLD, 16, index=3)
    for idx, pair in enumerate(["御乾", "笔隆", "宝之"]):
        dr.text((sx - 17, sy - 25 + idx * 17), pair, font=f_seal, fill=(246, 224, 198))

    img = add_fine_grain(img, 6, 1775)
    p = os.path.join(OUT_DIR, "plaque_wyg.png")
    img.save(p, "PNG", optimize=True)
    return p


# 2. COOL BLUE-GREEN SU-STYLE LIBRARY BEAM PAINTING (苏式青绿素雅冷色调彩画, seamless X)
def gen_sushi_beam():
    W, H = 2048, 512
    img = Image.new("RGB", (W, H), (26, 78, 66))
    dr = ImageDraw.Draw(img)

    c_jade_dk  = (18, 60, 50)
    c_jade     = (30, 96, 76)
    c_jade_lt  = (68, 138, 114)
    c_lapis_dk = (20, 44, 74)
    c_lapis    = (34, 72, 112)
    c_lapis_lt = (78, 122, 158)
    c_cream    = (224, 222, 210)
    c_gold_sub = (196, 170, 96)  # Restrained pale antique gold (典雅不艳)

    # Top & bottom cool water-palette border bands (退晕青绿楞线)
    for y0, y1, col in [
        (0, 28, c_lapis_dk), (28, 42, c_gold_sub), (42, 58, c_lapis_lt), (58, 72, c_cream), (72, 92, c_jade),
        (H-92, H-72, c_jade), (H-72, H-58, c_cream), (H-58, H-42, c_lapis_lt), (H-42, H-28, c_gold_sub), (H-28, H, c_lapis_dk),
    ]:
        dr.rectangle([0, y0, W, y1], fill=col)

    yt, yb = 92, H - 92
    ym = H // 2
    # End 箍头 blocks
    for x0, x1 in [(0, 128), (W-128, W)]:
        dr.rectangle([x0, yt, x1, yb], fill=c_lapis_dk)
        dr.rectangle([x0+10, yt+12, x1-10, yb-12], outline=c_jade_lt, width=5)
        dr.rectangle([x0+24, yt+26, x1-24, yb-26], fill=c_jade_dk, outline=c_cream, width=3)

    # Flanking 找头 panels (malachite green with graceful pale-blue water-wave & cloud scrolls — 以水克火!)
    for x0, x1 in [(128, 560), (W-560, W-128)]:
        dr.rectangle([x0, yt, x1, yb], fill=c_jade)
        dr.rectangle([x0+8, yt+10, x1-8, yb-10], outline=c_cream, width=5)
        dr.rectangle([x0+18, yt+20, x1-18, yb-20], fill=c_jade_dk, outline=c_jade_lt, width=4)
        # Water-wave / cloud lotus scrolls
        pts = [(x0 + 34 + k * 30, ym + int(48 * math.sin(k * 0.72))) for k in range(13)]
        dr.line(pts, fill=c_jade_lt, width=10)
        dr.line(pts, fill=c_cream, width=3)
        for k in (2, 6, 10):
            px, py = pts[k]
            dr.ellipse([px-26, py-22, px+26, py+22], outline=c_gold_sub, width=4)

    # Central 苏式包袱画心 (Arched scholarly landscape / water-cloud medallion on pale celadon-cream ground!)
    fx0, fx1 = 560, W - 560
    dr.rectangle([fx0, yt, fx1, yb], fill=c_lapis)
    dr.rounded_rectangle([fx0+14, yt+14, fx1-14, yb-14], radius=56, outline=c_gold_sub, width=7)
    dr.rounded_rectangle([fx0+30, yt+28, fx1-30, yb-28], radius=46, fill=(210, 218, 214), outline=c_lapis_lt, width=5)
    # Ink-wash Jiangnan water & mountain motif inside 包袱心 (呼应文源阁藏书楼书卷雅气!)
    mx = W // 2
    # Distant ink hills
    hill_pts = [(fx0+44, yb-34)]
    for k in range(24):
        t = k / 23.0
        hx = fx0 + 44 + t * (fx1 - fx0 - 88)
        hz = ym + 18 - int(66 * math.sin(t * math.pi) * (0.65 + 0.35 * math.sin(t * math.pi * 3.0)))
        hill_pts.append((hx, hz))
    hill_pts.append((fx1-44, yb-34))
    dr.polygon(hill_pts, fill=(104, 134, 132), outline=(66, 98, 98))
    # Gentle water ripples across bottom of medallion
    for wy in (yb - 74, yb - 54):
        wpts = [(fx0 + 56 + k * 24, wy + int(6 * math.sin(k * 0.9))) for k in range(34)]
        dr.line(wpts, fill=(72, 108, 126), width=3)

    img = add_fine_grain(img, 7, 1776)
    p = os.path.join(OUT_DIR, "wyg_beam_sushi.png")
    img.save(p, "PNG", optimize=True)
    return p


# 3. OBSIDIAN BLACK GLAZED CYLINDRICAL TILE (黑琉璃筒瓦釉面, seamless)
def gen_glazed_tile(fname, base_rgb, hi_rgb, seed):
    W, H = 1024, 1024
    img = Image.new("RGB", (W, H), base_rgb)
    dr = ImageDraw.Draw(img)
    rng = random.Random(seed)
    n_ribs = 16
    rw = W // n_ribs
    for i in range(n_ribs):
        x0 = i * rw
        d_tone = rng.randint(-4, 5)
        for dx in range(rw):
            u = dx / rw
            s = math.sin(u * math.pi) ** 1.4
            r = int(max(8, min(240, base_rgb[0] + (hi_rgb[0] - base_rgb[0]) * s + d_tone)))
            g = int(max(8, min(240, base_rgb[1] + (hi_rgb[1] - base_rgb[1]) * s + d_tone)))
            b = int(max(8, min(240, base_rgb[2] + (hi_rgb[2] - base_rgb[2]) * s + d_tone)))
            dr.line([(x0 + dx, 0), (x0 + dx, H)], fill=(r, g, b))
    for y in range(0, H, 64):
        dr.line([(0, y), (W, y)], fill=(max(4, base_rgb[0]-12), max(4, base_rgb[1]-12), max(4, base_rgb[2]-12)), width=3)
        dr.line([(0, y+3), (W, y+3)], fill=hi_rgb, width=1)
    img = add_fine_grain(img, 6, seed)
    p = os.path.join(OUT_DIR, fname)
    img.save(p, "PNG", optimize=True)
    return p


# 4. FINE WATER-POLISHED GRAY BRICK WALL (水磨丝缝防火青砖墙, seamless)
def gen_brick():
    W, H = 1024, 1024
    img = Image.new("RGB", (W, H), (154, 154, 150))
    dr = ImageDraw.Draw(img)
    rng = random.Random(1779)
    rows, cols = 16, 4
    rh, cw = H // rows, W // cols
    for r in range(rows):
        y0 = r * rh
        off = (cw // 2) if (r % 2) else 0
        for c in range(-1, cols + 1):
            x0 = c * cw + off
            v = rng.randint(114, 134)
            dr.rectangle([x0+2, y0+2, x0+cw-2, y0+rh-2], fill=(v, v+2, v+5))
    img = add_fine_grain(img, 6, 1780)
    p = os.path.join(OUT_DIR, "wyg_brick_wall.png")
    img.save(p, "PNG", optimize=True)
    return p


# 5. FANGSHAN WHITE MARBLE / BLUE-WHITE STONE (无缝)
def gen_marble():
    S = 512
    img = Image.new("RGB", (S, S))
    data = []
    tp = 2.0 * math.pi
    for y in range(S):
        ty = y / S
        for x in range(S):
            tx = x / S
            v1 = math.sin(tp*(tx*2 + ty) + 1.5*math.sin(tp*(tx*3 - ty*2)))
            vein = max(0.0, v1) ** 3 * 0.085
            data.append((int(218*(1-vein)), int(216*(1-vein*0.95)), int(210*(1-vein*0.82))))
    img.putdata(data)
    img = img.resize((1024, 1024), Image.Resampling.BICUBIC)
    img = add_fine_grain(img, 6, 1781)
    p = os.path.join(OUT_DIR, "wyg_marble.png")
    img.save(p, "PNG", optimize=True)
    return p


def build_sheet(paths):
    W, H = 1920, 1120
    cv = Image.new("RGB", (W, H), (244, 242, 236))
    dr = ImageDraw.Draw(cv)
    ft = ImageFont.truetype(FONT_SANS_BOLD, 32, index=2)
    fl = ImageFont.truetype(FONT_SANS_BOLD, 19, index=2)
    fs = ImageFont.truetype(FONT_SANS_REG, 16, index=2)
    dr.text((52, 32), "文源阁 v0.3 藏书楼专属自绘贴图包（黑琉璃瓦绿剪边 · 冷色苏式彩画）", font=ft, fill=(32, 30, 28))
    dr.text((52, 76), "纯 Python + Pillow 程序化绘制 · 零第三方素材 · 贴图按 CC BY-SA 4.0 / 脚本按 MIT 共享", font=fs, fill=(104, 100, 92))
    dr.line([(52, 108), (W-52, 108)], fill=(204, 198, 188), width=2)

    slots = [
        ("01 乾隆御书「文源阁」匾额（右起：閣源文）", paths["plaque"], (52, 128, 920, 480)),
        ("02 皇家藏书楼冷色青绿苏式包袱彩画额枋（无缝）", paths["beam"], (956, 128, 1868, 480)),
        ("03 官式黑琉璃筒瓦釉面（以水克火）", paths["black_tile"], (52, 512, 486, 1068)),
        ("04 翡翠绿琉璃剪边瓦釉面", paths["green_tile"], (512, 512, 946, 1068)),
        ("05 水磨丝缝防火青砖墙", paths["brick"], (972, 512, 1406, 1068)),
        ("06 房山青白石/汉白玉台基石纹", paths["marble"], (1432, 512, 1868, 1068)),
    ]
    for title, p, (x0, y0, x1, y1) in slots:
        dr.rounded_rectangle([x0, y0, x1, y1], radius=8, fill=(252, 251, 248), outline=(204, 198, 188), width=2)
        dr.text((x0+14, y0+12), title, font=fl, fill=(32, 30, 28))
        im = Image.open(p).convert("RGB")
        bw, bh = (x1-x0)-28, (y1-y0)-52
        sc = min(bw/im.width, bh/im.height)
        im = im.resize((max(1, int(im.width*sc)), max(1, int(im.height*sc))), Image.Resampling.LANCZOS)
        cv.paste(im, (x0+14+(bw-im.width)//2, y0+42+(bh-im.height)//2))
    out = os.path.join(OUT_DIR, "texture_preview_sheet.png")
    cv.save(out, "PNG", optimize=True)
    return out


if __name__ == "__main__":
    p1 = gen_plaque()
    p2 = gen_sushi_beam()
    p3 = gen_glazed_tile("black_glaze_tile.png", (18, 22, 28), (54, 62, 74), 1777)
    p4 = gen_glazed_tile("green_glaze_tile.png", (16, 72, 44), (48, 146, 86), 1778)
    p5 = gen_brick()
    p6 = gen_marble()
    sheet = build_sheet({
        "plaque": p1, "beam": p2, "black_tile": p3,
        "green_tile": p4, "brick": p5, "marble": p6,
    })
    print("Generated all 6 Wenyuange textures + sheet:", sheet)
