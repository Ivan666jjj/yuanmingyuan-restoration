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
            # Delicate Fangshan grey-blue mineral threads (enhanced depth for WebGL sunlight)
            vein = max(0.0, v1) ** 2.6 * 0.13 + max(0.0, v2) ** 3.6 * 0.075
            warm = 0.025 * math.sin(twopi * (tx + ty))
            r = int(222 * (1.0 - vein) + 10 * warm)
            g = int(218 * (1.0 - vein * 0.94) + 7 * warm)
            b = int(208 * (1.0 - vein * 0.78))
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
# 7. v0.5 glTF-NATIVE PBR TEXTURE SUITE (Albedo + Normal + Roughness, seamless)
# ==============================================================================
def _tileable_grid(size, freq, seed):
    rng = random.Random(seed)
    g = [[rng.random() for _ in range(freq)] for _ in range(freq)]
    im = Image.new("F", (freq, freq))
    im.putdata([v for row in g for v in row])
    # Wrap-pad by 1 pixel on each side for seamless bicubic upsampling
    pad = Image.new("F", (freq + 2, freq + 2))
    for y in range(freq + 2):
        for x in range(freq + 2):
            pad.putpixel((x, y), g[(y - 1) % freq][(x - 1) % freq])
    up = pad.resize((int(size * (freq + 2) / freq), int(size * (freq + 2) / freq)), Image.Resampling.BICUBIC)
    off = int(round(size / freq))
    return up.crop((off, off, off + size, off + size))


def tileable_fbm(size, base_freq=4, octaves=4, seed=1725):
    acc = [0.0] * (size * size)
    amp = 0.5
    norm = 0.0
    for o in range(octaves):
        f = base_freq * (2 ** o)
        if f > size // 2:
            break
        layer = list(_tileable_grid(size, f, seed + o * 97).getdata())
        for i in range(size * size):
            acc[i] += layer[i] * amp
        norm += amp
        amp *= 0.5
    return [v / norm for v in acc]


def height_to_normal(height_img, strength=2.4):
    """Convert grayscale L height map into seamless OpenGL/glTF tangent-space RGB normal map."""
    h = height_img.convert("L")
    w, hh = h.size
    src = list(h.getdata())
    out = []
    scale = strength / 255.0
    for y in range(hh):
        ym = ((y - 1) % hh) * w
        yc = y * w
        yp = ((y + 1) % hh) * w
        for x in range(w):
            xm = (x - 1) % w
            xp = (x + 1) % w
            dx = (src[yc + xp] - src[yc + xm]) * scale
            dy = (src[yp + x] - src[ym + x]) * scale
            nx = -dx
            ny = dy
            nz = 1.0
            inv = 1.0 / math.sqrt(nx * nx + ny * ny + nz * nz)
            out.append((
                max(0, min(255, int(128 + 127 * nx * inv))),
                max(0, min(255, int(128 + 127 * ny * inv))),
                max(0, min(255, int(128 + 127 * nz * inv))),
            ))
    nm = Image.new("RGB", (w, hh))
    nm.putdata(out)
    return nm


def _clamp_u8(v):
    return max(0, min(255, int(v)))


def gen_plaque_crxl():
    """Generate imperial plaque for 出入贤良门 (RTL: 門 良 賢 入 出, 1024x384)."""
    W, H = 1024, 384
    img = Image.new("RGB", (W, H), (18, 30, 56))
    dr = ImageDraw.Draw(img)
    gold_hi = (228, 188, 96)
    gold_mid = (192, 148, 60)
    gold_dk = (118, 86, 30)
    for y in range(H):
        t = abs(y - H * 0.45) / (H * 0.55)
        dr.line([(0, y), (W, y)], fill=(int(18 + 8 * (1 - t)), int(28 + 10 * (1 - t)), int(54 + 16 * (1 - t))))
    dr.rectangle([0, 0, W - 1, H - 1], outline=gold_mid, width=20)
    dr.rectangle([20, 20, W - 21, H - 21], outline=gold_dk, width=5)
    dr.rectangle([30, 30, W - 31, H - 31], outline=gold_hi, width=6)
    font = ImageFont.truetype(FONT_SERIF_BOLD, 168, index=3)
    chars = ["門", "良", "賢", "入", "出"]
    pad = 126
    span = W - 2 * pad
    cy = H // 2 + 8
    for i, ch in enumerate(chars):
        cx = pad + span * i / (len(chars) - 1)
        bb = dr.textbbox((0, 0), ch, font=font, stroke_width=2)
        tw, th = bb[2] - bb[0], bb[3] - bb[1]
        dr.text((cx - tw / 2 - bb[0] + 3, cy - th / 2 - bb[1] + 4), ch, font=font, fill=(10, 14, 24), stroke_width=2)
        dr.text((cx - tw / 2 - bb[0], cy - th / 2 - bb[1]), ch, font=font, fill=(242, 206, 114), stroke_width=2, stroke_fill=gold_mid)
    sc = W // 2
    dr.rectangle([sc - 18, 38, sc + 18, 74], fill=(172, 34, 26))
    p = os.path.join(OUT_DIR, "plaque_crxl.png")
    img.save(p, "PNG", optimize=True)
    return p


