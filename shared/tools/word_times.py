#!/usr/bin/env python3
"""word_times.py - time every word of a clip against the clip's own audio. Vibe Editing Kit by Eric Farewell.

    python3 word_times.py --video clip.mp4 --out words.json [--transcript verbatim.txt] [--recipe recipe.json]

Captions and cuts are only as good as the word times under them. This listens to the clip itself
(Parakeet, word timestamps) and writes the words file the reel tool reads.

- With --transcript, your verbatim text is kept and each word takes its time from the audio. Words at the
  very start or end that are not in the clip's audio are dropped, never guessed.
- Without it, the recognizer's own words are used. Read them before trusting them with names.
- With --recipe, the recipe's "spans" are set so each kept stretch starts in the silence before its first
  word and ends after its last word has died away.
"""
import argparse, difflib, json, os, re, subprocess, sys
from pathlib import Path
import numpy as np

REPO = Path(__file__).resolve().parent.parent.parent
norm = lambda w: re.sub(r"[^a-z0-9']", "", w.lower().replace('’', "'"))


def recognizer():
    import sherpa_onnx
    M = (os.environ.get('ASR_MODEL') or str(REPO / 'models' / 'sherpa-onnx-nemo-parakeet-tdt-0.6b-v2-int8')).rstrip('/') + '/'
    if not Path(M + 'tokens.txt').exists(): sys.exit(f'Speech model not found at {M}. Run setup.sh first.')
    return sherpa_onnx.OfflineRecognizer.from_transducer(encoder=M + 'encoder.int8.onnx', decoder=M + 'decoder.int8.onnx',
        joiner=M + 'joiner.int8.onnx', tokens=M + 'tokens.txt', model_type='nemo_transducer', num_threads=2)


def split_points(x, sr, target=20.0, search=4.0):
    """cut the audio near every `target` seconds at the quietest moment, so no word is split between pieces"""
    hop = int(0.05 * sr); e = np.sqrt(np.convolve(x ** 2, np.ones(hop) / hop, mode='same'))[::hop]
    pts, t, n = [0.0], target, len(x) / sr
    while t < n - 2:
        a, b = int((t - search) / 0.05), int(min(n, t + search) / 0.05)
        i = a + int(np.argmin(e[a:b])); pts.append(i * 0.05); t = i * 0.05 + target
    pts.append(n); return pts


def listen(video):
    """[[word, start, end]] for the clip's own audio"""
    p = subprocess.run(['ffmpeg', '-v', 'error', '-i', str(video), '-vn', '-ac', '1', '-ar', '16000', '-f', 's16le', '-'], capture_output=True)
    if not p.stdout: sys.exit(f'no audio could be read from {video}')
    x = np.frombuffer(p.stdout, dtype=np.int16).astype(np.float32) / 32768; sr = 16000; rec = recognizer(); words = []
    pts = split_points(x, sr)
    for s, e in zip(pts[:-1], pts[1:]):
        st = rec.create_stream(); st.accept_waveform(sr, x[int(s * sr):int(e * sr)]); rec.decode_stream(st); r = st.result
        cur = None
        for k, (tk, t0) in enumerate(zip(r.tokens, r.timestamps)):
            t1 = r.timestamps[k + 1] if k + 1 < len(r.timestamps) else (e - s)
            end = round(s + min(t1, t0 + 0.8), 3)
            if tk.startswith(' ') or cur is None:
                if cur and norm(cur[0]): words.append(cur)
                cur = [tk.strip(), round(s + t0, 3), end]
            else: cur[0] += tk; cur[2] = end
        if cur and norm(cur[0]): words.append(cur)
    return words, len(x) / sr


