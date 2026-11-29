"""build.py - part of the Vibe Editing Kit by Eric Farewell.

Resumable build driver (each step fits in one bounded shell call).
  python3 build.py shots  <cut> <h|v> <suffix> <seconds>   render shots until the deadline (cached per shot)
  python3 build.py finish <cut> <h|v> <suffix>             concat + captions/end card (forced)
  python3 build.py audio  <cut>                            voice pieces + ambience + music (forced)
  python3 build.py mux    <cut> <h|v>                      final mp4
"""
import hashlib, json, os, shutil, subprocess, sys, time
import render_all as ra

CACHE = ra.SHOTS_DIR / "cache"

def shot_key(sh, o):
    keep = {k: sh.get(k) for k in ("src", "ss", "speed", "frames", "cx", "cy", "zoom", "kind", "push")}
    if sh.get("fade_in"): keep["fade_in"] = sh["fade_in"]   # only when set, so older cached shots keep their keys
    if sh.get("stab"): keep["stab"] = True
    if sh.get("grade"): keep["grade"] = sh["grade"]
    if sh.get("fit"): keep["fit"] = True
    keep["o"] = o
    return hashlib.sha1(json.dumps(keep, sort_keys=True).encode()).hexdigest()[:16]

def migrate(cut, o, suffix):
    """Adopt already-rendered index-named shots (rendered from the CURRENT edl on disk) into the hash cache."""
    e = edl(cut); d = ra.SHOTS_DIR / f"{cut}_{o}{suffix}"; CACHE.mkdir(parents=True, exist_ok=True); n = 0
    for i, sh in enumerate(e[o]):
        p = d / f"{i:04d}.mp4"; t = CACHE / f"{shot_key(sh, o)}.mp4"
        if p.exists() and not t.exists() and ra._frame_count(p) == sh["frames"]:
            shutil.copyfile(p, t); n += 1
    print(f"migrated {n} shots into cache")

SIZE = {"h": (1920, 1080), "v": (1080, 1920)}
MUSIC_OFFSET = {"long": 0.0, "short": 28.0, "longv": 0.0, "shortv": 28.0, "ext": 0.0}

def edl(cut):
    return json.load(open(ra.ROOT / f"_edit/edl_{cut}.json"))

def shots(cut, o, suffix, secs):
    """Render every shot not yet in the content-hash cache (identical shots are never re-rendered)."""
    e = edl(cut); tw, th = SIZE[o]
    CACHE.mkdir(parents=True, exist_ok=True)
    work = ra.SHOTS_DIR / "work"; work.mkdir(parents=True, exist_ok=True)
    stop = time.time() + float(secs); n = 0
    for i, sh in enumerate(e[o]):
        if time.time() > stop: break
        t = CACHE / f"{shot_key(sh, o)}.mp4"
        if t.exists(): continue
        idx = 5000 + i
        stale = work / f"{idx:04d}.mp4"
        if stale.exists(): os.replace(stale, work / f".stale_{idx}.mp4")   # never trust a leftover work file
        out = ra.render_shot(sh, idx, tw, th, work)
        os.replace(out, t); n += 1
    done = sum(1 for sh in e[o] if (CACHE / f"{shot_key(sh, o)}.mp4").exists())
    print(f"{cut}/{o}: rendered {n} this call, {done}/{len(e[o])} cached")

def finish(cut, o, suffix, skip_concat=False):
    e = edl(cut); tw, th = SIZE[o]
    d = ra.SHOTS_DIR / f"{cut}_{o}{suffix}"; d.mkdir(parents=True, exist_ok=True)
    paths = []
    for i, sh in enumerate(e[o]):
        p = CACHE / f"{shot_key(sh, o)}.mp4"
        if ra._frame_count(p) != sh["frames"]:
            raise SystemExit(f"shot {i} ({sh['tag']}) missing or wrong frame count")
        paths.append(p)
    lst = d / "list.txt"
    lst.write_text("".join(f"file '{p}'\n" for p in paths))
    silent = ra.RENDER_DIR / f"{cut}_{o}_silent.mp4"; tmp = d / ".silent.tmp.mp4"
    if not skip_concat:
        concat(lst, tmp, silent)
    return captions(e, cut, o, tw, th, d, silent, paths)

