#!/usr/bin/env python3
"""brand.py - load and check a brand pack. Part of the Vibe Editing Kit by Eric Farewell.

A brand pack is a folder holding brand.json plus the files it names (logos, fonts, splash,
sting). The kit has no built-in look: every render reads the brand pack, and nothing renders
until the pack is complete. Run this to see exactly what is missing:

    python3 brand.py check <brand pack folder> [--for longform|reel|testimonial|all]
"""
import json, re, subprocess, sys, hashlib
from pathlib import Path

HEX = re.compile(r'^#[0-9A-Fa-f]{6}$')
COLORS = ('background', 'text', 'accent')
FONTS = ('caption', 'caption_family', 'heading', 'body')

# what each skill needs before it will render
NEEDS = {
    'reel': ('identity', 'colors', 'fonts', 'logo', 'logo_dark', 'end_card', 'titles'),
    'longform': ('identity', 'colors', 'fonts', 'logo', 'logo_dark', 'splash', 'sting', 'titles'),
    'testimonial': ('identity', 'colors', 'fonts', 'logo', 'logo_dark', 'end_card'),
}
NEEDS['all'] = tuple(dict.fromkeys(NEEDS['longform'] + NEEDS['reel'] + NEEDS['testimonial']))


def _probe(path):
    p = subprocess.run(['ffprobe', '-v', 'error', '-print_format', 'json', '-show_format', '-show_streams', str(path)],
                       capture_output=True, text=True)
    if p.returncode: return None
    d = json.loads(p.stdout)
    v = [s for s in d['streams'] if s['codec_type'] == 'video']
    a = [s for s in d['streams'] if s['codec_type'] == 'audio']
    return {'duration': float(d['format'].get('duration', 0)), 'video': bool(v), 'audio': bool(a),
            'w': v[0]['width'] if v else 0, 'h': v[0]['height'] if v else 0}


def load(folder):
    d = Path(folder).expanduser().resolve()
    f = d / 'brand.json'
    if not f.exists(): sys.exit(f'No brand.json in {d}. Copy shared/brand-pack-template and fill it in.')
    b = json.loads(f.read_text()); b['_dir'] = d
    # one palette, three names: the reel renderer still reads its older colour keys
    C = b.setdefault('colors', {})
    if all(k in C for k in COLORS):
        # older keys the reel renderer reads: cream = the light colour (caption text), ink = the dark one (outline)
        for old, new in (('cream', 'text'), ('ink', 'background'), ('teal', 'text'), ('gold', 'accent'),
                         ('gold_light', 'accent'), ('highlight', 'accent'), ('white', 'text'), ('red', 'accent')):
            C.setdefault(old, C[new])
        ec = b.setdefault('end_card', {})      # an end card defaults to the dark background with the light logo
        ec.setdefault('bg', C['background']); ec.setdefault('url_color', C['text']); ec.setdefault('heading_color', C['text'])
        if b.get('logo_dark'): ec.setdefault('logo', b['logo_dark'])
    F = b.setdefault('fonts', {})
    if 'heading' in F: F.setdefault('serif', F['heading']); F.setdefault('serif_bold', F['heading'])
    if 'body' in F: F.setdefault('sans', F['body'])
    return b


