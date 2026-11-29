"""Per-second QC of long b-roll compilation reels. Resumable by 20s chunk.
Usage: qc_reel.py <H|V> <deadline_s>   with REEL_H and REEL_V naming the horizontal and vertical reel files."""
import json, subprocess, sys, time, os
from pathlib import Path
import numpy as np, cv2
from concurrent.futures import ProcessPoolExecutor

ROOT = Path(__file__).resolve().parents[2]; QC = Path(__file__).resolve().parent
NAME = {"H": os.environ.get("REEL_H", "B ROLL HORIZONTAL.mp4"), "V": os.environ.get("REEL_V", "B ROLL VERTICAL.mp4")}
SZ = {"H": (320, 180), "V": (180, 320)}
FPS = 6; CH = 20

def chunk(args):
    key, t0, dur = args
    w, h = SZ[key]
    cmd = ["ffmpeg", "-v", "error", "-threads", "1", "-ss", str(t0), "-t", str(dur), "-i", str(ROOT / NAME[key]),
           "-vf", f"fps={FPS},scale={w}:{h},format=rgb24", "-f", "rawvideo", "-"]
    raw = subprocess.run(cmd, capture_output=True).stdout
    n = len(raw) // (w * h * 3)
    fr = np.frombuffer(raw[: n * w * h * 3], np.uint8).reshape(n, h, w, 3)
    gray = [cv2.cvtColor(x, cv2.COLOR_RGB2GRAY).astype(np.float32) for x in fr]
    win = cv2.createHanningWindow((w, h), cv2.CV_32F)
    recs = []
    for i, g in enumerate(gray):
        rec = {"t": round(t0 + i / FPS, 3), "sharp": round(float(cv2.Laplacian(g, cv2.CV_32F).var()), 1),
               "luma": round(float(g.mean()), 1)}
        if i:
            (sx, sy), _ = cv2.phaseCorrelate(gray[i - 1], g, win)
            hd = cv2.compareHist(cv2.calcHist([fr[i - 1]], [0, 1, 2], None, [8, 8, 8], [0, 256] * 3),
                                 cv2.calcHist([fr[i]], [0, 1, 2], None, [8, 8, 8], [0, 256] * 3), cv2.HISTCMP_BHATTACHARYYA)
            rec.update(dx=round(float(sx), 2), dy=round(float(sy), 2), hist=round(float(hd), 3))
        recs.append(rec)
    # thumbnail every 2s
    for i in range(0, n, FPS * 2):
        cv2.imwrite(str(QC / "reel" / f"{key}_{t0 + i / FPS:07.2f}.jpg"), cv2.cvtColor(fr[i], cv2.COLOR_RGB2BGR),
                    [cv2.IMWRITE_JPEG_QUALITY, 75])
    return t0, recs

def main():
    key = sys.argv[1]; deadline = time.time() + float(sys.argv[2])
    (QC / "reel").mkdir(exist_ok=True)
    out = QC / f"reel_{key}.json"
    db = json.load(open(out)) if out.exists() else {}
    total = json.load(open(ROOT / "srcmeta.json"))[NAME[key]]["dur"]
    todo = [t for t in np.arange(0, total, CH) if f"{t:.0f}" not in db]
    with ProcessPoolExecutor(4) as ex:
        for i in range(0, len(todo), 4):
            if time.time() > deadline: break
            batch = [(key, float(t), min(CH, total - t)) for t in todo[i:i + 4]]
            for t0, recs in ex.map(chunk, batch):
                db[f"{t0:.0f}"] = recs
            tmp = out.with_suffix(".tmp"); json.dump(db, open(tmp, "w")); os.replace(tmp, out)
    print(key, "chunks done", len(db), "of", int(np.ceil(total / CH)))

if __name__ == "__main__":
    main()
