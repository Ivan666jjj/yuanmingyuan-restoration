"""
圆明园「正大光明 · 主殿」v0.3 自绘程序化贴图生成器（纯 Python + Pillow，零第三方素材）
Generates 7 original textures under zhengdaguangming/detail-v03/textures/:
1. plaque_zdgm.png       (1600x720)  雍正御书「正大光明」石青地鎏金匾额（传统右起：明光大正）
2. hexi_beam_band.png    (2048x512)  清代前朝正殿青绿金线和玺彩画额枋（水平无缝）
3. danbi_yulu.png        (1024x1536) 汉白玉丹陛御路云龙海水江崖浮雕反照率图
4. danbi_yulu_bump.png   (1024x1536) 汉白玉丹陛御路高精度凹凸高度图
5. xumizuo_marble.png    (1024x1024) 房山汉白玉石纹（台基须弥座、月台、栏板用，无缝）
6. gray_brick_wall.png   (1024x1024) 清式干摆磨砖对缝灰墙（山墙、槛墙用，无缝）
7. qing_tile_glaze.png   (1024x1024) 清代官式青灰筒瓦窑变肌理（屋面用，无缝）
Plus a labeled contact sheet `texture_preview_sheet.png` for visual inspection.

License: MIT (script) / CC BY-SA 4.0 (generated textures).
"""

import os
import math
import random
from PIL import Image, ImageDraw, ImageFont, ImageFilter, ImageChops

OUT_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "textures")
os.makedirs(OUT_DIR, exist_ok=True)

FONT_SERIF_BOLD = "/usr/share/fonts/opentype/noto/NotoSerifCJK-Bold.ttc"
FONT_SANS_BOLD  = "/usr/share/fonts/opentype/noto/NotoSansCJK-Bold.ttc"
FONT_SANS_REG   = "/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc"


def add_fine_grain(img, amplitude=8, seed=1725):
    """Add subtle organic mineral/paint grain using a fast noise overlay."""
    rng = random.Random(seed)
    w, h = img.size
    # Build low-res tileable noise and blend smoothly for crisp stone/lacquer feel
    nw, nh = min(w, 256), min(h, 256)
    noise = Image.new("L", (nw, nh))
    pix = [128 + rng.randint(-amplitude, amplitude) for _ in range(nw * nh)]
    noise.putdata(pix)
    noise = noise.resize((w, h), Image.Resampling.BILINEAR)
    n_rgb = Image.merge("RGB", (noise, noise, noise))
    return ImageChops.overlay(img, n_rgb) if amplitude > 12 else Image.blend(img, ImageChops.hard_light(img, n_rgb), 0.35)