def sentences_of(tokens):
    out, cur = [], []
    for i, t in enumerate(tokens):
        cur.append(i)
        if re.search(r'[.?!]["\')\]]*$', t): out.append(cur); cur = []
    if cur: out.append(cur)
    return out


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--video', required=True); ap.add_argument('--out', required=True)
    ap.add_argument('--transcript'); ap.add_argument('--recipe')
    a = ap.parse_args()
    A, dur = listen(a.video)
    if not A: sys.exit('no speech found in the clip')
    if a.transcript:
        text = re.sub(r'^\s*\[[\d.:\-]+\]\s*', '', Path(a.transcript).read_text(), flags=re.M)
        toks = [t for t in text.split() if norm(t)]
        sm = difflib.SequenceMatcher(None, [norm(t) for t in toks], [norm(w[0]) for w in A], autojunk=False)
        m = {}
        for bl in sm.get_matching_blocks():
            for k in range(bl.size): m[bl.a + k] = bl.b + k
        if not m: sys.exit('the transcript does not match the clip audio at all. Is it the right clip?')
        lo, hi = min(m), max(m)
        dropped = toks[:lo] + toks[hi + 1:]
        if dropped: print(f'dropped {len(dropped)} word(s) with no audio behind them: {" ".join(dropped)[:120]}')
        toks = toks[lo:hi + 1]; m = {i - lo: j for i, j in m.items()}
        times = [None] * len(toks)
        for i, j in m.items(): times[i] = (A[j][1], max(A[j][2], A[j][1] + 0.06))
        k = 0
        while k < len(toks):                     # words the audio did not confirm share the time between their neighbours
            if times[k]: k += 1; continue
            j = k
            while j < len(toks) and not times[j]: j += 1
            t0, t1 = times[k - 1][1], times[j][0]
            L = sum(len(toks[q]) + 1 for q in range(k, j)); pos = 0
            for q in range(k, j):
                ln = len(toks[q]) + 1; times[q] = (t0 + (t1 - t0) * pos / L, t0 + (t1 - t0) * (pos + ln) / L); pos += ln
            k = j
        matched = len(m) / len(toks)
        print(f'{len(m)}/{len(toks)} words confirmed by the audio ({matched:.0%})')
        if matched < 0.9: print('NOTE: under 90 percent. Read the transcript against the clip before rendering.')
        words = [[t, round(s, 3), round(e, 3)] for t, (s, e) in zip(toks, times)]
        idx_in_A = {i: j for i, j in m.items()}
    else:
        words = [list(w) for w in A]; idx_in_A = {i: i for i in range(len(A))}
    sents = sentences_of([w[0] for w in words])
    for si, ids in enumerate(sents):
        for i in ids: words[i].append(si)
    out = {'video': str(Path(a.video).resolve()), 'sentences': [' '.join(words[i][0] for i in ids) for ids in sents],
           'words': words, 'retimed': True, 'duration': round(dur, 3)}
    Path(a.out).write_text(json.dumps(out, indent=0))
    print(f'{len(words)} words in {len(sents)} sentences -> {a.out}')
    if a.recipe:
        R = json.loads(Path(a.recipe).read_text()); keep = R.get('keep_sentences', 'all')
        ids = [i for i, w in enumerate(words) if keep == 'all' or w[3] in keep]
        groups, cur = [], [ids[0]]
        for i in ids[1:]:
            if i == cur[-1] + 1: cur.append(i)
            else: groups.append(cur); cur = [i]
        groups.append(cur); spans = []
        for g in groups:
            st, en = words[g[0]][1], words[g[-1]][2]
            prev_end = words[g[0] - 1][2] if g[0] > 0 else -1.0
            next_start = words[g[-1] + 1][1] if g[-1] + 1 < len(words) else dur
            cs = max(st - 0.12, prev_end + 0.02) if prev_end < st - 0.04 else st - 0.02      # into the gap before the first word
            ce = min(en + 0.25, next_start - 0.04) if next_start > en + 0.07 else en + 0.03  # after the last word, short of the next
            spans.append([round(max(0.0, cs), 3), round(min(dur, ce), 3)])
        R['spans'] = spans; Path(a.recipe).write_text(json.dumps(R, indent=1))
        print(f'spans set in {a.recipe}: {spans}')


if __name__ == '__main__':
    main()
