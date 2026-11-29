#!/usr/bin/env python3
"""edl_engine.py - the testimonial edit engine. Part of the Vibe Editing Kit by Eric Farewell.

The edit is written as a plan (see edl_plan_example.py): the voice pieces, the b-roll library and
the cuts. This engine turns a plan into edit lists the renderer reads, and enforces the rules that
make a testimonial video hold together:

- voice segments are lists of source pieces, so stumbles, bleed, dead air and throat clears are cut out
- gaps between speakers only ever show a side that is SILENT in the source (no silent talking)
- jump cuts that stay on a face alternate framing (a punch-in), so they read as a second camera
- b-roll is slowed only while it stays smooth, Live Photos use their steadiest window,
  and a sliver of face under half a second is absorbed into the b-roll beside it
- captions come from the intended text, timed against the assembled audio

Settings come from the environment: WORK (folder holding the interview's wav, words, qc.json,
srcmeta.json, live_set.json), TESTIMONIALS (interview file name, default TESTIMONIALS.mp4), ASR_MODEL.
"""
import json, os, re, sys
from pathlib import Path
import numpy as np, soundfile as sf

REPO = Path(__file__).resolve().parent.parent.parent
FPS = 24000 / 1001
WORK = os.environ.get('WORK') or sys.exit('Set WORK to the folder holding the interview wav, words, qc.json, srcmeta.json and live_set.json')
INTERVIEW = os.environ.get('TESTIMONIALS', 'TESTIMONIALS.mp4')
_stem = Path(INTERVIEW).stem
W = json.load(open(f'{WORK}/{_stem}.words.json'))
QC = json.load(open(f'{WORK}/qc.json'))
META = json.load(open(f'{WORK}/srcmeta.json'))
LIVE = set(json.load(open(f'{WORK}/live_set.json')))
AUD, SR = sf.read(f'{WORK}/{_stem}.wav', dtype='float32')
norm = lambda s: re.sub(r"[^a-z0-9']", "", s.lower())

# set by setup(): the plan's own data
SEG, SUB, TEMPO, B, STILL, STAB, FIT, SRC_FPS = {}, {}, {}, {}, {}, set(), set(), {}
STILL_NAT, GRADE, CAMGRADE, SPEECH_REF = 3.0, None, None, -30.0
speaker_cx = lambda t: 0.5
default_fps = lambda f: FPS
grade_of = lambda f: None


def setup(speech_window=None, **plan):
    """hand the engine a plan's data. Required: SEG, SUB, B. Optional: TEMPO, STILL, STILL_NAT, STAB, FIT,
    GRADE, CAMGRADE, SRC_FPS, speaker_cx(t), default_fps(file), grade_of(file).
    speech_window=(start, end) limits which part of the interview sets the speech level; default is all of it."""
    for k in ('SEG', 'SUB', 'B'):
        if k not in plan: sys.exit(f'setup() needs {k}')
    globals().update(plan)
    a, b = speech_window or (0, len(AUD) / SR)
    globals()['SPEECH_REF'] = float(np.percentile(_env(a, b), 90))


tempo_of = lambda s, k: TEMPO.get((s, k), 1.0)
plen = lambda s, k: (SEG[s][k][1] - SEG[s][k][0]) / tempo_of(s, k)
seg_len = lambda s: sum(plen(s, k) for k in range(len(SEG[s])))

def _env(a, b, hop=0.02):
    i, j = max(0, int(a * SR)), int(b * SR); x = AUD[i:j]; n = int(hop * SR); k = len(x) // n
    if k == 0: return np.array([-90.0])
    return 20 * np.log10(np.sqrt((x[:k * n].reshape(k, n) ** 2).mean(1) + 1e-12))

def quiet_len(src, direction, limit):
    """How long the source stays silent starting at `src`, going forward (+1) or backward (-1)."""
    if direction > 0: e = _env(src, src + limit)
    else: e = _env(src - limit, src)[::-1]
    loud = np.where(e > SPEECH_REF - 26)[0]
    return limit if len(loud) == 0 else loud[0] * 0.02

def words_in(seg):
    out = []
    for a, b in SEG[seg]:
        out += [w for w in W if a - 0.1 <= w['s'] < b - 0.05]
    return out

