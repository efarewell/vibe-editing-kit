#!/usr/bin/env python3
"""check_short.py - the gate for a finished short. Part of Vibe Video by Eric Farewell.

    python3 check_short.py <finished short.mp4> [--head head.mov] [--captions captions.ass] [--words words.json] [--report out.json]

No short goes to the owner unless its FINISHED FILE passes here. It listens to the file that will be
posted (Parakeet, the same model that timed the captions) and compares it with the captions on screen.

It fails a short when:
  - sound comes before the first caption word (a fragment of the word before)
  - sound comes after the last word (the clip runs into the next word), or the clip stops mid-sound
  - the last word spoken is not the last word captioned, or does not end a sentence
  - a caption shows more than a quarter second away from when its word is said
  - a word is spoken and not captioned, or captioned and not spoken
It also lists repeated words for you to judge: a stammer, or said twice on purpose.

By default it reads `<name>_work/head.mov` and `<name>_work/captions.ass` beside the finished file, which
is where reel.py leaves them. head.mov is the cut before the end card and before the loudness pass, so
the edge checks measure the real room tone. A wide decode smooths a repeated word away, so every doubtful
word is checked again in a tight window around it.

PASS does not mean it is good. It means these mistakes are not in it. Still watch the first second and
the last ten frames: the speaker's face should be still at the end.
"""
import argparse, difflib, json, re, subprocess, sys
from pathlib import Path
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent.parent.parent / 'shared' / 'tools'))
import word_times as WT

SR = 16000
FILL = {'uh', 'um', 'mm', 'mmm', 'hmm', 'mmhmm', 'ah', 'er'}
norm = lambda t: re.sub(r"[^a-z0-9']", '', t.lower().replace('’', "'"))


def audio(path):
    p = subprocess.run(['ffmpeg', '-v', 'error', '-i', str(path), '-vn', '-ac', '1', '-ar', str(SR), '-f', 's16le', '-'], capture_output=True)
    if not p.stdout: sys.exit(f'no audio could be read from {path}')
    return np.frombuffer(p.stdout, dtype=np.int16).astype(np.float32) / 32768


def decode(rec, x, offset=0.0):
    """[[word, start, end]] for one piece of audio"""
    st = rec.create_stream(); st.accept_waveform(SR, x); rec.decode_stream(st); r = st.result
    words, cur, n = [], None, len(x) / SR
    for k, (tk, t0) in enumerate(zip(r.tokens, r.timestamps)):
        t1 = r.timestamps[k + 1] if k + 1 < len(r.timestamps) else n
        end = round(offset + min(t1, t0 + 0.8), 3)
        if tk.startswith(' ') or cur is None:
            if cur and norm(cur[0]): words.append(cur)
            cur = [tk.strip(), round(offset + t0, 3), end]
        else: cur[0] += tk; cur[2] = end
    if cur and norm(cur[0]): words.append(cur)
    return words


def tsec(s):
    h, m, x = s.split(':'); return int(h) * 3600 + int(m) * 60 + float(x)


def read_captions(path):
    """[(word, on, off)] in the order the words appear. Handles one event per phrase, and one event per spoken word with that word lit."""
    ev = []
    for line in open(path, encoding='utf-8'):
        if not line.startswith('Dialogue:'): continue
        p = line.rstrip('\n').split(',', 9); body = re.sub(r'^\{[^}]*\}', '', p[9])
        toks = re.sub(r'\{[^}]*\}', '', body).split()
        m = re.search(r'\{\\c[^}]*\}([^{]+)\{\\c', body)                    # the first colored word, if any
        lit = len(re.sub(r'\{[^}]*\}', '', body[:m.start()]).split()) if m else None
        ev.append((tsec(p[1]), tsec(p[2]), toks, lit))
    caps, i = [], 0
    while i < len(ev):
        j = i
        while j + 1 < len(ev) and ev[j + 1][2] == ev[i][2] and ev[j + 1][0] - ev[j][1] < 0.05: j += 1
        group = ev[i:j + 1]; toks = group[0][2]; s0, e1 = group[0][0], group[-1][1]
        if len(group) > 1:                                                 # one event per spoken word
            when = {g[3]: (g[0], g[1]) for g in group if g[3] is not None}
            for k, w in enumerate(toks): caps.append((w, *when.get(k, (s0, e1))))
        else:
            for w in toks: caps.append((w, s0, e1))
        i = j + 1
    return caps


