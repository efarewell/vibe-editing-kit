#!/usr/bin/env python3
"""render_all.py - testimonial renderer. Part of the Vibe Editing Kit by Eric Farewell.

Renders each cut (long, short, extended; horizontal and vertical) from edl_{name}.json + srcmeta.json.
Copy it to the project root, where the interview file and footage live, and run it from there.
Needs KIT_DIR and BRAND in the environment; PROJECT names the output files."""
import json, re, subprocess, sys, os, time
from pathlib import Path

ROOT = Path(__file__).resolve().parent
FPS_NUM, FPS_DEN = 24000, 1001
FPS = FPS_NUM / FPS_DEN

RENDER_DIR = ROOT / "_edit" / "render"
SHOTS_DIR = RENDER_DIR / "shots"
OUT_DIR = RENDER_DIR / "out"
ASS_DIR = RENDER_DIR / "ass"
CARD_DIR = RENDER_DIR / "cards"
for d in (SHOTS_DIR, OUT_DIR, ASS_DIR, CARD_DIR):
    d.mkdir(parents=True, exist_ok=True)

DEADLINE = float(os.environ.get("RENDER_DEADLINE_TS", "0")) or None

class OutOfTime(Exception):
    pass

def check_deadline():
    if DEADLINE and time.time() > DEADLINE:
        raise OutOfTime()

LOG = RENDER_DIR / "render.log"
def log(msg):
    line = f"[{time.strftime('%H:%M:%S')}] {msg}"
    print(line, flush=True)
    with open(LOG, "a") as f:
        f.write(line + "\n")

SRCMETA = json.load(open(ROOT / "srcmeta.json"))
# the brand pack decides the whole look: logo, fonts, accent colour, web address, emphasis words
KIT_DIR = os.environ.get("KIT_DIR") or sys.exit("Set KIT_DIR to the vibe-editing-kit folder")
sys.path.insert(0, str(Path(KIT_DIR) / "shared" / "tools"))
import brand as _brand
BRAND = _brand.require(os.environ.get("BRAND") or sys.exit("Set BRAND to your brand pack folder"), _brand.NEEDS["testimonial"])
BRAND_DIR = BRAND["_dir"]
LOGO_WHITE = BRAND_DIR / BRAND["logo_dark"]
FONT_BOLD = BRAND_DIR / BRAND["fonts"]["heading"]
FONT_MED = BRAND_DIR / BRAND["fonts"]["body"]
BRAND_RED = tuple(int(BRAND["colors"]["accent"][i:i + 2], 16) for i in (1, 3, 5))   # the accent colour (emphasis word, call to action)
CAPTION_FAMILY = BRAND["fonts"]["caption_family"]
FONTS_OPT = ":fontsdir='" + str(BRAND_DIR / "fonts").replace("\\", "\\\\").replace(":", "\\:") + "'"
PROJECT = re.sub(r"[^A-Za-z0-9_-]", "", os.environ.get("PROJECT") or ROOT.name.title().replace(" ", "")) or "Video"

MUSIC = ROOT / os.environ.get("MUSIC", "_edit/audio/music.wav")
TESTIMONIALS = ROOT / os.environ.get("TESTIMONIALS", "TESTIMONIALS.mp4")

EMPHASIS = {w.lower() for w in BRAND.get("emphasis", [])}   # words worth the accent colour in a caption; set them in brand.json
STOP = {"a","an","the","to","of","in","on","and","but","that","this","is","it","i","you","we",
        "they","be","are","was","were","so","like","just","if","can","not","do","did","my","me",
        "for","with","as","at","or","have","has","had","will","would","could","should","who","how",
        "your","our","their"}

def crop_params(sw, sh, cx, cy, zoom, target_ar):
    src_ar = sw / sh
    if src_ar >= target_ar:
        ch = sh
        cw = sh * target_ar
    else:
        cw = sw
        ch = sw / target_ar
    cw /= zoom
    ch /= zoom
    cw = min(cw, sw)
    ch = min(ch, sh)
    x = cx * sw - cw / 2
    y = cy * sh - ch / 2
    x = max(0, min(x, sw - cw))
    y = max(0, min(y, sh - ch))
    return int(cw), int(ch), int(x), int(y)