def src_to_off(seg, src):
    """Source time -> offset inside the (piecewise) segment. Times in a removed gap snap to the next piece."""
    off = 0.0
    for k, (a, b) in enumerate(SEG[seg]):
        if src < a: return off
        if src <= b: return off + (src - a) / tempo_of(seg, k)
        off += plen(seg, k)
    return off

def src_of(seg, phrase, edge='start'):
    ws = words_in(seg); p = [norm(x) for x in phrase.split()]
    N = [norm(w['w']) for w in ws]
    for i in range(len(N) - len(p) + 1):
        if N[i:i + len(p)] == p:
            if edge == 'start': return ws[i]['s'] - 0.08
            j = i + len(p)
            return ws[j]['s'] - 0.08 if j < len(ws) else SEG[seg][-1][1]
    raise ValueError(f'{phrase!r} not in {seg}')


def src_fps(f):
    if f in QC and 'fps_avg' in QC[f]: return QC[f]['fps_avg']
    return SRC_FPS[f] if f in SRC_FPS else default_fps(f)

def pick_ss(f, need, default=0.1):
    """Steadiest window of length `need` inside a Live Photo (QC samples at 8fps), skipping the first 0.15s."""
    q = QC.get(f)
    if not q or 'per_sample' not in q: return default
    mag = np.array(q['per_sample']['mag']); dur = META[f]['dur']
    best, bss = None, default
    for k in range(0, len(mag)):
        ss = k / 8
        if ss < 0.15 or ss + need > dur - 0.05: continue
        seg = mag[k:k + int(np.ceil(need * 8))]
        if len(seg) == 0: continue
        score = float(seg.mean() + 0.5 * seg.max())
        if best is None or score < best: best, bss = score, ss
    return round(bss, 3)

def min_fps(f):
    """Judder from slow motion only shows when things move: near-static clips may go lower."""
    m = QC.get(f, {}).get('motion_mean')
    return 16.0 if (m is not None and m < 1.0) else 23.0

def bshot(name, dur):
    f, ss, ln, sp, cx, cy = B[name]
    need = dur * sp
    if need > ln + 0.01:                       # stretch to fit, but never below a smooth frame rate
        sp2 = ln / dur
        if src_fps(f) * sp2 < min_fps(f):
            raise ValueError(f'{name}: {dur:.2f}s needs speed {sp2:.2f} -> {src_fps(f)*sp2:.1f}fps (< {min_fps(f)})')
        sp, need = sp2, ln
    if ss is None:
        ss = pick_ss(f, need)
    sh = {'src': f, 'ss': round(ss, 3), 'dur': dur, 'speed': round(sp, 4), 'cx': cx, 'cy': cy, 'tag': name,
          'kind': 'live' if f in LIVE else 'video'}
    if name in STAB: sh['stab'] = True
    g = grade_of(f)                               # the plan says which grade each file gets, so every camera matches
    if g: sh['grade'] = g
    return sh

def fill(a, b, names):
    """Cover timeline [a,b] with b-roll. Items: name or (name, seconds). Unpinned items share the rest
    in proportion to their natural length; a clip may be slowed only down to fps*speed >= 23."""
    total = b - a
    fixed = sum(n[1] for n in names if isinstance(n, tuple))
    free = [n for n in names if not isinstance(n, tuple)]
    nat = {n: (STILL_NAT if n in STILL else B[n][2] / B[n][3]) for n in free}
    rest = total - fixed
    durs = []
    for n in names:
        if isinstance(n, tuple): durs.append((n[0], n[1]))
        else: durs.append((n, rest * nat[n] / sum(nat.values())))
    out, t = [], a
    for k, (n, d) in enumerate(durs):
        if k == len(durs) - 1: d = b - t
        out.append((t, t + d, still_shot(n, d) if n in STILL else bshot(n, d))); t += d
    return out

def still_shot(name, dur):
    f, cx, cy = STILL[name]
    sh = {'src': f, 'ss': 0.0, 'dur': dur, 'speed': 1.0, 'cx': cx, 'cy': cy, 'tag': name, 'kind': 'still',
          'push': 0.04, 'grade': GRADE}
    if name in FIT: sh['fit'] = True
    return sh

