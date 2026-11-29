#!/usr/bin/env python3
"""titles.py - name titles (lower thirds) and the episode caption. Vibe Editing Kit by Eric Farewell.

One renderer for long-form episodes and vertical shorts, so a speaker's title looks the same
everywhere. All styling comes from the brand pack.

For a finished short:
    python3 titles.py short --brand <brand pack> --video short.mp4 --name "Jordan Reyes" [--role "Host"] [--out-dir DIR]

writes "<name> TITLED.mp4" (title and logo burned in) and "<name> overlay.mov" (transparent, for an editor).
The long-form tool imports this module; it has no long-form command of its own.
"""
import argparse, json, subprocess, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
import brand as B


def rgb(h, a=255):
    h = h.lstrip('#'); return tuple(int(h[i:i + 2], 16) for i in (0, 2, 4)) + (a,)


def lower_third(brand, name, role, w, h, out_png, logo=False):
    """transparent w x h PNG: soft scrim, accent rule, name and role. logo=True adds the lockup at the top (shorts)."""
    from PIL import Image, ImageDraw, ImageFont
    img = Image.new('RGBA', (w, h), (0, 0, 0, 0)); draw = ImageDraw.Draw(img)
    C, F, d = brand['colors'], brand['fonts'], Path(brand['_dir'])
    tall = h > w
    name_sz, role_sz = (int(h * 0.0385), int(h * 0.0208)) if tall else (int(h * 0.056), int(h * 0.034))
    f_name = ImageFont.truetype(str(d / F['heading']), name_sz); f_role = ImageFont.truetype(str(d / F['body']), role_sz)
    mx = int(w * (0.07 if tall else 0.055)); top = int(h * (0.76 if tall else 0.70)); gh = h - top
    grad = Image.new('L', (1, gh), 0)
    for y in range(gh): grad.putpixel((0, y), int(185 * ((y / max(1, gh - 1)) ** 1.4)))
    layer = Image.new('RGBA', (w, gh), (0, 0, 0, 255)); layer.putalpha(grad.resize((w, gh))); img.alpha_composite(layer, (0, top))
    rule_y = top + int(h * (0.075 if tall else 0.115)); thick = max(3, round(h * 0.0045))
    draw.rectangle([mx, rule_y, mx + int(w * (0.11 if tall else 0.06)), rule_y + thick], fill=rgb(C['accent']))
    ny = rule_y + thick + int(h * 0.008)
    draw.text((mx, ny), name, font=f_name, fill=(255, 255, 255, 255))
    box = draw.textbbox((mx, ny), name, font=f_name)
    if role: draw.text((mx, box[3] + int(h * 0.006)), role, font=f_role, fill=(255, 255, 255, 215))
    if logo:
        lg = Image.open(d / brand['logo_dark']).convert('RGBA'); tw = int(w * 0.46)
        lg = lg.resize((tw, round(lg.height * tw / lg.width)), Image.LANCZOS); lx, ly, pad = (w - tw) // 2, int(h * 0.055), int(h * 0.02)
        sc = Image.new('RGBA', (tw + pad * 2, lg.height + pad * 2), (0, 0, 0, 0))
        ImageDraw.Draw(sc).rounded_rectangle([0, 0, sc.width, sc.height], radius=pad, fill=(0, 0, 0, 90))
        img.alpha_composite(sc, (lx - pad, ly - pad)); img.alpha_composite(lg, (lx, ly))
    Path(out_png).parent.mkdir(parents=True, exist_ok=True); img.save(out_png)