def concat(lst, tmp, silent):
    r = subprocess.run(["ffmpeg", "-y", "-nostdin", "-loglevel", "error", "-f", "concat", "-safe", "0",
                        "-i", str(lst), "-c", "copy", str(tmp)], capture_output=True, text=True)
    if r.returncode: raise SystemExit(r.stderr[-2000:])
    os.replace(tmp, silent)

def captions(e, cut, o, tw, th, d, silent, paths):
    ass = ra.build_ass(e, tw, th, o, ra.ASS_DIR / f"{cut}_{o}.ass")
    card = ra.build_endcard(tw, th, ra.CARD_DIR / (f"endcard_{o}_cta.png" if e.get("cta") else f"endcard_{o}.png"), cta=e.get("cta"))
    esc = str(ass).replace("\\", "\\\\").replace(":", "\\:")
    fc = (f"[0:v]ass='{esc}'{ra.FONTS_OPT}[c];[1:v]format=yuva420p,fade=t=in:st={e['endcard']:.3f}:d=1.0:alpha=1[ov];"
          f"[c][ov]overlay=0:0:format=auto[v]")
    capped = ra.RENDER_DIR / f"{cut}_{o}_capped.mp4"; tmp = d / ".capped.tmp.mp4"
    r = subprocess.run(["ffmpeg", "-y", "-nostdin", "-loglevel", "error", "-i", str(silent),
                        "-loop", "1", "-t", f"{e['total']:.3f}", "-i", str(card), "-filter_complex", fc,
                        "-map", "[v]", "-c:v", "libx264", "-preset", "superfast", "-crf", "16", "-pix_fmt", "yuv420p",
                        str(tmp)], capture_output=True, text=True)
    if r.returncode: raise SystemExit(r.stderr[-3000:])
    os.replace(tmp, capped)
    print(f"{cut}/{o}: concat + captions + end card done ({len(paths)} shots)")

def audio(cut):
    out = ra.RENDER_DIR / f"{cut}_audio.wav"; tmp = ra.RENDER_DIR / f".{cut}_audio.tmp.wav"
    ra.build_audio(edl(cut), cut, MUSIC_OFFSET[cut], tmp, force=True)
    os.replace(tmp, out); print(f"{cut}: audio built")

def mux(cut, o):
    out = ra.OUT_DIR / f"{ra.PROJECT}_{cut}_{o}.mp4"; tmp = ra.OUT_DIR / f".{cut}_{o}.tmp.mp4"
    r = subprocess.run(["ffmpeg", "-y", "-nostdin", "-loglevel", "error",
                        "-i", str(ra.RENDER_DIR / f"{cut}_{o}_capped.mp4"), "-i", str(ra.RENDER_DIR / f"{cut}_audio.wav"),
                        "-map", "0:v", "-map", "1:a", "-c:v", "copy", "-c:a", "aac", "-b:a", "192k", "-shortest",
                        "-movflags", "+faststart", str(tmp)], capture_output=True, text=True)
    if r.returncode: raise SystemExit(r.stderr[-2000:])
    os.replace(tmp, out); print(f"{cut}/{o}: muxed -> {out.name}")

if __name__ == "__main__" and sys.argv[1] not in ("cappart", "capjoin", "concat"):
    a = sys.argv[1:]
    {"shots": lambda: shots(a[1], a[2], a[3], a[4]), "finish": lambda: finish(a[1], a[2], a[3]), "captions": lambda: finish(a[1], a[2], a[3], skip_concat=True),
     "migrate": lambda: migrate(a[1], a[2], a[3]),
     "audio": lambda: audio(a[1]), "mux": lambda: mux(a[1], a[2])}[a[0]]()

