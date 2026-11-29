#!/usr/bin/env python3
"""Chunked, more-robust alternative to `reel.py align`.

Aligns each ~25s transcription chunk against its own short audio slice
instead of forcing one giant linear grammar over the whole clip. If a
chunk's own alignment fails outright, it is recursively bisected (by
estimated word-count proportion -- first at sentence boundaries, then,
once down to a single run-on sentence, at the word level) and each
half is retried on its own, so a single bad word only breaks its own
few-second span -- not a whole 25s chunk -- before falling back to
even spacing.

Usage: align_chunked.py <raw.txt from shared/tools/transcribe_clips.py> <video> <out_words.json> <brand.json>
"""
import json, re, subprocess, sys, os
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import reel as er

raw_path, video, out_path, brand_path = sys.argv[1:5]
pron = json.load(open(brand_path)).get('pronunciations', {}) if brand_path != '-' else {}

text = open(raw_path).read()
chunks = re.findall(r'\[([\d.]+)-([\d.]+)\]\s*(.*)', text)

all_sentences = []
all_words = []
work = Path(out_path).parent
work.mkdir(parents=True, exist_ok=True)
scratch_ctr = [0]


def nwords(s):
    return len(re.findall(r"[A-Za-z0-9']+", s))


def even_fallback(units, cs, ce):
    total_w = sum(max(1, nwords(t)) for _, t in units)
    out = []
    a = cs
    for idx, t in units:
        toks = re.findall(r"[A-Za-z0-9']+[^\sA-Za-z0-9']*", t)
        if not toks:
            continue
        seg_dur = (ce - cs) * (max(1, len(toks)) / total_w) if total_w else (ce - cs) / len(units)
        dur = seg_dur / len(toks)
        for i, tok in enumerate(toks):
            ta = a + i * dur
            tb = ta + dur * 0.85
            out.append([tok, round(ta, 3), round(tb, 3), idx])
        a += seg_dur
    return out


def bisect_units(units):
    """Split a list of (orig_idx, text) units into two halves by word count.
    If there's only one unit, split its text in half at the word level
    (keeping the same orig_idx for both halves) instead."""
    if len(units) > 1:
        wc = [max(1, nwords(t)) for _, t in units]
        total = sum(wc)
        half = total / 2
        cum, split_i = 0, 1
        for i, w in enumerate(wc):
            cum += w
            if cum >= half:
                split_i = i + 1
                break
        split_i = max(1, min(split_i, len(units) - 1))
        left, right = units[:split_i], units[split_i:]
        lw, rw = sum(wc[:split_i]), sum(wc[split_i:])
        return left, right, lw / total if total else 0.5
    idx, t = units[0]
    toks = re.findall(r"[A-Za-z0-9']+[^\sA-Za-z0-9']*", t)
    if len(toks) < 2:
        return units, [], 1.0
    split_i = max(1, len(toks) // 2)
    left_t = ' '.join(toks[:split_i])
    right_t = ' '.join(toks[split_i:])
    return [(idx, left_t)], [(idx, right_t)], split_i / len(toks)


def try_align(units, cs, ce, depth=0):
    """units: list of (orig_sentence_idx, text). Try to align the joined
    text against video[cs:ce]; on failure, bisect and retry each half
    down to a floor, then fall back to even spacing."""
    lines = [t for _, t in units if t.strip()]
    if not lines:
        return []
    scratch_ctr[0] += 1
    tag = f'try{scratch_ctr[0]:03d}'
    chunk_wav = work / f'{tag}.wav'
    chunk_transcript = work / f'{tag}.txt'
    chunk_words = work / f'{tag}_words.json'
    subprocess.run(['ffmpeg', '-v', 'error', '-y', '-ss', f'{cs:.3f}', '-t', f'{max(0.05, ce - cs):.3f}',
                    '-i', str(video), '-map', '0:a:0', '-ac', '1', '-ar', '16000', str(chunk_wav)], check=True)
    chunk_transcript.write_text('\n'.join(lines))
    ok = False
    try:
        er.align(str(chunk_wav), str(chunk_transcript), str(chunk_words), pron)
        d = json.load(open(chunk_words))
        # d['words'] sentence indices are per-line (0..len(lines)-1); map back
        # to this call's real orig_sentence_idx list (same order as `lines`).
        idx_list = [idx for idx, t in units if t.strip()]
        result = [[w[0], round(w[1] + cs, 3), round(w[2] + cs, 3), idx_list[w[3]]] for w in d['words']]
        print(f'  [{"  " * depth}{cs:.1f}-{ce:.1f}s] aligned ok, {len(result)} words ({len(lines)} line(s))')
        ok = True
    except SystemExit as e:
        result = None
        print(f'  [{"  " * depth}{cs:.1f}-{ce:.1f}s] FAILED ({e})')
    for f in (chunk_wav, chunk_transcript, chunk_words):
        try: f.unlink()
        except OSError: pass
    if ok:
        return result
    total_words = sum(nwords(t) for _, t in units)
    if total_words > 1 and (ce - cs) > 1.5:
        left, right, frac = bisect_units(units)
        if not right:
            print(f'  [{"  " * depth}{cs:.1f}-{ce:.1f}s] using even-spacing fallback (unsplittable): {lines}')
            return even_fallback(units, cs, ce)
        split_t = cs + (ce - cs) * frac
        lres = try_align(left, cs, split_t, depth + 1)
        rres = try_align(right, split_t, ce, depth + 1)
        return lres + rres
    print(f'  [{"  " * depth}{cs:.1f}-{ce:.1f}s] using even-spacing fallback for: {" ".join(lines)[:80]!r}')
    return even_fallback(units, cs, ce)


for ci, (cs, ce, ctext) in enumerate(chunks):
    cs, ce = float(cs), float(ce)
    ctext = ctext.strip()
    if not ctext:
        continue
    sentences = [s.strip() for s in re.split(r'(?<=[.!?])\s+(?=[A-Z])', ctext) if s.strip()]
    if not sentences:
        continue
    base_sent_idx = len(all_sentences)
    units = [(base_sent_idx + i, s) for i, s in enumerate(sentences)]
    print(f'chunk {ci} ({cs:.1f}-{ce:.1f}s):')
    result = try_align(units, cs, ce)
    all_words.extend(result)
    all_sentences.extend(sentences)

json.dump({'video': str(video), 'sentences': all_sentences, 'words': all_words}, open(out_path, 'w'), indent=0)
print(f'TOTAL: aligned {len(all_words)} words in {len(all_sentences)} sentences -> {out_path}')