# ---------------------------------------------------------------- the cut
class Cut:
    def __init__(self):
        self.voice = []     # (seg, timeline_start, gap_side)
        self.ov = {'h': [], 'v': []}
        self.amb = []
        self.amb_follow = []    # (b-roll tag, gain_db): use that shot's own source audio, frame-synced
        self.open_fade = {}     # orientation -> seconds of fade up from black on the first shot
        self.t = 0.0
    def say(self, seg, gap=0.0):
        """Place a segment after a breathing gap. The gap shows whichever speaker is silent in the source
        (outgoing post-roll or incoming pre-roll); if neither is, the gap shrinks to what is silent."""
        side = None
        if self.voice and gap > 0:
            prev = self.voice[-1][0]
            q_post = quiet_len(SEG[prev][-1][1], +1, gap)
            q_pre = quiet_len(SEG[seg][0][0], -1, gap)
            if q_post >= gap - 1e-6: side = 'post'
            elif q_pre >= gap - 1e-6: side = 'pre'
            else:
                side = 'post' if q_post >= q_pre else 'pre'
                gap = max(q_post, q_pre, 0.0)
        self.t += gap
        self.voice.append((seg, self.t, side)); a = self.t
        self.t += seg_len(seg)
        return a
    def tl(self, seg, phrase, edge='start'):
        for s, t0, _ in self.voice:
            if s == seg: return t0 + src_to_off(seg, src_of(seg, phrase, edge))
        raise KeyError(seg)
    def piece_start(self, seg, k):
        for s, t0, _ in self.voice:
            if s == seg: return t0 + sum(plen(seg, j) for j in range(k))
        raise KeyError(seg)
    def broll(self, a, b, h, v):
        self.ov['h'] += fill(a, b, h)
        if v: self.ov['v'] += fill(a, b, v)
    def still(self, a, b, name):
        for o in ('h', 'v'): self.ov[o].append((a, b, still_shot(name, b - a)))
    def vroll(self, a, b, v):
        self.ov['v'] += fill(a, b, v)
    def vstill(self, a, b, name):
        self.ov['v'].append((a, b, still_shot(name, b - a)))
    def ambience(self, src, ss, t, dur, gain_db, fade=0.4):
        self.amb.append({'src': src, 'ss': round(ss, 3), 't': round(t, 3), 'dur': round(dur, 3),
                         'gain_db': gain_db, 'fade': fade})

    def aroll_spans(self):
        """Timeline spans of A-roll with their source mapping: (a, b, seg, src_at_a, piece_idx)."""
        spans = []
        V = sorted(self.voice, key=lambda z: z[1])
        for i, (s, t0, side) in enumerate(V):
            t = t0
            for k, (pa, pb) in enumerate(SEG[s]):
                spans.append((t, t + plen(s, k), s, pa, k, tempo_of(s, k))); t += plen(s, k)
            if i + 1 < len(V):                       # the gap after this segment
                ns, nt0, nside = V[i + 1]
                if nt0 > t + 1e-6:
                    if nside == 'pre':
                        spans.append((t, nt0, ns, SEG[ns][0][0] - (nt0 - t), 0, 1.0))
                    else:
                        spans.append((t, nt0, s, SEG[s][-1][1], len(SEG[s]) - 1, 1.0))
        return spans

    def shots(self, orient, end):
        cuts = sorted(self.ov[orient], key=lambda x: x[0])
        spans = self.aroll_spans()
        base_zoom, punch_zoom = (1.12, 1.32) if orient == 'h' else (1.0, 1.2)
        def aroll(a, b):
            out = []
            for sa, sb, s, src0, k, tp in spans:
                x, y = max(a, sa), min(b, sb)
                if y - x <= 1e-6: continue
                src = src0 + (x - sa) * tp
                punch = k % 2 == 1
                out.append((x, y, {'src': INTERVIEW, 'ss': round(src, 3), 'dur': y - x, 'speed': tp,
                                   'cx': speaker_cx(src), 'cy': .40 if punch else .42,
                                   'zoom': punch_zoom if punch else base_zoom, 'tag': f'A:{s}#{k}', 'kind': 'aroll', 'grade': CAMGRADE}))
            # A-roll beyond the last voice (should be covered by b-roll / still)
            if out and out[-1][1] < b - 1e-6 or not out:
                last = spans[-1]
                x = out[-1][1] if out else a
                out.append((x, b, {'src': INTERVIEW, 'ss': round(last[3] + (x - last[0]), 3), 'dur': b - x,
                                   'speed': 1.0, 'cx': speaker_cx(last[3]), 'cy': .42, 'zoom': base_zoom,
                                   'tag': f'A:{last[2]}#post', 'kind': 'aroll', 'grade': CAMGRADE}))
            return out
        out, t = [], 0.0
        for a, b, sh in cuts:
            if a < t:
                sh = dict(sh); sh['ss'] = round(sh['ss'] + (t - a) * sh['speed'], 3); a = t
            if a > t + 0.02: out += aroll(t, a)
            elif a > t: a = t
            out.append((a, b, sh)); t = b
        if t < end - 0.02: out += aroll(t, end)
        # absorb A-roll slivers (< 0.5s) into the neighbouring b-roll, preferring the previous shot
        changed = True
        while changed:
            changed = False
            for i, (a, b, sh) in enumerate(out):
                if sh['kind'] != 'aroll' or b - a >= 0.5: continue
                prev = out[i - 1] if i > 0 else None
                nxt = out[i + 1] if i + 1 < len(out) else None
                if prev and prev[2]['kind'] == 'still':
                    pa, pb, psh = prev
                    out[i - 1] = (pa, b, still_shot(psh['tag'], b - pa)); del out[i]; changed = True; break
                if prev and prev[2]['kind'] in ('video', 'live') and prev[2]['tag'] in B:
                    pa, pb, psh = prev
                    try:
                        nsh = bshot(psh['tag'], b - pa)
                        if B[psh['tag']][1] is not None: nsh['ss'] = psh['ss']
                        out[i - 1] = (pa, b, nsh); del out[i]; changed = True; break
                    except ValueError:
                        pass
                if nxt and nxt[2]['kind'] in ('video', 'live', 'still'):
                    na, nb, nsh = nxt
                    nsh = dict(nsh); nsh['ss'] = round(max(0, nsh['ss'] - (b - a) * nsh['speed']), 3); nsh['dur'] = nb - a
                    out[i + 1] = (a, nb, nsh); del out[i]; changed = True; break
        merged = []
        for a, b, sh in out:
            if merged:
                pa, pb, psh = merged[-1]
                if (psh['kind'] == sh['kind'] == 'aroll' and psh['zoom'] == sh['zoom'] and psh['speed'] == sh['speed']
                        and abs(psh['ss'] + (pb - pa) * psh['speed'] - sh['ss']) < 0.02):
                    psh = dict(psh); psh['dur'] = b - pa; merged[-1] = (pa, b, psh); continue
            merged.append((a, b, sh))
        return merged

