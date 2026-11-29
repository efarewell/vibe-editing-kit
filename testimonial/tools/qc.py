"""Clip QC: per-clip frame rate, focus, shake, exposure + thumbnails. Resumable (qc.json cache).
Usage: python3 qc.py <deadline_seconds> [files...]"""
import json, subprocess, sys, time, os
from pathlib import Path
import numpy as np, cv2

ROOT = Path(__file__).resolve().parents[2]
QC = Path(__file__).resolve().parent
OUT = QC / "qc.json"
THUMBS = QC / "thumbs"
META = json.load(open(ROOT / "srcmeta.json"))
TONEMAP = ("zscale=t=linear:npl=100,format=gbrpf32le,zscale=p=bt709,"
           "tonemap=hable:desat=0,zscale=t=bt709:m=bt709:r=tv,format=yuv420p,")
W = 320
SAMPLE_FPS = 8

def probe_fps(f):
    r = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries",
                        "stream=avg_frame_rate,r_frame_rate,nb_frames", "-of", "json", str(f)],
                       capture_output=True, text=True)
    s = json.loads(r.stdout)["streams"][0]
    def fr(x):
        a, b = x.split("/"); return float(a) / float(b) if float(b) else 0.0
    return fr(s["avg_frame_rate"]), fr(s["r_frame_rate"]), int(s.get("nb_frames") or 0)

def frames(f, hdr, ss=0.0, dur=None, fps=SAMPLE_FPS):
    m = META[f.name]
    h = int(round(W * m["h"] / m["w"] / 2) * 2)
    vf = f"fps={fps},scale={W}:{h}," + (TONEMAP if hdr else "") + "format=rgb24"
    cmd = ["ffmpeg", "-v", "error", "-threads", "1", "-ss", str(ss)] + (["-t", str(dur)] if dur else []) + \
          ["-i", str(f), "-vf", vf, "-f", "rawvideo", "-"]
    raw = subprocess.run(cmd, capture_output=True).stdout
    n = len(raw) // (W * h * 3)
    return np.frombuffer(raw[: n * W * h * 3], np.uint8).reshape(n, h, W, 3), h

def analyze(f):
    m = META[f.name]
    avg_fps, r_fps, nb = probe_fps(f)
    fr, h = frames(f, m["hdr"])
    if len(fr) < 2:
        return {"error": "no frames"}
    gray = [cv2.cvtColor(x, cv2.COLOR_RGB2GRAY).astype(np.float32) for x in fr]
    sharp = [float(cv2.Laplacian(g, cv2.CV_32F).var()) for g in gray]
    win = cv2.createHanningWindow((W, h), cv2.CV_32F)
    dx, dy = [], []
    for a, b in zip(gray[:-1], gray[1:]):
        (sx, sy), _ = cv2.phaseCorrelate(a, b, win)
        dx.append(sx); dy.append(sy)
    dx, dy = np.array(dx), np.array(dy)
    mag = np.hypot(dx, dy)
    # jitter = motion minus its smoothed trend (shake), reversals = direction flips (boomerang-ish)
    k = np.ones(3) / 3
    rx = dx - np.convolve(dx, k, "same"); ry = dy - np.convolve(dy, k, "same")
    jitter = float(np.sqrt(np.mean(rx ** 2 + ry ** 2)))
    rev = int(np.sum((np.sign(dx[1:]) * np.sign(dx[:-1]) < 0) & (np.abs(dx[1:]) > 1) & (np.abs(dx[:-1]) > 1)) +
              np.sum((np.sign(dy[1:]) * np.sign(dy[:-1]) < 0) & (np.abs(dy[1:]) > 1) & (np.abs(dy[:-1]) > 1)))
    luma = [float(g.mean()) for g in gray]
    rgb = fr.reshape(len(fr), -1, 3).mean(axis=1)
    warmth = float(np.mean(rgb[:, 0] / np.maximum(rgb[:, 2], 1)))
    # thumbnail sheet: 4 frames across the clip
    idx = np.linspace(0, len(fr) - 1, 4).astype(int)
    strip = np.concatenate([fr[i] for i in idx], axis=1)
    cv2.imwrite(str(THUMBS / (f.stem + ".jpg")), cv2.cvtColor(strip, cv2.COLOR_RGB2BGR), [cv2.IMWRITE_JPEG_QUALITY, 80])
    return {
        "dur": m["dur"], "w": m["w"], "h": m["h"], "hdr": m["hdr"],
        "fps_avg": round(avg_fps, 3), "fps_r": round(r_fps, 3), "nb": nb,
        "sharp_med": round(float(np.median(sharp)), 1), "sharp_p75": round(float(np.percentile(sharp, 75)), 1),
        "sharp_min": round(float(np.min(sharp)), 1),
        "motion_mean": round(float(mag.mean()), 2), "jitter": round(jitter, 2), "reversals": rev,
        "luma": round(float(np.mean(luma)), 1), "warmth": round(warmth, 3),
        "per_sample": {"sharp": [round(s, 1) for s in sharp], "mag": [round(float(x), 2) for x in mag],
                       "luma": [round(x, 1) for x in luma]},
    }

def safe(f):
    try:
        return analyze(f)
    except Exception as e:
        return {"error": str(e)[:200]}

# the interview file and any long compilation reels are scored by other tools (set REELS="a.mp4,b.mp4")
SKIP = {os.environ.get("TESTIMONIALS", "TESTIMONIALS.mp4")} | {r.strip() for r in os.environ.get("REELS", "").split(",") if r.strip()}

def main():
    deadline = time.time() + float(sys.argv[1])
    db = json.load(open(OUT)) if OUT.exists() else {}
    files = [ROOT / a for a in sys.argv[2:]] or sorted(
        p for p in ROOT.iterdir() if p.suffix.lower() in (".mov", ".mp4")
        and p.name in META and p.name not in SKIP)
    files.sort(key=lambda p: (META[p.name]["dur"] > 8, p.name))
    from concurrent.futures import ProcessPoolExecutor, wait, FIRST_COMPLETED
    todo = [f for f in files if f.name not in db]
    done = 0
    with ProcessPoolExecutor(4) as ex:
        pending = {}
        it = iter(todo)
        def submit():
            for f in it:
                if time.time() > deadline - 12: return
                pending[ex.submit(safe, f)] = f; return
        for _ in range(4): submit()
        while pending:
            fin, _ = wait(pending, return_when=FIRST_COMPLETED)
            for fu in fin:
                f = pending.pop(fu); db[f.name] = fu.result(); done += 1
                tmp = OUT.with_suffix(".tmp"); json.dump(db, open(tmp, "w")); os.replace(tmp, OUT)
                submit()
    remaining = sum(1 for f in files if f.name not in db)
    print(f"analyzed {done}, total {len(db)}, remaining {remaining}")

if __name__ == "__main__":
    main()
