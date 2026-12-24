#!/usr/bin/env python3
"""Generate 1200×630 per-scene Open Graph cards from restoration images.

Usage (from repo root, requires Pillow + CJK fonts):
  python3 scripts/gen-og.py                          # all scenes in src/data/scenes.json
  python3 scripts/gen-og.py --only baoxiangsi        # regenerate one/more scenes
  python3 scripts/gen-og.py --src /path/to/restorations  # override source dir (default public/images/restorations)

Output: public/og/<scene-id>.jpg (referenced by SceneDetailPage ogImage).
"""
import argparse
import json
from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter, ImageFont

ROOT = Path(__file__).resolve().parents[1]
OUT_DIR = ROOT / 'public' / 'og'
W, H = 1200, 630

CN_FONTS = [
    ('/System/Library/Fonts/Supplemental/Songti.ttc', 1),
    ('/System/Library/Fonts/Supplemental/Songti.ttc', 0),
    ('/System/Library/Fonts/Hiragino Sans GB.ttc', 0),
    ('/usr/share/fonts/opentype/noto/NotoSerifCJK-Bold.ttc', 3),
    ('/usr/share/fonts/opentype/noto/NotoSansCJK-Bold.ttc', 3),
]
SERIF_LATIN = [
    '/System/Library/Fonts/Supplemental/Georgia Italic.ttf',
    '/System/Library/Fonts/Supplemental/Georgia.ttf',
    '/usr/share/fonts/truetype/dejavu/DejaVuSerif-Italic.ttf',
]


def load_font(size, cn=False, italic=False, bold=False):
    if cn:
        for fp, idx in CN_FONTS:
            try:
                return ImageFont.truetype(fp, size, index=idx if bold else min(idx, 1))
            except Exception:
                continue
    else:
        for fp in ([SERIF_LATIN[0], SERIF_LATIN[1]] if italic else [SERIF_LATIN[1], SERIF_LATIN[0]]):
            try:
                return ImageFont.truetype(fp, size)
            except Exception:
                continue
    return ImageFont.load_default()


def fit_font(draw, text, max_w, size, **kw):
    f = load_font(size, **kw)
    while size > 16:
        bb = draw.textbbox((0, 0), text, font=f)
        if bb[2] - bb[0] <= max_w:
            break
        size -= 2
        f = load_font(size, **kw)
    return f


def cover_crop(im, w, h):
    sw, sh = im.size
    scale = max(w / sw, h / sh)
    nw, nh = int(round(sw * scale)) + 1, int(round(sh * scale)) + 1
    im = im.resize((nw, nh), Image.LANCZOS)
    x0 = (nw - w) // 2
    y0 = int((nh - h) * 0.46)
    return im.crop((x0, y0, x0 + w, y0 + h)).convert('RGB')


def bottom_gradient(w, h, start=0.38):
    grad = Image.new('L', (1, h), 0)
    px = grad.load()
    for y in range(h):
        t = (y - int(h * start)) / max(1, h - int(h * start))
        t = max(0.0, min(1.0, t))
        px[0, y] = int(232 * (t ** 1.35))
    return grad.resize((w, h))


def make_card(scene, src_path, out_path):
    im = Image.open(src_path).convert('RGB')
    im = cover_crop(im, W, H)
    overlay = Image.new('RGB', (W, H), (10, 8, 6))
    mask = bottom_gradient(W, H)
    card = Image.composite(overlay, im, mask)
    d = ImageDraw.Draw(card)

    name = scene.get('name', scene['id'])
    en_name = scene.get('en', '')
    meta = f"{scene.get('garden', '')} · {scene.get('category', '')}".strip(' ·')
    x = 64

    # overline with gold rule
    d.rectangle([x, 372, x + 46, 376], fill=(232, 196, 120))
    f_meta = fit_font(d, meta, 640, 25, cn=True, bold=True)
    d.text((x + 62, 360), meta, font=f_meta, fill=(236, 206, 146))

    f_title = fit_font(d, name, 720, 82, cn=True, bold=True)
    d.text((x - 2, 400), name, font=f_title, fill=(250, 246, 236))

    if en_name:
        f_en = fit_font(d, en_name, 700, 29, italic=True)
        d.text((x, 512), en_name, font=f_en, fill=(228, 220, 204))

    # brand line (bottom right)
    brand = '圆明园数字复原计划'
    tag = '个人非官方开源项目 · AI 考据复原 · CC BY-SA 4.0'
    f_tag = load_font(19, cn=True)
    tw = d.textbbox((0, 0), tag, font=f_tag)[2]
    d.text((W - 56 - tw, 584), tag, font=f_tag, fill=(212, 204, 190))
    f_brand = load_font(24, cn=True, bold=True)
    bw = d.textbbox((0, 0), brand, font=f_brand)[2]
    d.rectangle([W - 56 - bw - 40, 540, W - 56 - bw - 14, 544], fill=(232, 196, 120))
    d.text((W - 56 - bw, 524), brand, font=f_brand, fill=(246, 240, 226))

    out_path.parent.mkdir(parents=True, exist_ok=True)
    card.save(out_path, 'JPEG', quality=82, optimize=True, progressive=True)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--src', default=str(ROOT / 'public' / 'images' / 'restorations'))
    ap.add_argument('--only', default='')
    ap.add_argument('--all', action='store_true', default=True)
    args = ap.parse_args()
    scenes = json.loads((ROOT / 'src' / 'data' / 'scenes.json').read_text(encoding='utf-8'))['scenes']
    only = {s.strip() for s in args.only.split(',') if s.strip()}
    src_dir = Path(args.src)
    done = 0
    for s in scenes:
        if only and s['id'] not in only:
            continue
        sp = src_dir / f"{s['id']}.webp"
        if not sp.exists():
            # some scenes store a shorter restoration filename in scene.image
            rel = s.get('image', '')
            alt = ROOT / 'public' / rel.lstrip('/') if rel else None
            if alt and alt.exists():
                sp = alt
            else:
                print('missing source for', s['id'], sp)
                continue
        make_card(s, sp, OUT_DIR / f"{s['id']}.jpg")
        done += 1
    print('generated', done, 'OG cards ->', OUT_DIR)


if __name__ == '__main__':
    main()