def problems(b, need):
    d, out = b['_dir'], []
    def file_ok(key, label, kinds):
        v = b.get(key) if '.' not in key else (b.get(key.split('.')[0]) or {}).get(key.split('.')[1])
        if not v: out.append(f'{label}: not set ("{key}" in brand.json)'); return None
        p = d / v
        if not p.exists(): out.append(f'{label}: file not found ({v})'); return None
        if p.suffix.lower() not in kinds: out.append(f'{label}: {p.name} should be one of {", ".join(sorted(kinds))}'); return None
        return p
    def png_alpha(p, label):
        try:
            from PIL import Image
            im = Image.open(p)
            if im.mode not in ('RGBA', 'LA') and 'transparency' not in im.info:
                out.append(f'{label}: {p.name} has no transparent background (export a PNG with transparency)')
            if im.width < 1000: out.append(f'{label}: {p.name} is only {im.width}px wide (1000px or more looks sharp)')
        except Exception as e: out.append(f'{label}: {p.name} could not be opened ({e})')
    if 'identity' in need:
        if not (b.get('name') or '').strip() or b.get('name') == 'Your Brand': out.append('Brand name: not set ("name")')
        if not (b.get('url') or '').strip() or 'yourbrand' in (b.get('url') or ''): out.append('Web address: not set ("url")')
    if 'colors' in need:
        for k in COLORS:
            if not HEX.match(str(b['colors'].get(k, ''))): out.append(f'Colour "{k}": needs a hex value like #1A1A1A')
    if 'fonts' in need:
        for k in ('caption', 'heading', 'body'):
            v = b['fonts'].get(k)
            if not v or not (d / v).exists(): out.append(f'Font "{k}": file not found ({v or "not set"}). Put the .ttf or .otf in fonts/'); continue
            try:
                from PIL import ImageFont; ImageFont.truetype(str(d / v), 40)
            except Exception: out.append(f'Font "{k}": {v} is not a usable font file')
        if not b['fonts'].get('caption_family'): out.append('Font "caption_family": the caption font\'s family name as the system shows it, e.g. "Poppins Bold"')
    if 'logo' in need:
        p = file_ok('logo', 'Logo for light backgrounds', {'.png'})
        if p: png_alpha(p, 'Logo for light backgrounds')
    if 'logo_dark' in need:
        p = file_ok('logo_dark', 'Logo for dark backgrounds (white or light version)', {'.png'})
        if p: png_alpha(p, 'Logo for dark backgrounds')
    vids = {'.mov', '.mp4', '.m4v'}
    sp = st = None
    if 'splash' in need:
        sp = file_ok('splash', 'Brand splash (3 to 8 second animated logo, with sound)', vids)
        if sp:
            i = _probe(sp)
            if not i or not i['video']: out.append(f'Brand splash: {sp.name} is not a readable video')
            elif not 3.0 <= i['duration'] <= 8.5: out.append(f'Brand splash: {sp.name} runs {i["duration"]:.1f}s (3 to 8 seconds works)')
            elif i['w'] < 1920: out.append(f'Brand splash: {sp.name} is {i["w"]}x{i["h"]} (1920x1080 or larger)')
    if 'sting' in need:
        st = file_ok('sting', 'Short sting (1.5 to 4 second logo hit, different from the splash)', vids)
        if st:
            i = _probe(st)
            if not i or not i['video']: out.append(f'Short sting: {st.name} is not a readable video')
            elif not 1.5 <= i['duration'] <= 4.5: out.append(f'Short sting: {st.name} runs {i["duration"]:.1f}s (1.5 to 4 seconds works)')
        if sp and st and hashlib.md5(sp.read_bytes()).digest() == hashlib.md5(st.read_bytes()).digest():
            out.append('Short sting: it is the same file as the splash. The two must be different clips.')
    if 'end_card' in need:
        ec = b.get('end_card') or {}
        if not ec.get('url'): out.append('End card: web address not set ("end_card.url")')
        if 'lines' not in ec: out.append('End card: "end_card.lines" not set (a list of up to three short lines, or [] for logo and address only)')
        if ec.get('logo') and not (d / ec['logo']).exists(): out.append(f'End card logo: file not found ({ec["logo"]})')
    if 'titles' in need:
        t = b.get('titles')
        if not isinstance(t, dict) or not t or any(k.startswith('Full Name') for k in t):
            out.append('Name titles: add each on-camera person and their role under "titles", e.g. {"Jordan Reyes": "Host"}')
    return out


def require(folder, need):
    b = load(folder); bad = problems(b, need)
    if bad:
        sys.exit('The brand pack is not complete yet. Nothing renders until it is:\n  - ' + '\n  - '.join(bad)
                 + f'\n\nBrand pack: {b["_dir"]}\nGuide: shared/brand-pack-template/README.md')
    return b


if __name__ == '__main__':
    if len(sys.argv) < 3 or sys.argv[1] != 'check': sys.exit(__doc__)
    need = NEEDS[sys.argv[4]] if len(sys.argv) > 4 and sys.argv[3] == '--for' else NEEDS['all']
    b = load(sys.argv[2]); bad = problems(b, need)
    if bad: print('MISSING:\n  - ' + '\n  - '.join(bad)); sys.exit(1)
    print(f'Brand pack complete: {b["name"]}')