def frames(shots):
    res = []
    for a, b, sh in shots:
        fa, fb = round(a * FPS), round(b * FPS)
        if fb - fa <= 0: continue
        sh = dict(sh); sh['frames'] = fb - fa; sh['t'] = round(fa / FPS, 3); sh['dur'] = round((fb - fa) / FPS, 4)
        res.append(sh)
    return res

def voice_out(cut):
    out = []
    for s, t0, _ in cut.voice:
        t = t0
        for k, (a, b) in enumerate(SEG[s]):
            d = {'seg': s, 'piece': k, 'src_in': a, 'src_out': b, 't': round(t, 3)}
            if tempo_of(s, k) != 1.0: d['tempo'] = tempo_of(s, k)
            out.append(d); t += plen(s, k)
    return out

_REC = None
def _asr_words(x):
    """Word start times (s) for a mono 16k buffer, via the same Parakeet model used for transcription."""
    global _REC
    if _REC is None:
        import sherpa_onnx
        M = os.environ.get('ASR_MODEL') or str(REPO / 'models' / 'sherpa-onnx-nemo-parakeet-tdt-0.6b-v2-int8')
        M = M.rstrip('/') + '/'
        _REC = sherpa_onnx.OfflineRecognizer.from_transducer(encoder=M + 'encoder.int8.onnx', decoder=M + 'decoder.int8.onnx',
            joiner=M + 'joiner.int8.onnx', tokens=M + 'tokens.txt', model_type='nemo_transducer', num_threads=2)
    st = _REC.create_stream(); st.accept_waveform(SR, x); _REC.decode_stream(st)
    words = []
    for tk, t in zip(st.result.tokens, st.result.timestamps):
        if tk.startswith(' ') or not words: words.append([tk.strip(), t])
        else: words[-1][0] += tk
    return words

