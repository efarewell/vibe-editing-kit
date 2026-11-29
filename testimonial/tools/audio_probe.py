import os
import json, sys, numpy as np, soundfile as sf
X, SR = sf.read(os.path.join((os.environ.get('WORK') or sys.exit('Set WORK to the folder with the interview wav and words')), os.path.splitext(os.environ.get('TESTIMONIALS', 'TESTIMONIALS.mp4'))[0] + '.wav'), dtype='float32')
W = json.load(open(os.path.join((os.environ.get('WORK') or sys.exit('Set WORK to the folder with the interview wav and words')), os.path.splitext(os.environ.get('TESTIMONIALS', 'TESTIMONIALS.mp4'))[0] + '.words.json')))
HOP = 0.05
def env(a, b):
    i, j = int(a*SR), int(b*SR); x = X[i:j]
    n = int(HOP*SR); k = len(x)//n
    r = np.sqrt((x[:k*n].reshape(k, n)**2).mean(1) + 1e-12)
    return 20*np.log10(r)
def probe(a, b, label=''):
    e = env(a, b); ws = [w for w in W if w['e'] > a and w['s'] < b]
    ref = np.percentile(env(a-5, b+5), 90)
    print(f'=== {label} [{a:.2f}-{b:.2f}] speech ref(p90)={ref:.1f}dB')
    print('  words:', ' '.join(f"{w['w']}[{w['s']:.2f}-{w['e']:.2f}]" for w in ws))
    # loud frames not inside any word
    t = a + np.arange(len(e))*HOP
    inword = np.array([any(w['s']-0.04 <= x <= w['e']+0.04 for w in ws) for x in t])
    loud = e > ref - 18
    runs, cur = [], None
    for x, l, iw in zip(t, loud, inword):
        if l and not iw:
            cur = [x, x+HOP] if cur is None else [cur[0], x+HOP]
        elif cur: runs.append(cur); cur = None
    if cur: runs.append(cur)
    runs = [r for r in runs if r[1]-r[0] >= 0.1]
    for r in runs:
        seg = e[int((r[0]-a)/HOP):int((r[1]-a)/HOP)]
        print(f'  UNTRANSCRIBED SOUND {r[0]:.2f}-{r[1]:.2f} ({r[1]-r[0]:.2f}s) peak {seg.max()-ref:+.1f}dB vs speech')
if __name__ == '__main__':
    for arg in sys.argv[1:]:
        lab, a, b = arg.split(':'); probe(float(a), float(b), lab)

def fine(a, b, hop=0.01):
    i, j = int(a*SR), int(b*SR); x = X[i:j]; n = int(hop*SR); k = len(x)//n
    return 20*np.log10(np.sqrt((x[:k*n].reshape(k, n)**2).mean(1) + 1e-12))

def quiet_point(a, b, ref, below=26, minlen=0.04):
    """Earliest/quietest point in [a,b]: center of the longest run below ref-below dB (fallback: min)."""
    e = fine(a, b); thr = ref - below
    q = e < thr; best = None; i = 0
    while i < len(q):
        if q[i]:
            j = i
            while j < len(q) and q[j]: j += 1
            if best is None or j - i > best[1] - best[0]: best = (i, j)
            i = j
        else: i += 1
    if best and (best[1]-best[0])*0.01 >= minlen:
        return a + (best[0]+best[1])/2*0.01, (best[1]-best[0])*0.01, float(e[best[0]:best[1]].max())
    k = int(np.argmin(e)); return a + k*0.01, 0.0, float(e[k])

def onset(a, b, ref, above=22):
    """First 10ms frame in [a,b] rising above ref-above dB (start of a word)."""
    e = fine(a, b); k = np.argmax(e > ref - above)
    return a + k*0.01 if e[k] > ref - above else None

def offset(a, b, ref, below=26):
    """Last 10ms frame in [a,b] above ref-below dB (end of a word)."""
    e = fine(a, b); idx = np.where(e > ref - below)[0]
    return a + (idx[-1]+1)*0.01 if len(idx) else None
