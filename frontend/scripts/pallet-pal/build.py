"""Build the Pallet Pal tour animations (UX fix 12, guided tour).

    cd frontend/scripts/pallet-pal
    python build.py                      # all 26 into src/assets/brand/mascot/tour/
    python build.py welcome_wave idle_wait   # only these (the contact sheet and manifest are always redone)
    python build.py --out <dir> [names]  # somewhere else

Needs Python with Pillow (WebP support) and Node with a local Chrome (render.mjs; set CHROME=/path/to/chrome if needed).
Per animation and theme (light, dark): pp_<name>_<theme>.webp (transparent, main file), pp_<name>_<theme>.gif (on the
app background of that theme), pp_<name>_<theme>.png (held pose, transparent). Then contact_sheet.png and manifest.json
for every animation in the out dir."""
from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
import tempfile

from PIL import Image, ImageDraw, ImageFont

from anims import ANIMS, FPS
from pal import PAL

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.normpath(os.path.join(HERE, '..', '..', 'src', 'assets', 'brand', 'mascot', 'tour'))
WORK = os.path.join(tempfile.gettempdir(), 'pallet-pal-frames')     # rendered frames; not kept in the repo
WEBP_MAX, GIF_MAX = 400_000, 800_000


def frames_for(name, theme):
    fn, n, plays, _ = ANIMS[name]
    work = os.path.join(WORK, f'{name}_{theme}')
    shutil.rmtree(work, ignore_errors=True)
    os.makedirs(work)
    for f in range(n):
        open(os.path.join(work, f'f{f:03d}.svg'), 'w', encoding='utf8').write(fn(theme, f))
    subprocess.run(['node', os.path.join(HERE, 'render.mjs'), work], check=True, capture_output=True)
    return [Image.open(os.path.join(work, f'f{f:03d}.png')).convert('RGBA') for f in range(n)]


def max_flash_rate(frames):
    """Big luminance swings per second (a flash = mean luminance change of 10% or more and back)."""
    lum = [sum(im.convert('L').getdata()) / (480 * 480 * 255) for im in frames]
    swings = sum(1 for a, b in zip(lum, lum[1:]) if abs(b - a) >= 0.10)
    return swings / 2 / (len(frames) / FPS)


def build(out, name):
    _, n, plays, _ = ANIMS[name]
    ms = round(1000 / FPS)
    report = {}
    for theme in ('light', 'dark'):
        fr = frames_for(name, theme)
        base = os.path.join(out, f'pp_{name}_{theme}')
        # WebP: transparent; loop = number of plays
        q = 88
        while True:
            fr[0].save(base + '.webp', save_all=True, append_images=fr[1:], duration=ms, loop=plays, quality=q, method=4,
                       lossless=False, alpha_quality=100, minimize_size=True)
            if os.path.getsize(base + '.webp') <= WEBP_MAX or q <= 50:
                break
            q -= 8
        # GIF: on the app background of this theme (GIF transparency has jagged edges); plays once = no loop block
        bg = PAL[theme]['bg']
        flat = []
        for im in fr:
            b = Image.new('RGBA', im.size, bg)
            b.alpha_composite(im)
            flat.append(b.convert('RGB'))
        pal_img = flat[-1].quantize(colors=128, method=Image.Quantize.MEDIANCUT)
        gfr = [im.quantize(palette=pal_img, dither=Image.Dither.NONE) for im in flat]
        kw = dict(save_all=True, append_images=gfr[1:], duration=ms, optimize=True, disposal=1)
        if plays > 1:
            kw['loop'] = plays - 1
        gfr[0].save(base + '.gif', **kw)
        fr[-1].save(base + '.png', optimize=True)
        report[theme] = dict(webp=os.path.getsize(base + '.webp'), gif=os.path.getsize(base + '.gif'), png=os.path.getsize(base + '.png'),
                             webp_q=q, flashes_per_s=round(max_flash_rate(fr), 2))
        assert report[theme]['webp'] <= WEBP_MAX and report[theme]['gif'] <= GIF_MAX, (name, theme, report[theme])
    return report


def sheet_and_manifest(out):
    names = [n for n in ANIMS if os.path.exists(os.path.join(out, f'pp_{n}_light.png'))]
    cell, lab = 240, 28
    cols = 4
    rows = (len(names) + cols - 1) // cols
    sheet = Image.new('RGB', (cols * cell * 2, rows * (cell + lab)), '#FFFFFF')
    d = ImageDraw.Draw(sheet)
    try:
        font = ImageFont.truetype('arial.ttf', 15)
    except OSError:
        font = ImageFont.load_default()
    for i, nm in enumerate(names):
        r, c = divmod(i, cols)
        for k, theme in enumerate(('light', 'dark')):
            im = Image.open(os.path.join(out, f'pp_{nm}_{theme}.png')).resize((cell, cell), Image.LANCZOS)
            bg = Image.new('RGBA', (cell, cell), PAL[theme]['bg'])
            bg.alpha_composite(im)
            sheet.paste(bg.convert('RGB'), ((c * 2 + k) * cell, r * (cell + lab) + lab))
        d.text((c * 2 * cell + 8, r * (cell + lab) + 6), nm, fill='#27364C', font=font)
    sheet.save(os.path.join(out, 'contact_sheet.png'), optimize=True)
    man = []
    for nm in names:
        _, n, plays, use = ANIMS[nm]
        man.append({'name': nm, 'durationSec': round(n / FPS, 2), 'fps': FPS, 'frames': n, 'plays': plays, 'for': use,
                    'files': {t: {'webp': f'pp_{nm}_{t}.webp', 'gif': f'pp_{nm}_{t}.gif', 'png': f'pp_{nm}_{t}.png'} for t in ('light', 'dark')}})
    json.dump({'size': [480, 480], 'note': 'light = light theme (app background #FBFBF8), dark = dark theme (#0E1726). '
               'WebP and PNG are transparent; GIFs sit on the app background of their theme. The last frame is the held pose.',
               'animations': man}, open(os.path.join(out, 'manifest.json'), 'w', encoding='utf8'), indent=2, ensure_ascii=False)


if __name__ == '__main__':
    args = sys.argv[1:]
    out = OUT
    if args[:1] == ['--out']:
        out, args = args[1], args[2:]
    names = args or list(ANIMS)
    unknown = [n for n in names if n not in ANIMS]
    if unknown:
        sys.exit(f'Unknown animation: {", ".join(unknown)}. Names: {", ".join(ANIMS)}')
    os.makedirs(out, exist_ok=True)
    for nm in names:
        print(nm, json.dumps(build(out, nm)), flush=True)
    sheet_and_manifest(out)