# ==============================================================================
# 1. IMPERIAL PLAQUE: 雍正御书「正大光明」 (1600x720, right-to-left: 明 光 大 正)
# ==============================================================================
def gen_plaque():
    W, H = 1600, 720
    # Deep Qing imperial lapis-indigo ground (石青漆地)
    img = Image.new("RGB", (W, H), (22, 36, 66))
    dr = ImageDraw.Draw(img)

    # Subtle vertical lacquer sheen gradient
    for y in range(H):
        t = abs(y - H * 0.45) / (H * 0.55)
        r = int(20 + 8 * (1 - t))
        g = int(33 + 12 * (1 - t))
        b = int(62 + 18 * (1 - t))
        dr.line([(0, y), (W, y)], fill=(r, g, b))

    gold_hi  = (226, 186, 94)
    gold_mid = (194, 150, 62)
    gold_dk  = (124, 92, 34)
    gold_in  = (244, 212, 128)

    # Outer carved gilded dragon-frame border
    dr.rectangle([0, 0, W - 1, H - 1], outline=gold_mid, width=28)
    dr.rectangle([28, 28, W - 29, H - 29], outline=gold_dk, width=8)
    dr.rectangle([42, 42, W - 43, H - 43], outline=gold_hi, width=10)
    dr.rectangle([58, 58, W - 59, H - 59], outline=gold_dk, width=4)
    dr.rectangle([72, 72, W - 73, H - 73], outline=gold_hi, width=5)

    # Classical Qing fretwork key-pattern (回纹) along outer frame band
    step = 44
    for x in range(44, W - 88, step):
        for y in (10, H - 22):
            dr.rectangle([x, y, x + 32, y + 12], outline=gold_in, width=2)
            dr.rectangle([x + 6, y + 4, x + 26, y + 8], outline=gold_dk, width=2)
    for y in range(44, H - 88, step):
        for x in (10, W - 22):
            dr.rectangle([x, y, x + 12, y + 32], outline=gold_in, width=2)
            dr.rectangle([x + 4, y + 6, x + 8, y + 26], outline=gold_dk, width=2)

    # Four carved corner cloud-scroll ornaments (如意云角)
    for cx, cy in [(104, 104), (W - 104, 104), (104, H - 104), (W - 104, H - 104)]:
        dr.ellipse([cx - 24, cy - 24, cx + 24, cy + 24], outline=gold_hi, width=4)
        dr.ellipse([cx - 12, cy - 12, cx + 12, cy + 12], outline=gold_in, width=3)

    # Traditional right-to-left imperial calligraphy: 「明 光 大 正」
    font_ch = ImageFont.truetype(FONT_SERIF_BOLD, 275, index=3)
    chars = ["明", "光", "大", "正"]
    xs = [255, 618, 982, 1345]
    cy = H // 2 + 12
    for ch, cx in zip(chars, xs):
        bb = dr.textbbox((0, 0), ch, font=font_ch)
        tw, th = bb[2] - bb[0], bb[3] - bb[1]
        tx = cx - tw // 2 - bb[0]
        ty = cy - th // 2 - bb[1]
        # Deep embossed drop shadow + bevel highlight + rich brushed gold-leaf body
        dr.text((tx + 8, ty + 10), ch, font=font_ch, fill=(10, 16, 30))
        dr.text((tx + 3, ty + 4), ch, font=font_ch, fill=gold_dk)
        dr.text((tx - 2, ty - 2), ch, font=font_ch, fill=gold_in)
        dr.text((tx, ty), ch, font=font_ch, fill=gold_hi)

    # Top-center imperial vermilion seal stamp (「雍正御笔之宝」篆印意象)
    sx, sy = W // 2, 138
    sw, sh = 58, 70
    dr.rectangle([sx - sw // 2, sy - sh // 2, sx + sw // 2, sy + sh // 2], fill=(168, 34, 24), outline=(218, 78, 56), width=3)
    dr.rectangle([sx - sw // 2 + 6, sy - sh // 2 + 6, sx + sw // 2 - 6, sy + sh // 2 - 6], outline=(242, 198, 162), width=2)
    f_seal = ImageFont.truetype(FONT_SERIF_BOLD, 17, index=3)
    for row_i, pair in enumerate(["御雍", "笔正", "宝之"]):
        dr.text((sx - 18, sy - 27 + row_i * 18), pair, font=f_seal, fill=(246, 224, 196))

    img = add_fine_grain(img, amplitude=6, seed=1723)
    path = os.path.join(OUT_DIR, "plaque_zdgm.png")
    img.save(path, "PNG", optimize=True)
    return path


# ==============================================================================
# 2. IMPERIAL HEXI PAINTED BEAM BAND: 青绿金线和玺彩画额枋 (2048x512, seamless X)
# ==============================================================================
def gen_hexi_beam():
    W, H = 2048, 512
    img = Image.new("RGB", (W, H), (24, 58, 92))
    dr = ImageDraw.Draw(img)

    c_lapis_dk = (20, 44, 78)     # 石青深
    c_lapis    = (30, 68, 114)    # 石青主色
    c_lapis_lt = (58, 108, 152)   # 石青浅退晕
    c_green_dk = (22, 76, 56)     # 石绿深
    c_green    = (34, 112, 78)    # 石绿主色
    c_green_lt = (72, 148, 108)   # 石绿浅退晕
    c_gold     = (224, 178, 72)   # 贴金沥粉
    c_gold_hi  = (246, 214, 120)  # 高光金
    c_red      = (146, 36, 26)    # 朱红底衬
    c_white    = (228, 224, 212)  # 粉白退晕线

    # Top & bottom classical Qing architrave border stripes (皮条线 / 楞线退晕)
    bands = [
        (0, 26, c_lapis_dk), (26, 40, c_gold), (40, 56, c_red),
        (56, 70, c_white), (70, 84, c_green_lt), (84, 98, c_green),
        (H - 98, H - 84, c_green), (H - 84, H - 70, c_green_lt), (H - 70, H - 56, c_white),
        (H - 56, H - 40, c_red), (H - 40, H - 26, c_gold), (H - 26, H, c_lapis_dk),
    ]
    for y0, y1, col in bands:
        dr.rectangle([0, y0, W, y1], fill=col)

    # Main central panel split into classical Hexi rhythm (1 full bay repeat across 2048px):
    # [箍头 0..140] [石绿藻头 140..540] [石青枋心 540..1508] [石绿藻头 1508..1908] [箍头 1908..2048]
    y_top, y_bot = 98, H - 98
    ym = H // 2

    # 1) 箍头 (End collar blocks)
    for x0, x1 in [(0, 136), (W - 136, W)]:
        dr.rectangle([x0, y_top, x1, y_bot], fill=c_green_dk)
        dr.rectangle([x0 + 10, y_top + 14, x1 - 10, y_bot - 14], outline=c_gold, width=6)
        dr.rectangle([x0 + 24, y_top + 28, x1 - 24, y_bot - 28], fill=c_lapis_dk, outline=c_gold_hi, width=3)
        # Vertical gilded bead stripes
        for vx in range(x0 + 38, x1 - 30, 18):
            dr.line([(vx, y_top + 32), (vx, y_bot - 32)], fill=c_gold, width=3)

    # 2) 石绿藻头 (Flanking malachite panels with gilded swirling ruyi-cloud scrolls)
    for x0, x1 in [(136, 532), (W - 532, W - 136)]:
        dr.rectangle([x0, y_top, x1, y_bot], fill=c_green)
        dr.rectangle([x0 + 8, y_top + 12, x1 - 8, y_bot - 12], outline=c_gold, width=7)
        dr.rectangle([x0 + 20, y_top + 24, x1 - 20, y_bot - 24], fill=c_green_dk, outline=c_green_lt, width=4)
        # Stylized gilded ascending dragon/cloud scrolls (和玺找头金纹)
        cx = (x0 + x1) // 2
        for dx, dy, rad in [(-96, -42, 46), (0, 0, 62), (96, 42, 46), (-88, 52, 34), (88, -52, 34)]:
            dr.ellipse([cx + dx - rad, ym + dy - rad * 0.65, cx + dx + rad, ym + dy + rad * 0.65], outline=c_gold, width=6)
            dr.ellipse([cx + dx - rad * 0.55, ym + dy - rad * 0.35, cx + dx + rad * 0.55, ym + dy + rad * 0.35], outline=c_gold_hi, width=3)
        # Central golden undulating wave spine
        pts = [(x0 + 34 + k * 28, ym + int(42 * math.sin(k * 0.72))) for k in range(13)]
        dr.line(pts, fill=c_gold_hi, width=7)

    # 3) 石青枋心 (Grand central lapis panel with gilded twin-dragon & flame-pearl motif — 金龙和玺)
    fx0, fx1 = 532, W - 532
    dr.rectangle([fx0, y_top, fx1, y_bot], fill=c_lapis)
    # Double gilded arched bracket frame (括弧形枋心线)
    dr.rounded_rectangle([fx0 + 12, y_top + 14, fx1 - 12, y_bot - 14], radius=48, outline=c_gold, width=8)
    dr.rounded_rectangle([fx0 + 28, y_top + 28, fx1 - 28, y_bot - 28], radius=38, fill=c_lapis_dk, outline=c_lapis_lt, width=4)
    dr.rounded_rectangle([fx0 + 38, y_top + 38, fx1 - 38, y_bot - 38], radius=32, outline=c_gold_hi, width=3)

    # Center flaming imperial pearl (火焰宝珠)
    mx = W // 2
    dr.ellipse([mx - 42, ym - 42, mx + 42, ym + 42], fill=c_red, outline=c_gold_hi, width=6)
    dr.ellipse([mx - 22, ym - 22, mx + 22, ym + 22], fill=c_gold, outline=c_gold_hi, width=3)
    for ang_deg in range(0, 360, 30):
        a = math.radians(ang_deg)
        dr.line([(mx + int(42 * math.cos(a)), ym + int(42 * math.sin(a))),
                 (mx + int(68 * math.cos(a)), ym + int(68 * math.sin(a)))], fill=c_gold, width=4)

    # Symmetric gilded stylized dragons (双龙戏珠金线沥粉) left & right of pearl
    for sgn in (-1, 1):
        spine = []
        for k in range(18):
            t = k / 17.0
            px = mx + sgn * int(88 + t * 340)
            py = ym + int(56 * math.sin(t * math.pi * 2.6))
            spine.append((px, py))
        dr.line(spine, fill=c_gold, width=15)
        dr.line(spine, fill=c_gold_hi, width=5)
        # Cloud-scroll flourishes & dragon crests along spine
        for k in (2, 6, 10, 14):
            px, py = spine[k]
            dr.ellipse([px - 26, py - 20, px + 26, py + 20], outline=c_gold, width=4)
            dr.ellipse([px - 14, py - 10, px + 14, py + 10], outline=c_gold_hi, width=2)
        # Dragon head accent facing pearl
        hx, hy = spine[0]
        dr.ellipse([hx - 24, hy - 22, hx + 24, hy + 22], fill=c_gold, outline=c_gold_hi, width=4)
        dr.ellipse([hx - 8, hy - 8, hx + 8, hy + 8], fill=c_red)

    img = add_fine_grain(img, amplitude=7, seed=1726)
    path = os.path.join(OUT_DIR, "hexi_beam_band.png")
    img.save(path, "PNG", optimize=True)
    return path


# ==============================================================================
# 3. IMPERIAL MARBLE RAMP: 汉白玉丹陛御路云龙海水江崖浮雕 + BUMP (1024x1536)
# ==============================================================================
def gen_danbi_yulu():
    W, H = 1024, 1536
    # Build crisp relief heightmap first (0..255), then shade warm Fangshan marble albedo from it!
    bump = Image.new("L", (W, H), 118)
    dr = ImageDraw.Draw(bump)

    # Outer carved framing moldings (双线卷草框边)
    dr.rectangle([16, 16, W - 17, H - 17], outline=232, width=26)
    dr.rectangle([48, 48, W - 49, H - 49], outline=82, width=12)
    dr.rectangle([66, 66, W - 67, H - 67], outline=218, width=14)
    dr.rectangle([86, 86, W - 87, H - 87], outline=96, width=8)

    # Scrollwork beads inside border channel
    for y in range(74, H - 74, 48):
        for x in (30, W - 30):
            dr.ellipse([x - 8, y - 14, x + 8, y + 14], fill=246, outline=130, width=2)
    for x in range(74, W - 74, 48):
        for y in (30, H - 30):
            dr.ellipse([x - 14, y - 8, x + 14, y + 8], fill=246, outline=130, width=2)

    # Bottom 24%: 海水江崖 (Slanted parallel sea waves + scalloped foam crests + central sacred mountain rock)
    y_sea_top = int(H * 0.76)
    # Slanted wave ridges (立水)
    for x in range(96, W - 96, 22):
        dr.line([(x, H - 96), (x + 56, y_sea_top + 110)], fill=185, width=7)
        dr.line([(x + 11, H - 96), (x + 67, y_sea_top + 110)], fill=90, width=4)
    # Rolling billow arcs (卧水翻浪)
    for row_i, yw in enumerate([y_sea_top + 92, y_sea_top + 48, y_sea_top + 8]):
        for x in range(110, W - 110, 76):
            off = 38 if row_i % 2 else 0
            dr.arc([x + off - 44, yw - 28, x + off + 44, yw + 42], 190, 350, fill=236, width=10)
            dr.arc([x + off - 32, yw - 18, x + off + 32, yw + 34], 195, 345, fill=165, width=5)
    # Central triple-peak sacred rock (寿山福海江崖)
    mx = W // 2
    for dx, pw, ph in [(-96, 62, 130), (96, 62, 130), (0, 82, 195)]:
        poly = [(mx + dx - pw, H - 96), (mx + dx - pw * 0.55, H - 96 - ph * 0.72),
                (mx + dx, H - 96 - ph), (mx + dx + pw * 0.55, H - 96 - ph * 0.72),
                (mx + dx + pw, H - 96)]
        dr.polygon(poly, fill=215, outline=248)

    # Upper 68%: Dense swirling Qing cloud scrolls (祥云) + Twin Ascending Cloud-Dragons + Top Sun/Pearl
    rng = random.Random(1735)
    # Background auspicious cloud clusters (如意云头)
    for cy in range(175, y_sea_top - 40, 128):
        for cx in (225, 385, 639, 799):
            jx = cx + rng.randint(-26, 26)
            jy = cy + rng.randint(-18, 18)
            dr.ellipse([jx - 56, jy - 30, jx + 56, jy + 30], fill=162, outline=224, width=6)
            dr.ellipse([jx - 32, jy - 18, jx + 32, jy + 18], fill=192, outline=240, width=4)
            dr.arc([jx - 72, jy - 16, jx + 72, jy + 52], 10, 170, fill=208, width=6)

    # Top-center radiant imperial pearl (旭日宝珠)
    dr.ellipse([mx - 64, 168, mx + 64, 296], fill=244, outline=255, width=6)
    dr.ellipse([mx - 36, 196, mx + 36, 268], fill=255)
    for k in range(16):
        a = 2 * math.pi * k / 16
        dr.line([(mx + int(66 * math.cos(a)), 232 + int(66 * math.sin(a))),
                 (mx + int(102 * math.cos(a)), 232 + int(102 * math.sin(a)))], fill=232, width=6)

    # Central monumental coiling dragon relief (正中升龙高浮雕)
    spine = []
    for k in range(28):
        t = k / 27.0
        px = mx + int(165 * math.sin(t * math.pi * 2.55))
        py = int(330 + t * (y_sea_top - 390))
        spine.append((px, py))
    # Wide sculpted torso + dorsal ridge scales + bright edge highlight
    dr.line(spine, fill=92, width=72)
    dr.line(spine, fill=206, width=54)
    dr.line(spine, fill=246, width=22)
    for k in range(2, len(spine) - 2, 2):
        px, py = spine[k]
        dr.ellipse([px - 34, py - 24, px + 34, py + 24], outline=238, width=5)
    # Sculpted dragon head at top facing pearl
    hx, hy = spine[0]
    dr.ellipse([hx - 62, hy - 54, hx + 62, hy + 54], fill=232, outline=255, width=6)
    dr.ellipse([hx - 34, hy - 26, hx + 34, hy + 26], fill=248)

    # Soften relief transitions like real hand-carved white marble
    bump_soft = bump.filter(ImageFilter.GaussianBlur(radius=2.2))
    bump_path = os.path.join(OUT_DIR, "danbi_yulu_bump.png")
    bump_soft.save(bump_path, "PNG", optimize=True)

    # Convert heightmap into warm sunlit Fangshan white marble albedo (subtle cavity occlusion in recessed valleys!)
    albedo = Image.new("RGB", (W, H))
    b_data = list(bump_soft.getdata())
    # Add gentle diagonal marble vein modulation
    a_data = []
    for idx, bv in enumerate(b_data):
        x = idx % W
        y = idx // W
        vein = math.sin((x * 0.014 + y * 0.009) + 1.8 * math.sin(x * 0.006 - y * 0.011))
        vein_k = 1.0 - 0.035 * max(0.0, vein)
        # Recessed relief valleys slightly cooler/darker grey-ivory; raised crests warm creamy marble
        t = bv / 255.0
        r = int(min(255, (186 + 56 * t) * vein_k))
        g = int(min(255, (182 + 54 * t) * vein_k))
        b = int(min(255, (174 + 50 * t) * vein_k))
        a_data.append((r, g, b))
    albedo.putdata(a_data)
    albedo = add_fine_grain(albedo, amplitude=5, seed=1736)
    alb_path = os.path.join(OUT_DIR, "danbi_yulu.png")
    albedo.save(alb_path, "PNG", optimize=True)
    return alb_path, bump_path


# ==============================================================================
# 4. FANGSHAN WHITE MARBLE: 房山汉白玉石纹 (1024x1024, seamless)
# ==============================================================================
def gen_xumizuo_marble():
    W, H = 1024, 1024
    # Compute at 512x512 and smoothly upscale for fast seamless periodic veining
    S = 512
    img = Image.new("RGB", (S, S))
    data = []
    twopi = 2.0 * math.pi
    for y in range(S):
        ty = y / S
        for x in range(S):
            tx = x / S
            v1 = math.sin(twopi * (tx * 2 + ty * 1) + 1.6 * math.sin(twopi * (tx * 3 - ty * 2)))
            v2 = math.sin(twopi * (tx * 5 - ty * 3) + 1.1 * math.cos(twopi * (tx * 2 + ty * 4)))
            # Delicate Fangshan grey-blue mineral threads
            vein = max(0.0, v1) ** 3 * 0.08 + max(0.0, v2) ** 4 * 0.045
            warm = 0.018 * math.sin(twopi * (tx + ty))
            r = int(226 * (1.0 - vein) + 8 * warm)
            g = int(222 * (1.0 - vein * 0.95) + 6 * warm)
            b = int(214 * (1.0 - vein * 0.80))
            data.append((max(0, min(255, r)), max(0, min(255, g)), max(0, min(255, b))))
    img.putdata(data)
    img = img.resize((W, H), Image.Resampling.BICUBIC)
    img = add_fine_grain(img, amplitude=6, seed=1740)
    path = os.path.join(OUT_DIR, "xumizuo_marble.png")
    img.save(path, "PNG", optimize=True)
    return path


# ==============================================================================
# 5. QING FINE-JOINT GRAY BRICK WALL: 清式干摆磨砖对缝灰墙 (1024x1024, seamless)
# ==============================================================================
def gen_gray_brick():
    W, H = 1024, 1024
    img = Image.new("RGB", (W, H), (168, 166, 160))  # Razor-thin lime mortar joints
    dr = ImageDraw.Draw(img)
    rng = random.Random(1741)

    rows = 16
    cols = 4
    rh = H // rows
    cw = W // cols
    for r in range(rows):
        y0 = r * rh
        offset = (cw // 2) if (r % 2 == 1) else 0
        for c in range(-1, cols + 1):
            x0 = c * cw + offset
            # Subtle kiln-gray tonal shift per brick (干摆磨砖清雅均匀)
            base = rng.randint(128, 146)
            col = (base, base + rng.randint(0, 3), base + rng.randint(3, 7))
            dr.rectangle([x0 + 2, y0 + 2, x0 + cw - 2, y0 + rh - 2], fill=col)
            # Fine top highlight / bottom micro-shadow
            dr.line([(x0 + 2, y0 + 2), (x0 + cw - 2, y0 + 2)], fill=(base + 8, base + 9, base + 11), width=1)
            dr.line([(x0 + 2, y0 + rh - 2), (x0 + cw - 2, y0 + rh - 2)], fill=(base - 10, base - 10, base - 8), width=1)

    img = add_fine_grain(img, amplitude=7, seed=1742)
    path = os.path.join(OUT_DIR, "gray_brick_wall.png")
    img.save(path, "PNG", optimize=True)
    return path


# ==============================================================================
# 6. QING CHARCOAL-GRAY CYLINDRICAL TILE: 官式青灰筒瓦肌理 (1024x1024, seamless)
# ==============================================================================
def gen_qing_tile():
    W, H = 1024, 1024
    img = Image.new("RGB", (W, H), (66, 72, 78))
    dr = ImageDraw.Draw(img)
    rng = random.Random(1743)

    # Vertical tile ribs + subtle horizontal course overlaps + kiln patina
    n_ribs = 16
    rw = W // n_ribs
    for i in range(n_ribs):
        x0 = i * rw
        tone_shift = rng.randint(-5, 6)
        for dx in range(rw):
            u = dx / rw
            # Cylindrical tile shading curve across each rib
            shade = 0.78 + 0.30 * math.sin(u * math.pi)
            r = int(max(24, min(140, (62 + tone_shift) * shade)))
            g = int(max(26, min(145, (68 + tone_shift) * shade)))
            b = int(max(30, min(155, (76 + tone_shift) * shade)))
            dr.line([(x0 + dx, 0), (x0 + dx, H)], fill=(r, g, b))
    # Subtle horizontal tile lap lines
    for y in range(0, H, 64):
        dr.line([(0, y), (W, y)], fill=(42, 46, 52), width=3)
        dr.line([(0, y + 3), (W, y + 3)], fill=(86, 92, 100), width=1)

    img = add_fine_grain(img, amplitude=8, seed=1744)
    path = os.path.join(OUT_DIR, "qing_tile_glaze.png")
    img.save(path, "PNG", optimize=True)
    return path


# ==============================================================================
# 7. CONTACT SHEET FOR VISUAL QA
# ==============================================================================
def build_contact_sheet(paths):
    W, H = 2000, 1320
    cv = Image.new("RGB", (W, H), (245, 243, 238))
    dr = ImageDraw.Draw(cv)
    ft = ImageFont.truetype(FONT_SANS_BOLD, 34, index=2)
    fl = ImageFont.truetype(FONT_SANS_BOLD, 20, index=2)
    fs = ImageFont.truetype(FONT_SANS_REG,  17, index=2)

    dr.text((56, 34), "正大光明 · 主殿 v0.3 自绘核心贴图资产库（纯程序化绘制）", font=ft, fill=(34, 32, 28))
    dr.text((56, 80), "零第三方素材 · 贴图与尺寸参数完全解耦 · 许可：CC BY-SA 4.0（图）/ MIT（脚本）", font=fs, fill=(108, 102, 92))
    dr.line([(56, 114), (W - 56, 114)], fill=(205, 199, 188), width=2)

    slots = [
        ("01 雍正御书「正大光明」匾额 (1600×720)", paths["plaque"], (56, 136, 940, 480)),
        ("02 正殿金龙和玺青绿彩画额枋 (2048×512 无缝)", paths["hexi"], (980, 136, 1944, 480)),
        ("03 汉白玉丹陛御路浮雕 (1024×1536)", paths["danbi"], (56, 512, 490, 1264)),
        ("04 丹陛御路凹凸高度图 (1024×1536)", paths["danbi_bump"], (518, 512, 952, 1264)),
        ("05 房山汉白玉须弥座石纹 (1024²)", paths["marble"], (980, 512, 1448, 874)),
        ("06 清式干摆磨砖对缝灰墙 (1024²)", paths["brick"], (1476, 512, 1944, 874)),
        ("07 官式青灰筒瓦窑变肌理 (1024²)", paths["tile"], (980, 902, 1448, 1264)),
    ]
    for title, p, (x0, y0, x1, y1) in slots:
        dr.rounded_rectangle([x0, y0, x1, y1], radius=8, fill=(252, 251, 248), outline=(205, 199, 188), width=2)
        dr.text((x0 + 16, y0 + 12), title, font=fl, fill=(34, 32, 28))
        im = Image.open(p).convert("RGB")
        bw, bh = (x1 - x0) - 32, (y1 - y0) - 56
        sc = min(bw / im.width, bh / im.height)
        im = im.resize((max(1, int(im.width * sc)), max(1, int(im.height * sc))), Image.Resampling.LANCZOS)
        cv.paste(im, (x0 + 16 + (bw - im.width) // 2, y0 + 44 + (bh - im.height) // 2))

    # Info card in bottom-right slot
    bx0, by0, bx1, by1 = 1476, 902, 1944, 1264
    dr.rounded_rectangle([bx0, by0, bx1, by1], radius=8, fill=(252, 251, 248), outline=(205, 199, 188), width=2)
    dr.text((bx0 + 18, by0 + 16), "设计要点与复核说明", font=fl, fill=(146, 56, 38))
    notes = [
        "• 匾额依清宫旧制右起书写「明光大正」",
        "• 额枋采用正殿级石青枋心金龙和玺彩画",
        "• 丹陛御路配高反差法线/凹凸双图雕刻感",
        "• 汉白玉、磨砖、筒瓦均支持 UV 无缝平铺",
        "• 等 Issue #75 确认比例后直接挂载全殿",
    ]
    for i, line in enumerate(notes):
        dr.text((bx0 + 18, by0 + 66 + i * 52), line, font=fs, fill=(72, 68, 60))

    sheet = os.path.join(OUT_DIR, "texture_preview_sheet.png")
    cv.save(sheet, "PNG", optimize=True)
    return sheet


if __name__ == "__main__":
    p_plaque = gen_plaque()
    p_hexi   = gen_hexi_beam()
    p_danbi, p_bump = gen_danbi_yulu()
    p_marble = gen_xumizuo_marble()
    p_brick  = gen_gray_brick()
    p_tile   = gen_qing_tile()
    sheet = build_contact_sheet({
        "plaque": p_plaque, "hexi": p_hexi, "danbi": p_danbi,
        "danbi_bump": p_bump, "marble": p_marble, "brick": p_brick, "tile": p_tile,
    })
    print("Generated all 7 textures + contact sheet:", sheet)