def assembled(seg, pad=0.3):
    """The segment exactly as the mix plays it (pieces back to back, short fades), with silence padding."""
    parts = [np.zeros(int(pad * SR), np.float32)]
    for k, (a, b) in enumerate(SEG[seg]):
        x = AUD[int(a * SR):int(b * SR)].copy(); tp = tempo_of(seg, k)
        if tp != 1.0:   # resample is close enough for caption timing (pitch shift does not matter to ASR)
            x = np.interp(np.arange(0, len(x), tp), np.arange(len(x)), x).astype(np.float32)
        n = int(0.012 * SR); x[:n] *= np.linspace(0, 1, n)
        m = int(0.04 * SR); x[-m:] *= np.linspace(1, 0, m); parts.append(x)
    parts.append(np.zeros(int(pad * SR), np.float32))
    return np.concatenate(parts), pad

def aligned_words(seg, t0):
    """Caption words = the intended text (SUB), timed from ASR on the assembled audio (difflib alignment)."""
    import difflib
    x, pad = assembled(seg)
    asr = _asr_words(x)
    toks = SUB[seg].split()
    A = [norm(w) for w, _ in asr]; Bt = [norm(w) for w in toks]
    times = [None] * len(toks)
    for blk in difflib.SequenceMatcher(None, Bt, A, autojunk=False).get_matching_blocks():
        for k in range(blk.size):
            times[blk.a + k] = asr[blk.b + k][1] - pad
    # interpolate unmatched tokens between known neighbours
    known = [i for i, t in enumerate(times) if t is not None]
    L = seg_len(seg)
    for i in range(len(toks)):
        if times[i] is None:
            lo = max([k for k in known if k < i], default=None); hi = min([k for k in known if k > i], default=None)
            tl = times[lo] if lo is not None else 0.0; th = times[hi] if hi is not None else L
            il = lo if lo is not None else -1; ih = hi if hi is not None else len(toks)
            times[i] = tl + (th - tl) * (i - il) / (ih - il)
    return [[w, round(t0 + max(0.0, min(L, t)), 3)] for w, t in zip(toks, times)], len(known) / len(toks)

def subs(cut):
    out = []
    for seg, t0, _ in cut.voice:
        words, cover = aligned_words(seg, t0)
        if cover < 0.7: print(f'   ! caption alignment for {seg} only matched {cover:.0%} of words')
        out.append({'seg': seg, 't0': round(t0, 3), 'dur': round(seg_len(seg), 3), 'text': SUB[seg], 'words': words})
    return out

def resolve_amb(cut, hshots):
    amb = list(cut.amb)
    for tag, gain in cut.amb_follow:
        for s in hshots:
            if s['tag'] == tag:
                amb.append({'src': s['src'], 'ss': s['ss'], 't': s['t'], 'dur': round(s['frames'] / FPS, 3),
                            'gain_db': gain, 'fade': 0.4})
    return amb



def write(cuts):
    """write edl_<name>.json into WORK for each cut.
    cuts: {name: dict(cut=Cut, total=seconds, endcard=seconds, intro=seconds, only=None|'h'|'v', music=path|None, cta=text|None)}"""
    for name, c in cuts.items():
        cut, end, endcard = c['cut'], c['total'], c['endcard']
        hs = frames(cut.shots('h', end)) if c.get('only') != 'v' else []
        vs = frames(cut.shots('v', end)) if c.get('only') != 'h' else []
        for o, sl in (('h', hs), ('v', vs)):
            if o in cut.open_fade and sl: sl[0]['fade_in'] = cut.open_fade[o]
        d = {'fps': FPS, 'total': round(end, 3), 'endcard': round(endcard, 3), 'intro': c['intro'],
             'voice': voice_out(cut), 'amb': resolve_amb(cut, hs or vs), 'subs': subs(cut), 'h': hs, 'v': vs}
        if c.get('music'): d['music'] = c['music']
        if c.get('cta'): d['cta'] = c['cta']
        json.dump(d, open(f'{WORK}/edl_{name}.json', 'w'), indent=1)
        print(name, 'total', round(end, 2), 'endcard', round(endcard, 2), 'shots h', len(d['h']), 'v', len(d['v']),
              'frames', sum(s['frames'] for s in d['h']), sum(s['frames'] for s in d['v']), round(end * FPS))
        for s, t0, side in cut.voice: print(f'   {s:5s} @ {t0:7.2f}  ({seg_len(s):.2f}s) gap-side={side}')