def episode_caption(brand, w, h, out_png, text='ON THIS EPISODE OF'):
    """transparent PNG for the trailer: a small line of text over the real logo, bottom centre."""
    from PIL import Image, ImageDraw, ImageFont
    img = Image.new('RGBA', (w, h), (0, 0, 0, 0)); draw = ImageDraw.Draw(img); d = Path(brand['_dir'])
    f = ImageFont.truetype(str(d / brand['fonts']['heading']), int(h * 0.034))
    lg = Image.open(d / brand['logo_dark']).convert('RGBA'); tw = int(w * 0.26)
    lg = lg.resize((tw, round(lg.height * tw / lg.width)), Image.LANCZOS)
    tw_text = draw.textlength(text, font=f); gap = int(h * 0.018); th = int(h * 0.034)
    block_h = th + gap + lg.height; y0 = int(h * 0.90) - block_h; top = max(0, y0 - int(h * 0.10)); gh = h - top
    grad = Image.new('L', (1, gh), 0)
    for y in range(gh): grad.putpixel((0, y), int(170 * ((y / max(1, gh - 1)) ** 1.2)))
    layer = Image.new('RGBA', (w, gh), (0, 0, 0, 255)); layer.putalpha(grad.resize((w, gh))); img.alpha_composite(layer, (0, top))
    draw.text(((w - tw_text) / 2, y0), text, font=f, fill=(255, 255, 255, 235))
    img.alpha_composite(lg, ((w - tw) // 2, y0 + th + gap))
    Path(out_png).parent.mkdir(parents=True, exist_ok=True); img.save(out_png)


def overlay_mov(png, out_mov, fps_frac, secs, fade=0.4):
    """a transparent ProRes 4444 clip of the PNG, fading in and out, for an editor's upper track"""
    subprocess.run(['ffmpeg', '-v', 'error', '-y', '-loop', '1', '-framerate', fps_frac, '-i', str(png), '-t', f'{secs:.3f}',
                    '-vf', f'fade=t=in:st=0:d={fade}:alpha=1,fade=t=out:st={secs - fade:.3f}:d={fade}:alpha=1',
                    '-c:v', 'prores_ks', '-profile:v', '4444', '-pix_fmt', 'yuva444p10le', str(out_mov)], check=True)


def burn(video, png, out, start=0.8, secs=4.8, fade=0.4, crf=18):
    """burn one overlay PNG into a finished video (re-encodes the picture, copies the sound)"""
    vf = (f"[1:v]format=rgba,fade=t=in:st={start}:d={fade}:alpha=1,fade=t=out:st={start + secs - fade:.3f}:d={fade}:alpha=1[t];"
          f"[0:v][t]overlay=0:0:eof_action=pass,format=yuv420p[v]")
    subprocess.run(['ffmpeg', '-v', 'error', '-y', '-i', str(video), '-loop', '1', '-t', f'{start + secs + 0.5:.3f}', '-i', str(png),
                    '-filter_complex', vf, '-map', '[v]', '-map', '0:a?', '-c:v', 'libx264', '-preset', 'fast', '-crf', str(crf),
                    '-c:a', 'copy', '-movflags', '+faststart', str(out)], check=True)


def _probe(video):
    p = subprocess.run(['ffprobe', '-v', 'error', '-select_streams', 'v:0', '-show_entries', 'stream=width,height,avg_frame_rate',
                        '-of', 'json', str(video)], capture_output=True, text=True, check=True)
    s = json.loads(p.stdout)['streams'][0]; return s['width'], s['height'], s['avg_frame_rate']


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest='cmd', required=True)
    s = sub.add_parser('short'); s.add_argument('--brand', required=True); s.add_argument('--video', required=True)
    s.add_argument('--name', required=True); s.add_argument('--role'); s.add_argument('--out-dir')
    s.add_argument('--start', type=float, default=0.8); s.add_argument('--secs', type=float, default=4.8)
    s.add_argument('--no-logo', action='store_true')
    a = ap.parse_args()
    b = B.require(a.brand, ('identity', 'colors', 'fonts', 'logo_dark', 'titles'))
    role = a.role if a.role is not None else b['titles'].get(a.name)
    if role is None: sys.exit(f'No role for "{a.name}". Add them under "titles" in brand.json, or pass --role.')
    video = Path(a.video); out_dir = Path(a.out_dir) if a.out_dir else video.parent; out_dir.mkdir(parents=True, exist_ok=True)
    w, h, fps = _probe(video); png = out_dir / f'{video.stem} overlay.png'
    lower_third(b, a.name, role, w, h, png, logo=not a.no_logo)
    overlay_mov(png, out_dir / f'{video.stem} overlay.mov', fps, a.secs)
    out = out_dir / f'{video.stem} TITLED.mp4'; burn(video, png, out, a.start, a.secs)
    print(f'DONE title: {out.name} ({a.name}, {role})')


if __name__ == '__main__':
    main()
