#!/usr/bin/env python3
"""audit_edit.py - tidy a cut the way a careful editor would. Part of Vibe Video by Eric Farewell.

    python3 audit_edit.py --ep <episode folder> [--section N] [--remove a-b ...] [--dry]

Run it after `plan`, and again after any batch of edits. It works on the edit list, so nothing renders.

  1. removes the footage ranges you pass with --remove a-b (pauses at the open, asides)
  2. cuts fillers and coughs the transcript caught ("um", "uh", "*cough*") when the person holding the
     floor says them in their own pause and nobody talks over them
  3. gives back a cutaway that shows a listener saying nothing (8 seconds or less, no speech from them)
     to the neighbouring camera
  4. deletes camera flicker: a shot under half a second with no word starting inside it
  5. covers a jump on the same camera across a cut with about two seconds of the wide

--dry prints the report and changes nothing. Every change is saved in the edit history, so `undo` works.
--remove takes footage times in seconds, not proof times. `context --at <proof time>` prints both.

It can't hear. Coughs and throat clears that the transcript missed are found by sound (reference/audio.md),
and a cutaway is only kept by a reaction you have looked at.
"""
import argparse, json, re, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
import longform as L

FILLER = re.compile(r"^\*?(u+m+|u+h+|h+m+|m+|e+r+m*|ah+)[\.,!?…\-]*\*?$", re.I)
COUGH = re.compile(r"cough|clears|throat", re.I)


def merged_words(ep, T):
    """words with bleed duplicates dropped: keep a word only if its speaker's turn covers it"""
    W = sorted(ep.load('words', []), key=lambda x: x[0])
    turns = T['turns']
    def active(spk, t):
        return any(s - 0.25 <= t <= e + 0.25 for s, e in turns.get(spk, []))
    return [w for w in W if active(w[2], (w[0] + w[1]) / 2)]