def captions_part(cut, o, k, n):
    """Burn captions + end card for part k of n (so each call fits the shell time limit on a busy machine)."""
    e = edl(cut); tw, th = SIZE[o]
    silent = ra.RENDER_DIR / f"{cut}_{o}_silent.mp4"
    total_f = round(e["total"] * ra.FPS_NUM / ra.FPS_DEN)
    fa = total_f * k // n; fb = total_f * (k + 1) // n
    t0 = fa * ra.FPS_DEN / ra.FPS_NUM; dur = (fb - fa) * ra.FPS_DEN / ra.FPS_NUM
    ass = ra.build_ass(e, tw, th, o, ra.ASS_DIR / f"{cut}_{o}.ass")
    card = ra.build_endcard(tw, th, ra.CARD_DIR / (f"endcard_{o}_cta.png" if e.get("cta") else f"endcard_{o}.png"), cta=e.get("cta"))
    esc = str(ass).replace("\\", "\\\\").replace(":", "\\:")
    st = e["endcard"] - t0
    fade = f"fade=t=in:st={st:.3f}:d=1.0:alpha=1" if st >= 0 else "fade=t=in:st=0:d=0.001:alpha=1"
    fc = (f"[0:v]setpts=PTS+{t0:.4f}/TB,ass='{esc}'{ra.FONTS_OPT},setpts=PTS-STARTPTS[c];"
          f"[1:v]format=yuva420p,{fade}[ov];[c][ov]overlay=0:0:format=auto[v]")
    d = ra.SHOTS_DIR / f"{cut}_{o}"; d.mkdir(parents=True, exist_ok=True)
    out = d / f"cap_{k}of{n}.mp4"; tmp = d / f".cap_{k}of{n}.tmp.mp4"
    r = subprocess.run(["ffmpeg", "-y", "-nostdin", "-loglevel", "error", "-ss", f"{t0:.4f}", "-i", str(silent),
                        "-loop", "1", "-t", f"{dur:.4f}", "-i", str(card), "-filter_complex", fc,
                        "-map", "[v]", "-frames:v", str(fb - fa), "-c:v", "libx264", "-preset", "veryfast", "-crf", "17",
                        "-pix_fmt", "yuv420p", str(tmp)], capture_output=True, text=True)
    if r.returncode: raise SystemExit(r.stderr[-3000:])
    os.replace(tmp, out); print(f"{cut}/{o}: captions part {k + 1}/{n} done ({fb - fa} frames)")

def captions_join(cut, o, n):
    d = ra.SHOTS_DIR / f"{cut}_{o}"
    lst = d / "caplist.txt"; lst.write_text("".join(f"file '{d / f'cap_{k}of{n}.mp4'}'\n" for k in range(n)))
    capped = ra.RENDER_DIR / f"{cut}_{o}_capped.mp4"; tmp = d / ".capped.tmp.mp4"
    r = subprocess.run(["ffmpeg", "-y", "-nostdin", "-loglevel", "error", "-f", "concat", "-safe", "0", "-i", str(lst),
                        "-c", "copy", str(tmp)], capture_output=True, text=True)
    if r.returncode: raise SystemExit(r.stderr[-2000:])
    os.replace(tmp, capped); print(f"{cut}/{o}: captions joined ({ra._frame_count(capped)} frames)")

def concat_only(cut, o):
    e = edl(cut); d = ra.SHOTS_DIR / f"{cut}_{o}"; d.mkdir(parents=True, exist_ok=True)
    paths = []
    for i, sh in enumerate(e[o]):
        p = CACHE / f"{shot_key(sh, o)}.mp4"
        if ra._frame_count(p) != sh["frames"]: raise SystemExit(f"shot {i} ({sh['tag']}) missing or wrong frame count")
        paths.append(p)
    lst = d / "list.txt"; lst.write_text("".join(f"file '{p}'\n" for p in paths))
    concat(lst, d / ".silent.tmp.mp4", ra.RENDER_DIR / f"{cut}_{o}_silent.mp4"); print(f"{cut}/{o}: concat done ({len(paths)} shots)")

if __name__ == "__main__" and sys.argv[1] in ("cappart", "capjoin", "concat"):
    a = sys.argv[1:]
    if a[0] == "cappart": captions_part(a[1], a[2], int(a[3]), int(a[4]))
    elif a[0] == "concat": concat_only(a[1], a[2])
    else: captions_join(a[1], a[2], int(a[3]))