def _frame_count(path):
    r = subprocess.run(["ffprobe", "-v", "error", "-count_frames", "-select_streams", "v:0",
                         "-show_entries", "stream=nb_read_frames", "-of", "csv=p=0", str(path)],
                        capture_output=True, text=True, errors="replace")
    s = r.stdout.strip()
    return int(s) if s.isdigit() else -1

# Looks that make iPhone footage sit with the main camera: deeper blacks, camera-matched contrast
# (highlights stretched back out after the HDR tonemap), a touch less saturation. Measured against the
# testimonial camera: iPhone p5/p50/p95 luma 46/154/214 vs camera 28/116/232.
GRADES = {
    "iph1": {"curve": [(0, 0), (0.08, 0.045), (0.18, 0.115), (0.42, 0.35), (0.60, 0.555),
                       (0.75, 0.735), (0.84, 0.865), (0.92, 0.95), (1, 1)], "sat": 0.9},
    # iph2: same curve, colour pulled closer to the camera's muted look (iPhone chroma ran ~1.8x the camera's)
    "iph2": {"curve": [(0, 0), (0.08, 0.045), (0.18, 0.115), (0.42, 0.35), (0.60, 0.555),
                       (0.75, 0.735), (0.84, 0.865), (0.92, 0.95), (1, 1)], "sat": 0.78},
    # Keep colour vivid everywhere, like the place actually looked. iPhone keeps the
    # black/contrast fix at full colour; the main camera (interviews + camera b-roll) is brought UP to it.
    "iph3": {"curve": [(0, 0), (0.08, 0.045), (0.18, 0.115), (0.42, 0.35), (0.60, 0.555),
                       (0.75, 0.735), (0.84, 0.865), (0.92, 0.95), (1, 1)], "sat": 1.0},
    "cam1": {"vibrance": 0.5, "sat": 1.15, "contrast": 1.03},
    # cam1 read too vibrant and too green. Half the boost, and a pinker undertone (less green in shadows/mids).
    "cam2": {"vibrance": 0.25, "sat": 1.07, "contrast": 1.03, "balance": "gs=-0.03:gm=-0.04:rm=0.015:bm=0.01"},
}

def grade_filter(name):
    g = GRADES[name]
    out = []
    if g.get("curve"):
        out.append("curves=all='" + " ".join(f"{a:g}/{b:g}" for a, b in g["curve"]) + "'")
    if g.get("vibrance"):
        out.append(f"vibrance=intensity={g['vibrance']}")
    eq = []
    if g.get("sat", 1.0) != 1.0: eq.append(f"saturation={g['sat']}")
    if g.get("contrast", 1.0) != 1.0: eq.append(f"contrast={g['contrast']}")
    if eq: out.append("eq=" + ":".join(eq))
    if g.get("balance"): out.append(f"colorbalance={g['balance']}")
    return ",".join(out) if out else "null"

def grade_image(im, name):
    """Same grade for stills (PIL RGB image)."""
    import numpy as np
    from PIL import Image
    g = GRADES[name]
    xs, ys = zip(*(g.get("curve") or [(0, 0), (1, 1)]))
    lut = np.clip(np.interp(np.arange(256) / 255.0, xs, ys) * 255.0 + 0.5, 0, 255).astype(np.uint8)
    a = lut[np.asarray(im.convert("RGB"))].astype(np.float32)
    y = (0.2126 * a[..., 0] + 0.7152 * a[..., 1] + 0.0722 * a[..., 2])[..., None]
    a = np.clip(y + (a - y) * g.get("sat", 1.0), 0, 255).astype(np.uint8)
    return Image.fromarray(a)