def talking(turns, spk, a, b):
    return sum(max(0.0, min(e, b) - max(s, a)) for s, e in turns.get(spk, []))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--ep', required=True); ap.add_argument('--section', type=int, default=1)
    ap.add_argument('--remove', action='append', default=[])
    ap.add_argument('--no-fillers', action='store_true'); ap.add_argument('--dry', action='store_true')
    ap.add_argument('--wide-cover', type=float, default=2.0)
    a = ap.parse_args()
    ep = L.Ep(a.ep, a.section); sec = ep.need_section(); T = ep.load('turns')
    edl = L.load_edl(ep); shots = edl['shots']; wide = sec.get('wide')
    names = list(sec['speakers']); cam_of = {k: sec['speakers'][k].get('cam') or wide for k in names}
    owner = {v: k for k, v in cam_of.items()}
    rep = []
    L0 = L.out_len(edl)

    # 1. explicit removals
    for r in a.remove:
        x, y = map(float, r.split('-'))
        shots = L.remove_range(shots, x, y); rep.append(f'removed {x:.2f}-{y:.2f} ({y - x:.1f}s, explicit)')

    # 2. fillers and coughs
    covers = []
    if not a.no_fillers:
        W = merged_words(ep, T)
        for i, (s, e, spk, t) in enumerate(W):
            tt = t.strip()
            if not (FILLER.match(tt) or COUGH.search(tt)): continue
            if not any(sh['s'] <= s < sh['e'] for sh in shots): continue
            prev = max([w[1] for w in W[:i] if w[1] <= s + 0.05] or [s - 1.0])
            nxt = min([w[0] for w in W[i + 1:] if w[0] >= e - 0.05] or [e + 1.0])
            if s - prev < 0.10 or nxt - e < 0.10: continue      # glued to speech: leave it
            x, y = prev + 0.12, nxt - 0.12
            if y - x < 0.25: continue
            others = [k for k in names if k != spk]
            if any(talking(T['turns'], k, x, y) > 0.15 for k in others): continue
            shots = L.remove_range(shots, x, y); covers.append(x)
            rep.append(f'cut "{tt}" ({spk}) {x:.2f}-{y:.2f}')

    # 3. no-earned-reaction cutaways
    def fix_reactions(shots):
        n = 0
        for i, sh in enumerate(shots):
            o = owner.get(sh['cam'])
            if not o or sh['cam'] == wide or sh['e'] - sh['s'] > 8.0: continue
            if talking(T['turns'], o, sh['s'], sh['e']) >= 0.3: continue
            p = shots[i - 1]['cam'] if i > 0 else None; q = shots[i + 1]['cam'] if i + 1 < len(shots) else None
            new = p if p and p != sh['cam'] else (q if q and q != sh['cam'] else wide)
            if p and q and p == q: new = p
            sh['cam'] = new; n += 1
        return n
    n3 = fix_reactions(shots)
    if n3: rep.append(f'{n3} cutaway(s) with no reaction moved to the neighbouring camera')

    def tidy(shots):
        tmp = {'shots': [dict(s) for s in shots]}
        out = []
        for s in sorted(tmp['shots'], key=lambda s: s['s']):
            if out and out[-1]['cam'] == s['cam'] and abs(out[-1]['e'] - s['s']) < 1e-3: out[-1]['e'] = s['e']
            else: out.append(s)
        return out

    # 4 + 5 loop: flicker and same-camera jumps
    W2 = sorted(ep.load('words', []), key=lambda x: x[0])
    for it in range(4):
        shots = tidy(shots); changed = 0
        # flicker
        keep = []
        for i, sh in enumerate(shots):
            d = sh['e'] - sh['s']
            if d < 0.5:
                has_word = any(sh['s'] <= w[0] < sh['e'] for w in W2)
                if not has_word:
                    rep.append(f'deleted {d:.2f}s flicker shot {sh["cam"]} at {sh["s"]:.2f}'); changed += 1; continue
                if keep and abs(keep[-1]['e'] - sh['s']) < 1e-3: sh['cam'] = keep[-1]['cam']; changed += 1
                elif i + 1 < len(shots) and abs(shots[i + 1]['s'] - sh['e']) < 1e-3: sh['cam'] = shots[i + 1]['cam']; changed += 1
            keep.append(sh)
        shots = tidy(keep)
        # same-camera jump cuts
        for i in range(1, len(shots)):
            p, q = shots[i - 1], shots[i]
            if p['cam'] == q['cam'] and q['s'] - p['e'] > 0.2:
                cover = min(a.wide_cover, q['e'] - q['s'])
                if q['cam'] == wide:
                    # already on the wide: cut to whoever speaks next instead
                    spk = max(names, key=lambda k: talking(T['turns'], k, q['s'], q['s'] + 3))
                    newcam = cam_of[spk]
                else: newcam = wide
                if q['e'] - q['s'] - cover < 2.5: cover = q['e'] - q['s']
                if q['s'] + cover < q['e']:
                    shots = shots[:i] + [{**q, 'e': q['s'] + cover, 'cam': newcam}, {**q, 's': q['s'] + cover}] + shots[i + 1:]
                else:
                    shots[i] = {**q, 'cam': newcam}
                rep.append(f'jump cut at {p["e"]:.2f}->{q["s"]:.2f} on {q["cam"]}: {cover:.1f}s of {newcam} over it'); changed += 1
                break
        if not changed: break
    shots = tidy(shots)
    n3 = fix_reactions(shots); shots = tidy(shots)

    edl['shots'] = shots
    wides = [s for s in shots if s['cam'] == wide]
    L1 = L.out_len(edl)
    gaps = []
    acc = 0.0; last = None
    for s in shots:
        if s['cam'] == wide:
            if last is not None: gaps.append(acc - last)
            last = acc + (s['e'] - s['s'])
        acc += s['e'] - s['s']
    print('\n'.join(rep))
    print(f'length {L.tc(L0)} -> {L.tc(L1)}, {len(shots)} shots, {len(wides)} wides, '
          f'average gap between wides {sum(gaps) / max(1, len(gaps)):.0f}s, longest {max(gaps or [0]):.0f}s')
    if not a.dry: L.save_edl(ep, edl, 'audit: ' + '; '.join(rep[:50]))


if __name__ == '__main__': main()
