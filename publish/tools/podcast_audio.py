#!/usr/bin/env python3
"""podcast_audio.py - turn a finished episode into a podcast-ready MP3. Part of Vibe Video by Eric Farewell.

    python3 podcast_audio.py master --source final.mp4 --out "My Show - Ep 3 - The Title.mp3" \\
        --title "The Title" --show "My Show" --artist "My Brand" --episode 3 --art cover.jpg
    python3 podcast_audio.py check "My Show - Ep 3 - The Title.mp3"

master pulls the sound from the finished video (no re-edit), levels it for podcast apps
(-16 LUFS integrated, true peak no higher than -1 dBFS), writes a 44.1 kHz stereo MP3 at 192 kbps
with the show art and tags inside, then measures the result and refuses to call it done if it missed.
check measures any audio file the same way.
"""
import argparse, re, subprocess, sys
from pathlib import Path


def measure(path):
    """integrated loudness (LUFS) and true peak (dBFS) of a file, read from ffmpeg's EBU R128 meter"""
    p = subprocess.run(['ffmpeg', '-hide_banner', '-nostats', '-i', str(path), '-vn', '-af', 'ebur128=peak=true', '-f', 'null', '-'],
                       capture_output=True, text=True)
    tail = p.stderr[p.stderr.rfind('Summary:'):] if 'Summary:' in p.stderr else ''
    i = re.search(r'I:\s*(-?[\d.]+) LUFS', tail); pk = re.search(r'Peak:\s*(-?[\d.]+|-inf) dBFS', tail)
    if not i: sys.exit(f'Could not measure {path}. Is it an audio or video file with sound?\n{p.stderr[-400:]}')
    return float(i.group(1)), (float(pk.group(1)) if pk and pk.group(1) != '-inf' else -99.0)


def duration(path):
    p = subprocess.run(['ffprobe', '-v', 'error', '-show_entries', 'format=duration', '-of', 'csv=p=0', str(path)], capture_output=True, text=True)
    return float(p.stdout.strip() or 0)


def check_art(art):
    try:
        from PIL import Image
    except ImportError:
        return
    im = Image.open(art)
    if im.width != im.height: sys.exit(f'Show art must be square. {art.name} is {im.width}x{im.height}.')
    if not 1400 <= im.width <= 3000: sys.exit(f'Show art must be between 1400 and 3000 pixels square. {art.name} is {im.width}.')


def cmd_master(a):
    src, out = Path(a.source), Path(a.out)
    if not src.exists(): sys.exit(f'not found: {src}')
    if out.suffix.lower() != '.mp3': sys.exit('--out must end in .mp3')
    art = Path(a.art) if a.art else None
    if art:
        if not art.exists(): sys.exit(f'show art not found: {art}')
        check_art(art)
    i0, p0 = measure(src); gain = a.target - i0
    print(f'source: {i0:.1f} LUFS, true peak {p0:.1f} dBFS, {duration(src) / 60:.1f} min')
    limit = 10 ** ((a.peak - 0.3) / 20)          # leave a little room: MP3 encoding can raise peaks slightly
    af = f'volume={gain:.2f}dB,alimiter=limit={limit:.4f}:level=0:attack=5:release=50'
    cmd = ['ffmpeg', '-hide_banner', '-v', 'error', '-y', '-i', str(src)]
    if art: cmd += ['-i', str(art)]
    cmd += ['-map', '0:a:0', '-af', af, '-ar', '44100', '-ac', '2', '-c:a', 'libmp3lame', '-b:a', '192k']
    if art: cmd += ['-map', '1:v:0', '-c:v', 'mjpeg', '-disposition:v', 'attached_pic', '-metadata:s:v', 'title=Album cover', '-metadata:s:v', 'comment=Cover (front)']
    tags = {'title': a.title, 'artist': a.artist or a.show, 'album': a.show, 'album_artist': a.artist or a.show, 'genre': 'Podcast'}
    if a.episode: tags['track'] = str(a.episode)
    for k, v in tags.items():
        if v: cmd += ['-metadata', f'{k}={v}']
    out.parent.mkdir(parents=True, exist_ok=True)
    subprocess.run(cmd + ['-id3v2_version', '3', str(out)], check=True)
    i1, p1 = measure(out); d0, d1 = duration(src), duration(out)
    print(f'result: {i1:.1f} LUFS, true peak {p1:.1f} dBFS, {d1 / 60:.1f} min, {out.stat().st_size / 1e6:.1f} MB -> {out.name}')
    bad = []
    if abs(i1 - a.target) > 1.0: bad.append(f'loudness is {i1:.1f} LUFS, target {a.target}')
    if p1 > a.peak + 0.1: bad.append(f'true peak is {p1:.1f} dBFS, limit {a.peak}')
    if abs(d1 - d0) > 1.0: bad.append(f'length changed from {d0:.1f}s to {d1:.1f}s')
    if bad: sys.exit('NOT READY: ' + '; '.join(bad))
    print('DONE: ready to upload')


def cmd_check(a):
    i, p = measure(a.file); print(f'{Path(a.file).name}: {i:.1f} LUFS, true peak {p:.1f} dBFS, {duration(a.file) / 60:.1f} min')
    print('within podcast range' if abs(i + 16) <= 1.0 and p <= -0.9 else 'outside the podcast target of -16 LUFS and -1 dBFS true peak')


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest='cmd', required=True)
    m = sub.add_parser('master'); m.add_argument('--source', required=True); m.add_argument('--out', required=True)
    m.add_argument('--title', required=True); m.add_argument('--show', required=True); m.add_argument('--artist'); m.add_argument('--episode', type=int)
    m.add_argument('--art'); m.add_argument('--target', type=float, default=-16.0); m.add_argument('--peak', type=float, default=-1.0)
    c = sub.add_parser('check'); c.add_argument('file')
    a = ap.parse_args(); (cmd_master if a.cmd == 'master' else cmd_check)(a)


if __name__ == '__main__':
    main()