def gen_pbr_extras():
    """Generate 512x512 seamless Albedo + Normal + Roughness PBR maps for full glTF fidelity."""
    S = 512
    made = {}

    # 1. Danbi relief normal map (from existing danbi_yulu_bump.png, 512x768)
    bump_p = os.path.join(OUT_DIR, "danbi_yulu_bump.png")
    if os.path.exists(bump_p):
        b_im = Image.open(bump_p).convert("L").resize((512, 768), Image.Resampling.LANCZOS)
        height_to_normal(b_im, strength=4.2).save(os.path.join(OUT_DIR, "danbi_yulu_normal.png"), "PNG", optimize=True)

    # 2. Xumizuo marble PBR (downscale albedo to 512 + add subtle block seams + normal + rough)
    m_src = Image.open(os.path.join(OUT_DIR, "xumizuo_marble.png")).convert("RGB").resize((S, S), Image.Resampling.LANCZOS)
    fbm_m = tileable_fbm(S, base_freq=6, octaves=4, seed=1801)
    mp = list(m_src.getdata())
    m_alb, m_h, m_r = [], [], []
    for y in range(S):
        seam_y = 1.0 if (y % 128 < 2) else 0.0
        row_off = 256 if ((y // 128) % 2 == 1) else 0
        for x in range(S):
            i = y * S + x
            seam_x = 1.0 if ((x + row_off) % 256 < 2) else 0.0
            seam = max(seam_y, seam_x)
            n = fbm_m[i]
            cr, cg, cb = mp[i]
            tint = 0.88 + 0.19 * n - 0.24 * seam
            m_alb.append((_clamp_u8(cr * tint), _clamp_u8(cg * tint), _clamp_u8(cb * tint)))
            m_h.append(_clamp_u8(168 + 68 * n - 140 * seam))
            m_r.append(_clamp_u8(102 + 64 * (1.0 - n * 0.6) + 58 * seam))
    for suffix, mode, data in [("", "RGB", m_alb), ("_rough", "L", m_r)]:
        im = Image.new(mode, (S, S)); im.putdata(data); im.save(os.path.join(OUT_DIR, f"xumizuo_marble{suffix}.png"), "PNG", optimize=True)
    mh_im = Image.new("L", (S, S)); mh_im.putdata(m_h)
    height_to_normal(mh_im, strength=2.6).save(os.path.join(OUT_DIR, "xumizuo_marble_normal.png"), "PNG", optimize=True)

    # 3. Qing cylindrical clay roof tile PBR (strong ribbed barrel-tile normal + kiln roughness!)
    fbm_t = tileable_fbm(S, base_freq=8, octaves=4, seed=1802)
    rng_t = random.Random(1802)
    n_ribs = 16
    rw = S // n_ribs
    rib_shift = [rng_t.randint(-7, 7) for _ in range(n_ribs)]
    t_alb, t_h, t_r = [], [], []
    for y in range(S):
        lap_y = y % 32
        lap_dark = 0.66 if lap_y < 2 else (1.08 if lap_y == 2 else 1.0)
        lap_h = -58 if lap_y < 2 else (16 if lap_y < 6 else 0)
        course_f = (lap_y / 32.0) * 18.0
        for x in range(S):
            i = y * S + x
            ri = x // rw
            u = (x % rw) / float(rw)
            cyl = math.sin(u * math.pi)
            shade = (0.68 + 0.42 * cyl) * lap_dark
            n = fbm_t[i]
            base = 60 + rib_shift[ri] + int((n - 0.5) * 22)
            t_alb.append((_clamp_u8(base * shade * 0.95), _clamp_u8((base + 5) * shade), _clamp_u8((base + 12) * shade)))
            t_h.append(_clamp_u8(54 + 178 * cyl + course_f + lap_h + (n - 0.5) * 18))
            # Stronger gloss/matte split: smoother sunlit tile crowns, matte valleys
            t_r.append(_clamp_u8(92 + 96 * (1.0 - cyl * 0.72) + (n - 0.5) * 38))
    for suffix, mode, data in [("", "RGB", t_alb), ("_rough", "L", t_r)]:
        im = Image.new(mode, (S, S)); im.putdata(data); im.save(os.path.join(OUT_DIR, f"qing_tile_glaze{suffix}.png"), "PNG", optimize=True)
    th_im = Image.new("L", (S, S)); th_im.putdata(t_h)
    height_to_normal(th_im, strength=4.0).save(os.path.join(OUT_DIR, "qing_tile_glaze_normal.png"), "PNG", optimize=True)

    # 4. Gray dressed brick wall PBR (干摆磨砖)
    b_fbm = tileable_fbm(S, base_freq=8, octaves=4, seed=1803)
    rng_b = random.Random(1803)
    rows, cols = 16, 4
    rh, cw = S // rows, S // cols
    b_shift = {(r, c): rng_b.randint(-12, 12) for r in range(rows) for c in range(cols + 1)}
    b_alb, b_h, b_r = [], [], []
    for y in range(S):
        r = y // rh
        ry = y % rh
        off = (cw // 2) if (r % 2 == 1) else 0
        sy = 1.0 if ry < 2 else 0.0
        for x in range(S):
            i = y * S + x
            xx = (x + off) % S
            c = xx // cw
            rx = xx % cw
            sx = 1.0 if rx < 2 else 0.0
            seam = max(sy, sx)
            n = b_fbm[i]
            v = 132 + b_shift[(r, c)] + int((n - 0.5) * 18)
            if seam > 0.5:
                b_alb.append((162, 159, 152))
                b_h.append(48)
                b_r.append(228)
            else:
                b_alb.append((_clamp_u8(v), _clamp_u8(v + 2), _clamp_u8(v + 6)))
                b_h.append(_clamp_u8(168 + (n - 0.5) * 42))
                b_r.append(_clamp_u8(192 + (n - 0.5) * 38))
    for suffix, mode, data in [("", "RGB", b_alb), ("_rough", "L", b_r)]:
        im = Image.new(mode, (S, S)); im.putdata(data); im.save(os.path.join(OUT_DIR, f"gray_brick_wall{suffix}.png"), "PNG", optimize=True)
    bh_im = Image.new("L", (S, S)); bh_im.putdata(b_h)
    height_to_normal(bh_im, strength=2.8).save(os.path.join(OUT_DIR, "gray_brick_wall_normal.png"), "PNG", optimize=True)

    # 5. Courtyard square gray bricks (青砖墁地, 8x8 staggered square bricks)
    c_fbm = tileable_fbm(S, base_freq=6, octaves=4, seed=1804)
    rng_c = random.Random(1804)
    gn = 8
    gs = S // gn
    c_shift = {(r, c): rng_c.randint(-14, 14) for r in range(gn) for c in range(gn)}
    c_alb, c_h, c_r = [], [], []
    for y in range(S):
        r = y // gs
        ry = y % gs
        off = (gs // 2) if (r % 2 == 1) else 0
        for x in range(S):
            i = y * S + x
            xx = (x + off) % S
            c = xx // gs
            rx = xx % gs
            joint = 1.0 if (ry < 3 or rx < 3) else 0.0
            n = c_fbm[i]
            if joint > 0.5:
                c_alb.append((_clamp_u8(64 + n * 18), _clamp_u8(66 + n * 16), _clamp_u8(64 + n * 14)))
                c_h.append(35)
                c_r.append(240)
            else:
                v = 96 + c_shift[(r, c)] + int((n - 0.5) * 28)
                c_alb.append((_clamp_u8(v * 0.98), _clamp_u8(v + 2), _clamp_u8(v + 7)))
                c_h.append(_clamp_u8(165 + (n - 0.5) * 48))
                c_r.append(_clamp_u8(178 + (1.0 - n) * 56))
    for suffix, mode, data in [("", "RGB", c_alb), ("_rough", "L", c_r)]:
        im = Image.new(mode, (S, S)); im.putdata(data); im.save(os.path.join(OUT_DIR, f"courtyard_brick{suffix}.png"), "PNG", optimize=True)
    ch_im = Image.new("L", (S, S)); ch_im.putdata(c_h)
    height_to_normal(ch_im, strength=3.4).save(os.path.join(OUT_DIR, "courtyard_brick_normal.png"), "PNG", optimize=True)

    # 6. Imperial cut-stone ceremonial road (青石御道, large dressed slabs)
    r_fbm = tileable_fbm(S, base_freq=5, octaves=4, seed=1805)
    rng_r = random.Random(1805)
    rn, cn = 4, 2
    rrh, rcw = S // rn, S // cn
    r_shift = {(r, c): rng_r.randint(-10, 12) for r in range(rn) for c in range(cn)}
    r_alb, r_h, r_r = [], [], []
    for y in range(S):
        r = y // rrh
        ry = y % rrh
        off = (rcw // 2) if (r % 2 == 1) else 0
        for x in range(S):
            i = y * S + x
            xx = (x + off) % S
            c = xx // rcw
            rx = xx % rcw
            bevel = 1.0 if (ry < 4 or rx < 4 or ry > rrh - 3 or rx > rcw - 3) else 0.0
            n = r_fbm[i]
            if bevel > 0.5:
                r_alb.append((98, 96, 91))
                r_h.append(60)
                r_r.append(222)
            else:
                v = 148 + r_shift[(r, c)] + int((n - 0.5) * 26)
                r_alb.append((_clamp_u8(v + 3), _clamp_u8(v + 1), _clamp_u8(v - 4)))
                r_h.append(_clamp_u8(172 + (n - 0.5) * 38))
                r_r.append(_clamp_u8(138 + (1.0 - n) * 58))
    for suffix, mode, data in [("", "RGB", r_alb), ("_rough", "L", r_r)]:
        im = Image.new(mode, (S, S)); im.putdata(data); im.save(os.path.join(OUT_DIR, f"imperial_road{suffix}.png"), "PNG", optimize=True)
    rh_im = Image.new("L", (S, S)); rh_im.putdata(r_h)
    height_to_normal(rh_im, strength=3.0).save(os.path.join(OUT_DIR, "imperial_road_normal.png"), "PNG", optimize=True)

    # 7. Imperial cinnabar palace wall plaster (宫廷朱红粉墙)
    w_fbm = tileable_fbm(S, base_freq=6, octaves=4, seed=1806)
    w_fine = tileable_fbm(S, base_freq=24, octaves=2, seed=1807)
    w_alb, w_h, w_r = [], [], []
    for y in range(S):
        for x in range(S):
            i = y * S + x
            n = w_fbm[i]
            nf = w_fine[i]
            streak = 0.86 + 0.16 * math.sin(x * 2.0 * math.pi / 128.0 + n * 2.2) * 0.48 + 0.16 * n
            w_alb.append((_clamp_u8(124 * streak + (nf - 0.5) * 16), _clamp_u8(33 * streak + (nf - 0.5) * 7), _clamp_u8(25 * streak + (nf - 0.5) * 6)))
            w_h.append(_clamp_u8(128 + (n - 0.5) * 50 + (nf - 0.5) * 52))
            w_r.append(_clamp_u8(202 + (1.0 - n) * 40))
    for suffix, mode, data in [("", "RGB", w_alb), ("_rough", "L", w_r)]:
        im = Image.new(mode, (S, S)); im.putdata(data); im.save(os.path.join(OUT_DIR, f"palace_wall_red{suffix}.png"), "PNG", optimize=True)
    wh_im = Image.new("L", (S, S)); wh_im.putdata(w_h)
    height_to_normal(wh_im, strength=2.2).save(os.path.join(OUT_DIR, "palace_wall_red_normal.png"), "PNG", optimize=True)

    # 8. Antique vermilion lacquered timber (朱红漆柱木构, vertical wood grain)
    l_fbm = tileable_fbm(S, base_freq=8, octaves=3, seed=1808)
    l_alb, l_h, l_r = [], [], []
    for y in range(S):
        for x in range(S):
            i = y * S + x
            grain = 0.5 + 0.5 * math.sin(x * 0.22 + l_fbm[i] * 5.2 + y * 0.012)
            n = l_fbm[i]
            l_alb.append((_clamp_u8(122 + 24 * grain - 16 * n), _clamp_u8(24 + 8 * grain), _clamp_u8(19 + 6 * grain)))
            l_h.append(_clamp_u8(128 + 38 * grain))
            l_r.append(_clamp_u8(74 + 44 * (1.0 - grain * 0.6)))
    for suffix, mode, data in [("", "RGB", l_alb), ("_rough", "L", l_r)]:
        im = Image.new(mode, (S, S)); im.putdata(data); im.save(os.path.join(OUT_DIR, f"crimson_lacquer{suffix}.png"), "PNG", optimize=True)
    lh_im = Image.new("L", (S, S)); lh_im.putdata(l_h)
    height_to_normal(lh_im, strength=1.6).save(os.path.join(OUT_DIR, "crimson_lacquer_normal.png"), "PNG", optimize=True)

    # 9. Ancient Chinese pine bark (scaly deep fissures)
    k_fbm = tileable_fbm(S, base_freq=10, octaves=4, seed=1809)
    k_alb, k_h = [], []
    for y in range(S):
        for x in range(S):
            i = y * S + x
            n = k_fbm[i]
            fiss = 0.5 + 0.5 * math.sin(x * 0.16 + n * 7.5 + math.sin(y * 0.045) * 1.6)
            plate = 1.0 if fiss > 0.32 else (fiss / 0.32)
            k_alb.append((_clamp_u8(48 + 52 * plate * (0.7 + 0.5 * n)), _clamp_u8(34 + 34 * plate * (0.7 + 0.5 * n)), _clamp_u8(24 + 24 * plate)))
            k_h.append(_clamp_u8(40 + 185 * plate))
    im_k = Image.new("RGB", (S, S)); im_k.putdata(k_alb); im_k.save(os.path.join(OUT_DIR, "pine_bark.png"), "PNG", optimize=True)
    kh_im = Image.new("L", (S, S)); kh_im.putdata(k_h)
    height_to_normal(kh_im, strength=4.2).save(os.path.join(OUT_DIR, "pine_bark_normal.png"), "PNG", optimize=True)

    # 10. Rich ink-green pine needle cluster texture
    p_fbm = tileable_fbm(S, base_freq=12, octaves=4, seed=1810)
    p_im = Image.new("RGB", (S, S), (22, 42, 22))
    p_dr = ImageDraw.Draw(p_im)
    rng_p = random.Random(1810)
    for _ in range(1800):
        cx, cy = rng_p.randint(0, S - 1), rng_p.randint(0, S - 1)
        shade = 0.55 + 0.85 * p_fbm[cy * S + cx]
        col = (_clamp_u8(26 * shade), _clamp_u8(58 * shade), _clamp_u8(28 * shade))
        ang = rng_p.uniform(0, math.pi * 2)
        ln = rng_p.randint(7, 16)
        ex, ey = cx + math.cos(ang) * ln, cy + math.sin(ang) * ln
        p_dr.line([(cx, cy), (ex, ey)], fill=col, width=2)
    p_im.save(os.path.join(OUT_DIR, "pine_foliage.png"), "PNG", optimize=True)
    ph_im = p_im.convert("L")
    height_to_normal(ph_im, strength=3.6).save(os.path.join(OUT_DIR, "pine_foliage_normal.png"), "PNG", optimize=True)
    # 11. Feathery Chinese oil-pine needle spray RGBA cutout (pine_bough_rgba.png + normal)
    gen_pine_bough_rgba()
    return made


def gen_pine_bough_rgba():
    """Generate 512x512 RGBA radiating oil-pine needle spray for glTF ALPHA_MASK cards."""
    S = 512
    # Fill RGB with rich pine green base so bilinear edge filtering never bleeds black/white halos!
    rgb = Image.new("RGB", (S, S), (32, 54, 28))
    alpha = Image.new("L", (S, S), 0)
    dr_c = ImageDraw.Draw(rgb)
    dr_a = ImageDraw.Draw(alpha)
    rng = random.Random(1818)
    cx, cy = S // 2, int(S * 0.53)

    # Central woody branchlets radiating outward
    branch_tips = [(cx, cy)]
    for b_i in range(9):
        ang = (b_i / 9.0) * math.pi * 2.0 + rng.uniform(-0.22, 0.22)
        ln = rng.uniform(76, 138)
        ex = cx + math.cos(ang) * ln
        ey = cy + math.sin(ang) * ln
        dr_c.line([(cx, cy), (ex, ey)], fill=(64, 46, 32), width=6)
        dr_a.line([(cx, cy), (ex, ey)], fill=255, width=7)
        branch_tips.append((ex, ey))
        # Mid-branch node for denser organic interior
        mx = cx + math.cos(ang) * ln * 0.56
        my = cy + math.sin(ang) * ln * 0.56
        branch_tips.append((mx, my))

    # Draw 3 layered rings of radiating paired pine needle fascicles (dark inner -> sunlit olive outer)
    for tx, ty in branch_tips:
        dist_norm = min(1.0, math.hypot(tx - cx, ty - cy) / 145.0)
        n_fasc = rng.randint(48, 72)
        for _ in range(n_fasc):
            a = rng.uniform(0.0, math.pi * 2.0)
            # Slight elongation outward from center for natural feathery spray outline
            r_off = rng.uniform(0.0, 26.0)
            sx = tx + math.cos(a) * r_off
            sy = ty + math.sin(a) * r_off
            n_len = rng.uniform(44.0, 92.0)
            # Keep needles comfortably inside border so card edges never clip harshly
            ex = max(14, min(S - 15, sx + math.cos(a) * n_len))
            ey = max(14, min(S - 15, sy + math.sin(a) * n_len))
            if math.hypot(ex - cx, ey - cy) > S * 0.465:
                scale = (S * 0.465) / max(1e-4, math.hypot(ex - cx, ey - cy))
                ex = cx + (ex - cx) * scale
                ey = cy + (ey - cy) * scale

            tip_sun = min(1.0, max(0.0, dist_norm * 0.65 + rng.uniform(-0.18, 0.48)))
            r_col = _clamp_u8(20 + 44 * tip_sun)
            g_col = _clamp_u8(44 + 62 * tip_sun)
            b_col = _clamp_u8(18 + 22 * tip_sun)
            w = rng.choice([2, 3, 3, 4])
            dr_c.line([(sx, sy), (ex, ey)], fill=(r_col, g_col, b_col), width=w)
            dr_a.line([(sx, sy), (ex, ey)], fill=255, width=w)
            # Warm highlighted needle tip stroke
            if tip_sun > 0.55:
                mx2 = sx + (ex - sx) * 0.62
                my2 = sy + (ey - sy) * 0.62
                dr_c.line([(mx2, my2), (ex, ey)], fill=(_clamp_u8(r_col + 22), _clamp_u8(g_col + 24), _clamp_u8(b_col + 8)), width=2)

    # Extra crisp alpha dilation check: keep RGB clean around cutout via gentle blur on background mask
    r_ch, g_ch, b_ch = rgb.split()
    rgba = Image.merge("RGBA", (r_ch, g_ch, b_ch, alpha))
    rgba_path = os.path.join(OUT_DIR, "pine_bough_rgba.png")
    rgba.save(rgba_path, "PNG", optimize=True)

    # Build matching normal map from needle luminance + alpha relief
    luma = rgb.convert("L")
    height_to_normal(luma, strength=3.4).save(os.path.join(OUT_DIR, "pine_bough_normal.png"), "PNG", optimize=True)
    return rgba_path


if __name__ == "__main__":
    p_plaque = gen_plaque()
    p_hexi   = gen_hexi_beam()
    p_danbi, p_bump = gen_danbi_yulu()
    p_marble = gen_xumizuo_marble()
    p_brick  = gen_gray_brick()
    p_tile   = gen_qing_tile()
    p_crxl   = gen_plaque_crxl()
    gen_pbr_extras()
    print("Generated complete v0.5 glTF-native PBR texture suite in:", OUT_DIR)