def render_still(shot, out_tmp, target_w, target_h):
    """Still photo with a slow, sub-pixel-smooth push-in (PIL float crop boxes piped to x264)."""
    from PIL import Image
    im = Image.open(ROOT / shot["src"]).convert("RGB")
    ar = target_w / target_h
    sw, sh = im.size
    cw, ch = (sh * ar, sh) if sw / sh >= ar else (sw, sw / ar)
    x0 = min(max(shot.get("cx", .5) * sw - cw / 2, 0), sw - cw)
    y0 = min(max(shot.get("cy", .5) * sh - ch / 2, 0), sh - ch)
    # work from a 2x-output master so each frame is a cheap float-box resample
    mw, mh = target_w * 2, target_h * 2
    master = im.resize((mw, mh), Image.LANCZOS, box=(x0, y0, x0 + cw, y0 + ch))
    if shot.get("fit"):
        # show the whole photo: fitted to the frame width over a soft, darkened, blurred fill of itself,
        # placed in the upper part of the frame so the end card sits below it
        from PIL import ImageFilter, ImageEnhance
        fill = ImageEnhance.Brightness(master.filter(ImageFilter.GaussianBlur(mw // 30))).enhance(0.55)
        fh = int(round(mw * sh / sw))
        fg = im.resize((mw, fh), Image.LANCZOS)
        fy = int(mh * 0.37 - fh / 2)
        fill.paste(fg, (0, max(0, fy)))
        master = fill
    if shot.get("grade"):
        master = grade_image(master, shot["grade"])
    n = shot["frames"]; push = shot.get("push", 0.04)
    cmd = ["ffmpeg", "-y", "-nostdin", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24",
           "-s", f"{target_w}x{target_h}", "-framerate", f"{FPS_NUM}/{FPS_DEN}", "-i", "-",
           "-frames:v", str(n), "-c:v", "libx264", "-preset", "veryfast", "-crf", "16", "-pix_fmt", "yuv420p",
           str(out_tmp)]
    p = subprocess.Popen(cmd, stdin=subprocess.PIPE)
    for i in range(n):
        z = 1.0 + push * (i / max(1, n - 1))
        bw, bh = mw / z, mh / z
        bx, by = (mw - bw) / 2, (mh - bh) / 2
        fr = master.resize((target_w, target_h), Image.BICUBIC, box=(bx, by, bx + bw, by + bh))
        p.stdin.write(fr.tobytes())
    p.stdin.close(); p.wait()

def render_shot(shot, idx, target_w, target_h, tmp_dir):
    out = tmp_dir / f"{idx:04d}.mp4"
    frames = shot["frames"]
    if out.exists() and out.stat().st_size > 0:
        if _frame_count(out) == frames:
            return out
        log(f"  shot {idx} ({shot.get('tag')}) cached file bad/mismatched, re-rendering")
    if shot.get("kind") == "still":
        out_tmp = tmp_dir / f".{idx:04d}.tmp.mp4"
        render_still(shot, out_tmp, target_w, target_h)
        got = _frame_count(out_tmp)
        if got != frames:
            raise RuntimeError(f"still shot {idx} frame mismatch: wanted {frames}, got {got}")
        os.replace(out_tmp, out)
        return out
    src = shot["src"]
    meta = SRCMETA[src]
    sw, sh, hdr, avail = meta["w"], meta["h"], meta["hdr"], meta["dur"]
    cx, cy = shot.get("cx", 0.5), shot.get("cy", 0.5)
    zoom = shot.get("zoom", 1.0)
    cw, ch, cx0, cy0 = crop_params(sw, sh, cx, cy, zoom, target_w / target_h)
    speed = shot.get("speed", 1.0)
    ss = shot["ss"]
    # 'frames' (from the EDL's frame-snapping pass) is authoritative; a shot that absorbed
    # a tiny adjacent sliver has a stale 'dur' that no longer matches it.
    dur = frames / FPS
    src_dur = dur * speed
    avail_from_ss = max(0.0, avail - ss)
    shortage = src_dur > avail_from_ss and avail_from_ss > 0.05
    if shortage:
        # The sliver-absorption pass sometimes extends a shot's needed duration past
        # what the source clip actually has left at this ss. Rather than fail, stretch
        # (slow down) the clip just enough to cover the output duration from the
        # footage that's actually available. Stretch a touch further than the bare
        # minimum (97%) since probed container duration can slightly overstate the
        # actually-decodable frame count.
        new_speed = (avail_from_ss / dur) * 0.97
        log(f"  shot {idx} ({shot.get('tag')}) short on source ({avail_from_ss:.3f}s avail "
            f"vs {src_dur:.3f}s needed at speed={speed}); adjusting speed {speed:.4f} -> {new_speed:.4f}")
        speed = new_speed
        src_dur = avail_from_ss
    pad = 0.3 if shortage else min(0.2, max(0.0, avail - ss - src_dur))
    req_dur = src_dur + pad

    filters = [f"crop={cw}:{ch}:{cx0}:{cy0}"]
    # retime and drop to the output rate first, so the costly per-frame colour work only touches kept frames
    if abs(speed - 1.0) > 1e-6:
        filters.append(f"setpts={1.0/speed:.6f}*PTS")
    filters.append(f"fps={FPS_NUM}/{FPS_DEN}")
    if hdr:
        filters.append("zscale=t=linear:npl=100,format=gbrpf32le,zscale=p=bt709,"
                        "tonemap=hable:desat=0,zscale=t=bt709:m=bt709:r=tv,format=yuv420p")
    if shot.get("grade"):
        filters.append(grade_filter(shot["grade"]))
    if shot.get("fade_in"):
        filters.append(f"fade=t=in:st=0:d={shot['fade_in']:.3f}")   # slow fade up from black (the opening)
    filters.append(f"scale={target_w}:{target_h}:flags=lanczos")
    trf = None
    if shot.get("stab"):
        # two-pass stabilization: measure camera motion, then smooth it (auto-zoom hides the edges)
        import tempfile
        trf = tempfile.mktemp(suffix=".trf", dir="/tmp")
        filters.append("format=yuv420p")   # vidstab needs planar YUV; colour grading leaves RGB
        detect = ",".join(filters + [f"vidstabdetect=shakiness=6:accuracy=15:stepsize=6:result={trf}"])
        r = subprocess.run(["ffmpeg", "-y", "-nostdin", "-loglevel", "error", "-ss", f"{ss:.3f}", "-t", f"{req_dur:.3f}",
                            "-i", str(ROOT / src), "-vf", detect, "-an", "-frames:v", str(frames), "-f", "null", "-"],
                           capture_output=True, text=True, errors="replace")
        if r.returncode != 0:
            raise RuntimeError(f"shot {idx} stabilize pass 1 failed:\n{r.stderr[-1500:]}")
        filters.append(f"vidstabtransform=input={trf}:smoothing=24:optzoom=1:interpol=bicubic,unsharp=5:5:0.5:5:5:0.0")
    filters.append("format=yuv420p")
    vf = ",".join(filters)

    out_tmp = tmp_dir / f".{idx:04d}.tmp.mp4"
    cmd = ["ffmpeg", "-y", "-nostdin", "-loglevel", "error",
           "-ss", f"{ss:.3f}", "-t", f"{req_dur:.3f}", "-i", str(ROOT / src),
           "-vf", vf, "-an",
           "-frames:v", str(frames),
           "-c:v", "libx264", "-preset", "veryfast", "-crf", "16", "-pix_fmt", "yuv420p",
           str(out_tmp)]
    r = subprocess.run(cmd, capture_output=True, text=True, errors="replace")
    if r.returncode != 0 or not out_tmp.exists():
        raise RuntimeError(f"shot {idx} ({src} tag={shot.get('tag')}) failed:\n{r.stderr[-2000:]}")
    got = _frame_count(out_tmp)
    if got != frames:
        raise RuntimeError(f"shot {idx} ({src} tag={shot.get('tag')}) frame mismatch: "
                            f"wanted {frames}, got {got} (ss={ss} req_dur={req_dur:.3f} avail={avail:.3f})")
    os.replace(out_tmp, out)
    return out

def render_cut_video(edl, orient, cutname, target_w, target_h):
    tmp_dir = SHOTS_DIR / f"{cutname}_{orient}"
    tmp_dir.mkdir(parents=True, exist_ok=True)
    shots = edl[orient]
    log(f"{cutname}/{orient}: rendering {len(shots)} shots")
    paths = []
    for i, sh in enumerate(shots):
        check_deadline()
        p = render_shot(sh, i, target_w, target_h, tmp_dir)
        paths.append(p)
        if (i + 1) % 10 == 0:
            log(f"{cutname}/{orient}: {i+1}/{len(shots)} shots done")
    silent = RENDER_DIR / f"{cutname}_{orient}_silent.mp4"
    if silent.exists() and silent.stat().st_size > 100_000:
        log(f"{cutname}/{orient}: silent concat already exists, skipping")
        return silent
    listfile = tmp_dir / "list.txt"
    with open(listfile, "w") as f:
        for p in paths:
            f.write(f"file '{p}'\n")
    cmd = ["ffmpeg", "-y", "-nostdin", "-loglevel", "error", "-f", "concat", "-safe", "0",
           "-i", str(listfile), "-c", "copy", str(silent)]
    r = subprocess.run(cmd, capture_output=True, text=True, errors="replace")
    if r.returncode != 0:
        raise RuntimeError(f"concat failed for {cutname}/{orient}:\n{r.stderr[-2000:]}")
    log(f"{cutname}/{orient}: concat -> {silent.name}")
    return silent

def ass_color(rgb):
    r, g, b = rgb
    return f"&H00{b:02X}{g:02X}{r:02X}"

PUNCT = ".,!?'’:;—-"

def pick_emphasis(words):
    for w, _ in words:
        if w.strip(PUNCT).lower() in EMPHASIS:
            return w
    best, bw = None, -1
    for w, _ in words:
        cw = w.strip(PUNCT)
        if cw.lower() in STOP:
            continue
        if len(cw) > bw:
            best, bw = w, len(cw)
    return best or (words[0][0] if words else None)

def chunk_words(words, size=3):
    out = []
    i = 0
    while i < len(words):
        out.append(words[i:i + size])
        i += size
    return out

def build_ass(edl, target_w, target_h, orient, out_path):
    fontsize = 72 if orient == "h" else 62
    marginv = 170 if orient == "h" else 320
    outline = 4 if orient == "h" else 3.5
    header = f"""[Script Info]
ScriptType: v4.00+
PlayResX: {target_w}
PlayResY: {target_h}
WrapStyle: 2
ScaledBorderAndShadow: yes

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: Base,{CAPTION_FAMILY},{fontsize},&H00FFFFFF,&H000000FF,&H00000000,&H00000000,-1,0,0,0,100,100,0,0,1,{outline},1,2,60,60,{marginv},1

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
"""
    def t2ass(t):
        if t < 0:
            t = 0
        h = int(t // 3600)
        m = int((t % 3600) // 60)
        s = t % 60
        return f"{h:d}:{m:02d}:{s:05.2f}"

    events = []
    for seg in edl["subs"]:
        words = seg["words"]
        if not words:
            continue
        seg_end = seg["t0"] + seg["dur"]
        chunks = chunk_words(words, 3)
        for ci, chunk in enumerate(chunks):
            start = chunk[0][1]
            if ci + 1 < len(chunks):
                end = chunks[ci + 1][0][1]
            else:
                end = min(seg_end, chunk[-1][1] + 0.9)
            if end <= start:
                end = start + 0.3
            emph = pick_emphasis(chunk)
            parts = []
            for w, _ in chunk:
                clean = w.strip(PUNCT).upper()
                if not clean:
                    continue
                color = ass_color(BRAND_RED) if w == emph else ass_color((255, 255, 255))
                parts.append("{\\c" + color + "&}" + clean)
            text = " ".join(parts)
            events.append(f"Dialogue: 0,{t2ass(start)},{t2ass(end)},Base,,0,0,0,,{text}")
    with open(out_path, "w") as f:
        f.write(header)
        f.write("\n".join(events) + "\n")
    return out_path

def build_endcard(target_w, target_h, out_path, cta=None):
    from PIL import Image, ImageDraw, ImageFont
    img = Image.new("RGBA", (target_w, target_h), (0, 0, 0, 0))
    # vertical gradient, darkest at the very bottom, feathering up
    grad = Image.new("L", (1, target_h), 0)
    for y in range(target_h):
        frac = y / target_h
        # start darkening around 55% down
        a = 0
        if frac > 0.45:
            a = int(255 * min(1.0, (frac - 0.45) / 0.35) * 0.72)
        grad.putpixel((0, y), a)
    grad = grad.resize((target_w, target_h))
    black = Image.new("RGBA", (target_w, target_h), (0, 0, 0, 255))
    img = Image.composite(black, img, grad)

    logo = Image.open(LOGO_WHITE).convert("RGBA")
    max_logo_w = int(target_w * 0.5)
    scale = max_logo_w / logo.width
    logo = logo.resize((max_logo_w, int(logo.height * scale)), Image.LANCZOS)
    lx = (target_w - logo.width) // 2
    ly = int(target_h * 0.68) - logo.height // 2
    img.alpha_composite(logo, (lx, ly))

    draw = ImageDraw.Draw(img)
    font = ImageFont.truetype(str(FONT_MED), 38 if target_w >= target_h else 34)
    text = BRAND["url"].upper()
    bbox = draw.textbbox((0, 0), text, font=font)
    tw = bbox[2] - bbox[0]
    tx = (target_w - tw) // 2
    ty = ly + logo.height + 28
    draw.text((tx, ty), text, font=font, fill=(255, 255, 255, 255))

    if cta:   # call to action (e.g. "APPLY NOW"): brand-red pill above the logo
        cfont = ImageFont.truetype(str(FONT_BOLD), 46 if target_w >= target_h else 56)
        cb = draw.textbbox((0, 0), cta, font=cfont)
        cw, chh = cb[2] - cb[0], cb[3] - cb[1]
        px, py = 44, 22
        bw, bh = cw + 2 * px, chh + 2 * py
        bx = (target_w - bw) // 2
        by = ty + (bbox[3] - bbox[1]) + (30 if target_w >= target_h else 44)   # under the web address: dark band, no faces
        draw.rounded_rectangle((bx, by, bx + bw, by + bh), radius=bh // 2, fill=BRAND_RED + (255,))
        draw.text((bx + px - cb[0], by + py - cb[1]), cta, font=cfont, fill=(255, 255, 255, 255))

    img.save(out_path)
    return out_path

def finalize_video(silent_path, edl, orient, target_w, target_h, cutname, out_path):
    out_silent_check = RENDER_DIR / f"{cutname}_{orient}_capped.mp4"
    if out_silent_check.exists() and out_silent_check.stat().st_size > 100_000:
        log(f"{cutname}/{orient}: captioned video already exists, skipping")
        return out_silent_check
    ass_path = build_ass(edl, target_w, target_h, orient, ASS_DIR / f"{cutname}_{orient}.ass")
    card_path = build_endcard(target_w, target_h, CARD_DIR / f"endcard_{orient}.png")
    endcard_t = edl["endcard"]
    total = edl["total"]

    ass_esc = str(ass_path).replace("\\", "\\\\").replace(":", "\\:")
    filter_complex = (
        f"[0:v]ass='{ass_esc}'{FONTS_OPT}[capped];"
        f"[1:v]format=yuva420p,fade=t=in:st={endcard_t:.3f}:d=1.0:alpha=1[ov];"
        f"[capped][ov]overlay=0:0:format=auto[vout]"
    )
    out_silent = RENDER_DIR / f"{cutname}_{orient}_capped.mp4"
    cmd = ["ffmpeg", "-y", "-nostdin", "-loglevel", "error",
           "-i", str(silent_path),
           "-loop", "1", "-t", f"{total:.3f}", "-i", str(card_path),
           "-filter_complex", filter_complex,
           "-map", "[vout]",
           "-c:v", "libx264", "-preset", "veryfast", "-crf", "18", "-pix_fmt", "yuv420p",
           str(out_silent)]
    r = subprocess.run(cmd, capture_output=True, text=True, errors="replace")
    if r.returncode != 0:
        raise RuntimeError(f"caption/endcard pass failed for {cutname}/{orient}:\n{r.stderr[-3000:]}")
    log(f"{cutname}/{orient}: captions + end card baked")
    return out_silent

def build_audio(edl, cutname, music_offset, out_wav, force=False):
    if not force and out_wav.exists() and out_wav.stat().st_size > 100_000:
        log(f"{cutname}: audio already built, skipping")
        return out_wav
    total = edl["total"]
    voice = edl["voice"]
    parts = []
    labels = []
    for i, v in enumerate(voice):
        a_in, a_out, t = v["src_in"], v["src_out"], v["t"]
        tempo = float(v.get("tempo", 1.0))
        ln = (a_out - a_in) / tempo
        # a sped-up piece (to match pace across a splice) is stretched pitch-preserving
        tf = f"atempo={tempo:.4f}," if abs(tempo - 1.0) > 1e-6 else ""
        # short fades on every piece edge so internal cuts (stumbles, throat clears) never click
        parts.append(f"[0:a]atrim=start={a_in:.3f}:end={a_out:.3f},asetpts=PTS-STARTPTS,{tf}"
                      f"afade=t=in:st=0:d=0.012,afade=t=out:st={max(0, ln - 0.04):.3f}:d=0.04,"
                      f"adelay={int(round(t*1000))}|{int(round(t*1000))}[v{i}]")
        labels.append(f"[v{i}]")
    mix = f"{''.join(labels)}amix=inputs={len(labels)}:duration=longest:normalize=0,"
    mix += "highpass=f=80,afftdn=nr=6:nf=-55,"          # gentle voice isolation: rumble + hiss only
    mix += f"apad=whole_dur={total:.3f},atrim=0:{total:.3f}[voice]"
    filter_complex = ";".join(parts + [mix])
    voice_wav = RENDER_DIR / f"{cutname}_voice.wav"
    cmd = ["ffmpeg", "-y", "-nostdin", "-loglevel", "error", "-i", str(TESTIMONIALS),
           "-filter_complex", filter_complex, "-map", "[voice]",
           "-ar", "48000", "-ac", "2", str(voice_wav)]
    r = subprocess.run(cmd, capture_output=True, text=True, errors="replace")
    if r.returncode != 0:
        raise RuntimeError(f"voice build failed for {cutname}:\n{r.stderr[-2000:]}")

    music_cut = RENDER_DIR / f"{cutname}_music.wav"
    fade_out_start = max(0.0, total - 2.5)
    cmd = ["ffmpeg", "-y", "-nostdin", "-loglevel", "error",
           "-ss", f"{music_offset:.3f}", "-i", str(ROOT / edl["music"]) if edl.get("music") else str(MUSIC), "-t", f"{total:.3f}",
           "-af", f"afade=t=in:st=0:d=1.2,afade=t=out:st={fade_out_start:.3f}:d=2.5",
           "-ar", "48000", "-ac", "2", str(music_cut)]
    r = subprocess.run(cmd, capture_output=True, text=True, errors="replace")
    if r.returncode != 0:
        raise RuntimeError(f"music cut failed for {cutname}:\n{r.stderr[-2000:]}")

    # ambience (a scene's own sound, e.g. the kitchen laughter) joins the music bed, so it ducks under voices too
    amb = edl.get("amb", [])
    inputs = ["-i", str(music_cut), "-i", str(voice_wav)]
    amb_parts, amb_labels = [], []
    for k, a in enumerate(amb):
        inputs += ["-i", str(ROOT / a["src"])]
        fade = a.get("fade", 0.4); d = a["dur"]
        amb_parts.append(f"[{k+2}:a]atrim=start={a['ss']:.3f}:end={a['ss']+d:.3f},asetpts=PTS-STARTPTS,"
                         f"aresample=48000,aformat=channel_layouts=stereo,volume={a['gain_db']}dB,"
                         f"alimiter=limit=0.5:attack=2:release=60:level=0,"
                         f"afade=t=in:st=0:d={fade},afade=t=out:st={max(0, d-fade):.3f}:d={fade},"
                         f"adelay={int(round(a['t']*1000))}|{int(round(a['t']*1000))}[amb{k}]")
        amb_labels.append(f"[amb{k}]")
    bed = "[0:a]"
    if amb_labels:
        amb_parts.append(f"[0:a]{''.join(amb_labels)}amix=inputs={1+len(amb_labels)}:duration=first:normalize=0[bed]")
        bed = "[bed]"
    FMT = "aformat=sample_fmts=fltp:sample_rates=48000:channel_layouts=stereo"
    filter_complex = ";".join(amb_parts + [
        f"{bed}{FMT}[bedf]",
        f"[1:a]{FMT},asplit=2[vkey][vout]",
        f"[bedf][vkey]sidechaincompress=threshold=0.05:ratio=10:attack=25:release=450:makeup=1[duck]",
        "[duck][vout]amix=inputs=2:duration=first:weights='1 1.6',loudnorm=I=-14:TP=-1.5:LRA=11[aout]",
    ])
    cmd = ["ffmpeg", "-y", "-nostdin", "-loglevel", "error"] + inputs + [
           "-filter_complex", filter_complex, "-map", "[aout]",
           "-t", f"{total:.3f}", "-ar", "48000", "-ac", "2", str(out_wav)]
    r = subprocess.run(cmd, capture_output=True, text=True, errors="replace")
    if r.returncode != 0:
        raise RuntimeError(f"audio mix failed for {cutname}:\n{r.stderr[-2000:]}")
    log(f"{cutname}: audio mixed -> {out_wav.name}")
    return out_wav

def mux(video_path, audio_path, out_path):
    cmd = ["ffmpeg", "-y", "-nostdin", "-loglevel", "error",
           "-i", str(video_path), "-i", str(audio_path),
           "-map", "0:v", "-map", "1:a",
           "-c:v", "copy", "-c:a", "aac", "-b:a", "192k",
           "-shortest", str(out_path)]
    r = subprocess.run(cmd, capture_output=True, text=True, errors="replace")
    if r.returncode != 0:
        raise RuntimeError(f"mux failed for {out_path}:\n{r.stderr[-2000:]}")
    log(f"DONE -> {out_path}")

JOBS = [
    ("long", "h", 1920, 1080, 0.0),
    ("long", "v", 1080, 1920, 0.0),
    ("short", "h", 1920, 1080, 28.0),
    ("short", "v", 1080, 1920, 28.0),
]

def main():
    only = sys.argv[1:] if len(sys.argv) > 1 else None
    audio_cache = {}
    try:
        for cutname, orient, tw, th, music_offset in JOBS:
            key = f"{cutname}_{orient}"
            if only and key not in only:
                continue
            out_final = OUT_DIR / f"{PROJECT}_{cutname}_{orient}.mp4"
            if out_final.exists() and out_final.stat().st_size > 1_000_000:
                log(f"{key}: already rendered, skipping")
                continue
            log(f"=== {key} start ===")
            edl = json.load(open(ROOT / f"_edit/edl_{cutname}.json"))
            check_deadline()
            silent = render_cut_video(edl, orient, cutname, tw, th)
            check_deadline()
            capped = finalize_video(silent, edl, orient, tw, th, cutname, None)
            check_deadline()
            if cutname not in audio_cache:
                audio_cache[cutname] = build_audio(edl, cutname, music_offset, RENDER_DIR / f"{cutname}_audio.wav")
            mux(capped, audio_cache[cutname], out_final)
            log(f"=== {key} complete ===")
        log("ALL JOBS COMPLETE")
    except OutOfTime:
        log("TIME BUDGET REACHED, stopping cleanly (resumable)")

if __name__ == "__main__":
    main()