def last_word_ends_sentence(caps, words_path):
    """the captions may have dropped punctuation, so read it from the words file when there is one"""
    if re.search(r'[.?!…]["”\')]*$', caps[-1][0]): return True
    if not words_path or not Path(words_path).exists(): return None
    W = json.load(open(words_path)); W = W.get('words', W)
    texts = [w[0] if isinstance(w[0], str) else w[-1] for w in W]
    tail = [norm(c[0]) for c in caps[-3:]]; nt = [norm(t) for t in texts]
    for k in range(len(nt) - len(tail), -1, -1):
        if nt[k:k + len(tail)] == tail: return bool(re.search(r'[.?!…]["”\')]*$', texts[k + len(tail) - 1]))
    return None


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('short'); ap.add_argument('--head'); ap.add_argument('--captions'); ap.add_argument('--words'); ap.add_argument('--report')
    a = ap.parse_args()
    out = Path(a.short); work = out.parent / (out.stem + '_work')
    head = Path(a.head) if a.head else work / 'head.mov'; ass = Path(a.captions) if a.captions else work / 'captions.ass'
    for p in (out, head, ass):
        if not p.exists(): sys.exit(f'missing {p}. Pass --head and --captions if the work folder has moved.')
    words_path = a.words
    if not words_path and Path(str(out) + '.build.json').exists():
        try:
            rp = Path(json.load(open(str(out) + '.build.json'))['recipe']); R = json.load(open(rp))
            words_path = str((rp.parent / R['words']).resolve())
        except Exception: words_path = None

    h = audio(head); content = len(h) / SR; x = audio(out)[:len(h)]
    def db(t, w=0.01):
        seg = h[int(t * SR):int((t + w) * SR)]
        return 20 * np.log10(np.sqrt(np.mean(seg ** 2)) + 1e-9) if len(seg) else -120.0
    speech = float(np.percentile([db(t) for t in np.arange(0, max(0.06, content - 0.05), 0.01)], 75))
    rec = WT.recognizer(); A = []
    pts = WT.split_points(x, SR) if content > 24 else [0.0, content]
    for s, e in zip(pts[:-1], pts[1:]): A += decode(rec, x[int(s * SR):int(e * SR)], s)
    caps = read_captions(ass)
    if not caps: sys.exit(f'no captions found in {ass}')
    if not A: sys.exit('no speech was heard in the finished file')
    fails, notes = [], []

    # the head: no sound well before the first caption word
    c0 = caps[0][1]
    pre = [t for t in np.arange(0, max(0, c0 - 0.2), 0.01) if db(t) > speech - 14]
    if pre: fails.append(f'SOUND BEFORE THE FIRST WORD "{caps[0][0]}" at {pre[0]:.2f} s (a fragment of an earlier word?)')

    # the tail: the last sound is the last caption word, then silence
    spoken = [w for w in A if norm(w[0]) not in FILL]; lastA = spoken[-1]
    t, quiet, burst = lastA[1] + 0.12, None, None
    while t < content - 0.01:
        if quiet is None and all(db(t + k * 0.01) < speech - 26 for k in range(4)): quiet = t
        elif quiet is not None and db(t) > speech - 14: burst = t; break
        t += 0.01
    if burst: fails.append(f'EXTRA SOUND AFTER THE LAST WORD "{lastA[0]}" at {burst:.2f} s (the clip runs into the next word)')
    if db(content - 0.04, 0.03) > speech - 16: fails.append(f'CUTS OFF MID-SOUND at the end ({db(content - 0.04, 0.03):.0f} dB against speech at {speech:.0f})')
    if norm(caps[-1][0]) != norm(lastA[0]): fails.append(f'THE LAST WORD SPOKEN "{lastA[0]}" is not the last caption "{caps[-1][0]}"')
    ends = last_word_ends_sentence(caps, words_path)
    if ends is False: fails.append(f'THE LAST WORD "{caps[-1][0]}" does not end a sentence')
    elif ends is None and not re.search(r'[.?!…]["”\')]*$', lastA[0]): notes.append(f'could not confirm that "{caps[-1][0]}" ends a sentence: read the last line')

    # captions against speech
    a_t = [norm(w[0]) for w in A]; c_t = [norm(w[0]) for w in caps]
    sm = difflib.SequenceMatcher(None, c_t, a_t, autojunk=False); late, miss_a, miss_c = [], [], []
    for tag, i1, i2, j1, j2 in sm.get_opcodes():
        if tag == 'equal' or (tag == 'replace' and i2 - i1 == j2 - j1):
            for k in range(i2 - i1):
                w, s, e = caps[i1 + k]; at = A[j1 + k][1]
                dev = max(0, s - 0.15 - at, at - (e + 0.15))
                if dev > 0: late.append((round(dev, 2), w, round(at, 2)))
        else:
            miss_a += [(A[j][0], round(A[j][1], 2)) for j in range(j1, j2) if norm(A[j][0]) not in FILL]
            miss_c += [(caps[i][0], round(caps[i][1], 2)) for i in range(i1, i2)]
    def tight(t):                                                          # a close listen around one moment
        s = max(0, t - 1.2); return [norm(w[0]) for w in decode(rec, x[int(s * SR):int(min(content, t + 1.2) * SR)], s)]
    near = lambda t: [norm(w) for w, s0, e0 in caps if s0 - 2.0 <= t <= e0 + 2.0]
    miss_a = [m for m in miss_a if tight(m[1]).count(norm(m[0])) > near(m[1]).count(norm(m[0]))]
    miss_c = [m for m in miss_c if norm(m[0]) not in tight(m[1])]
    bad = [l for l in late if l[0] > 0.25]
    if bad: fails.append(f'CAPTION TIMING: {len(bad)} word(s) shown more than 0.25 s from when spoken, worst "{max(bad)[1]}" at {max(bad)[2]} s ({max(bad)[0]} s off)')
    if miss_a: fails.append(f'SPOKEN BUT NOT CAPTIONED: {miss_a}')
    if miss_c: fails.append(f'CAPTIONED BUT NOT HEARD: {miss_c}')

    # repeated words, heard in short isolated windows
    reps, t0 = set(), 0.0
    while t0 < content - 0.5:
        tw = decode(rec, x[int(t0 * SR):int(min(content, t0 + 2.5) * SR)], t0); ws = [norm(w[0]) for w in tw]
        for k in range(1, len(ws)):
            if ws[k] and ws[k] == ws[k - 1] and ws[k] not in FILL: reps.add((ws[k], round(tw[k][1], 1)))
        t0 += 1.25
    if reps: notes.append(f'REPEATED WORDS, a stammer or on purpose: {sorted(reps, key=lambda r: r[1])}')

    rep = {'file': out.name, 'pass': not fails, 'fails': fails, 'notes': notes, 'heard': ' '.join(w[0] for w in A),
           'first': A[0][0], 'last': lastA[0], 'worst_caption_offset_s': max([l[0] for l in late], default=0)}
    print(('PASS  ' if not fails else 'FAIL  ') + out.name)
    for f in fails: print('   x', f)
    for n in notes: print('   ?', n)
    print(f'   opens "{rep["first"]}", ends "{rep["last"]}", worst caption offset {rep["worst_caption_offset_s"]} s')
    if a.report: json.dump(rep, open(a.report, 'w'), indent=1)
    return 0 if not fails else 1


if __name__ == '__main__': sys.exit(main())
