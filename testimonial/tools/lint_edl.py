"""Lints an EDL against the testimonial-video rules. Usage: lint_edl.py edl.json h|v"""
import json, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
W = os.environ.get('WORK') or sys.exit('Set WORK to the folder with qc.json and live_set.json')
QC = json.load(open(f'{W}/qc.json')); LIVE = set(json.load(open(f'{W}/live_set.json')))
def lint(path, orient):
    e = json.load(open(path)); shots = e[orient]; fps = e['fps']; issues = []
    t = 0.0
    seen = {}
    for i, s in enumerate(shots):
        d = s['frames'] / fps; tag = s['tag']; src = s['src']; kind = s.get('kind')
        stamp = f"{int(t//60)}:{t%60:05.2f}"
        if kind in ('live', 'video', 'still'):
            key = (src, round(s['ss'] / 3))   # same source within ~3s = same moment
            if src in LIVE or kind == 'still': key = (src,)
            if key in seen: issues.append(f"{stamp} REPEAT {tag} (first at {seen[key]})")
            seen.setdefault(key, stamp)
            q = QC.get(src, {})
            if q.get('fps_avg') and q['fps_avg'] < 20: issues.append(f"{stamp} LOWFPS source {tag} {q['fps_avg']}")
            if 'per_sample' in q and kind == 'live' or 'per_sample' in q and kind == 'video':
                import numpy as np
                mag = np.array(q['per_sample']['mag']); a0 = int(s['ss'] * 8); a1 = max(a0 + 2, int((s['ss'] + d * s.get('speed', 1)) * 8))
                w = mag[a0:a1]
                if len(w) > 1 and (np.abs(np.diff(w)).mean() > 1.5 or w.max() > 6.5):
                    issues.append(f"{stamp} SHAKY {tag} (window max {w.max():.1f}, dmean {np.abs(np.diff(w)).mean():.2f})")
            if q.get('sharp_p75') and q['sharp_p75'] < 350: issues.append(f"{stamp} SOFT {tag}")
            if q.get('fps_avg') and kind != 'still':
                eff = q['fps_avg'] * s.get('speed', 1)
                if eff < (16 if q.get('motion_mean', 9) < 1 else 23): issues.append(f"{stamp} JUDDER {tag} eff {eff:.1f}fps")
        if kind != 'aroll' and d < 1.2 and kind != 'still': issues.append(f"{stamp} SHORT {tag} {d:.2f}s")
        if kind == 'aroll' and d < 0.5: issues.append(f"{stamp} AROLL-SLIVER {tag} {d:.2f}s")
        if i and kind == 'live' and shots[i-1].get('kind') == 'live':
            issues.append(f"{stamp} LIVE-LIVE {shots[i-1]['tag']} -> {tag}")
        if i and kind in ('live','video') and shots[i-1].get('kind') in ('live','video'):
            a, b = shots[i-1]['tag'], tag
            if a.rstrip('0123456789_hv') == b.rstrip('0123456789_hv') and a.split('_')[0] == b.split('_')[0]:
                issues.append(f"{stamp} SAME-SCENE-BACK-TO-BACK {a} -> {b}")
        t += d
    return issues
if __name__ == '__main__':
    for x in lint(sys.argv[1], sys.argv[2]): print(x)
    print('lint done')
