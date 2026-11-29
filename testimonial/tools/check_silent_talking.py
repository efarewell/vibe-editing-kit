import os
"""No-silent-talking check: every A-roll frame on screen must have its speaker's source audio in the mix,
or be genuinely silent in the source. Usage: check_silent_talking.py edl.json h|v"""
import json, sys, numpy as np, soundfile as sf
X, SR = sf.read(os.path.join((os.environ.get('WORK') or sys.exit('Set WORK to the folder with the interview wav and words')), os.path.splitext(os.environ.get('TESTIMONIALS', 'TESTIMONIALS.mp4'))[0] + '.wav'), dtype='float32')
def env(a, b, hop=0.02):
    i, j = int(a*SR), int(b*SR); x = X[i:j]; n = int(hop*SR); k = len(x)//n
    return 20*np.log10(np.sqrt((x[:k*n].reshape(k, n)**2).mean(1) + 1e-12)) if k else np.array([])
REF = float(np.percentile(env(0, len(X) / SR), 90))
e = json.load(open(sys.argv[1])); o = sys.argv[2]; FPS = e['fps']
pieces = [(v['src_in'], v['src_out'], v['t']) for v in e['voice']]
bad = 0; t = 0.0
for s in e[o]:
    d = s['frames'] / FPS
    if s.get('kind') == 'aroll' or s['src'] == os.environ.get('TESTIMONIALS', 'TESTIMONIALS.mp4'):
        a, b = s['ss'], s['ss'] + d
        # timeline->source must match a voice piece where the voice is placed at the same timeline time
        uncovered = []
        cur = a
        for pa, pb, pt in sorted(pieces):
            # this piece is audible at timeline [pt, pt+(pb-pa)] from source [pa,pb]; it covers our visible
            # source only if it is the SAME moment (aligned) -> source offset matches timeline offset
            if abs((pt - t) - (pa - a)) > 0.03: continue
            lo, hi = max(a, pa), min(b, pb)
            if hi > lo: uncovered.append((lo, hi))
        # visible source minus covered parts
        gaps, cur = [], a
        for lo, hi in sorted(uncovered):
            if lo > cur + 0.02: gaps.append((cur, lo))
            cur = max(cur, hi)
        if b > cur + 0.02: gaps.append((cur, b))
        for ga, gb in gaps:
            en = env(ga, gb)
            loud = (en > REF - 26).sum() * 0.02
            if loud >= 0.06:
                bad += 1
                print(f"  {int(t//60)}:{t%60:05.2f} {s['tag']}: {loud:.2f}s of source speech on screen but not in the mix (src {ga:.2f}-{gb:.2f})")
    t += d
print('silent-talking issues:', bad)
