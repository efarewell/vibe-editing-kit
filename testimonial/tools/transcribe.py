import os
import sys, json, numpy as np, soundfile as sf, sherpa_onnx
M = (os.environ.get('ASR_MODEL') or os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', 'models', 'sherpa-onnx-nemo-parakeet-tdt-0.6b-v2-int8')).rstrip('/') + '/'
rec = sherpa_onnx.OfflineRecognizer.from_transducer(
    encoder=M + "encoder.int8.onnx", decoder=M + "decoder.int8.onnx",
    joiner=M + "joiner.int8.onnx", tokens=M + "tokens.txt",
    model_type="nemo_transducer", num_threads=2)

def cuts(x, sr, target=20.0, search=4.0):
    """Split points near every `target` s at the quietest 50ms frame."""
    hop = int(0.05 * sr)
    e = np.sqrt(np.convolve(x**2, np.ones(hop)/hop, mode="same"))[::hop]
    pts, t, n = [0], target, len(x)/sr
    while t < n - 2:
        a, b = int((t - search) / 0.05), int(min(n, t + search) / 0.05)
        i = a + int(np.argmin(e[a:b]))
        pts.append(i * 0.05); t = i * 0.05 + target
    pts.append(n); return pts

def run(path):
    x, sr = sf.read(path, dtype="float32")
    if x.ndim > 1: x = x.mean(1)
    words = []
    p = cuts(x, sr)
    for s, e in zip(p[:-1], p[1:]):
        st = rec.create_stream(); st.accept_waveform(sr, x[int(s*sr):int(e*sr)])
        rec.decode_stream(st); r = st.result
        toks, ts = r.tokens, r.timestamps
        # merge BPE tokens into words (tokens starting with space start a word)
        cur = None
        for k, (tk, t0) in enumerate(zip(toks, ts)):
            t1 = ts[k+1] if k+1 < len(ts) else (e - s)
            if tk.startswith(" ") or cur is None:
                if cur: words.append(cur)
                cur = {"w": tk.strip(), "s": round(s+t0, 3), "e": round(s+min(t1, t0+0.8), 3)}
            else:
                cur["w"] += tk; cur["e"] = round(s+min(t1, t0+0.8), 3)
        if cur: words.append(cur)
    return words

if __name__ == "__main__":
    for path in sys.argv[1:]:
        w = run(path)
        out = path.rsplit(".", 1)[0] + ".words.json"
        json.dump(w, open(out, "w"))
        print(path, len(w), "words")
