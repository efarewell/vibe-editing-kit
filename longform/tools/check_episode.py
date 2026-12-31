#!/usr/bin/env python3
"""check_episode.py - the gate for an episode. Part of Vibe Video by Eric Farewell.

    python3 check_episode.py --ep <episode folder> [--section N]

No proof goes to the owner until this prints READY. It reads the edit list, which is what will really
play, never a summary of it.

Part 1 is measured here, from the cut, the speaker turns and the transcript:
  - a shot shorter than half a second (it reads as a flash)
  - the wrong person on screen while someone else talks
  - a cutaway to a listener who says nothing
  - a jump on the same camera across a cut
  - a long stretch without the wide
  - "um" and "uh" left in the floor-holder's own pauses
  - production talk still in the cut ("are we recording", "edit this out" ...)
  - the trailer, when there is one: its length, whole sentences, no swearing
  - the air after the last word

Part 2 is what only a look or a listen can settle. Do each one, then write what you did in
<episode>/_edit/qc/looked_s<N>.json:

  {"coughs": "...", "hum": "...", "hands_and_frame": "...", "trailer_readback": "...",
   "end": "...", "notes": "..."}

A blank or a bare "yes" does not count. Say what you looked at and what you fixed.

Lines marked x must be fixed. Lines marked ? must be looked at: some are fine, and you decide after looking.

Settings, all optional, in _edit/episode.json:
  "gate": {"trailer": true,                  fail when the episode has no trailer
           "production_talk": ["phrase"],    more phrases to refuse, in lower case
           "wide_every": 100}                seconds allowed without a wide before it is flagged
"""
import argparse, json, re, sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import longform as L

FILLER = re.compile(r"^\*?(u+m+|u+h+|e+r+m*)[\.,!?…\-]*\*?$", re.I)
SWEAR = re.compile(r"^(f+u+c+k|shit|bullshit|motherf|asshole|goddamn|bitch)", re.I)
PRODUCTION_TALK = ['are we recording', 'is this recording', 'is it recording', 'mic check', 'edit this out', 'edit that out',
                   'cut this part', 'cut that part', 'how long is this', 'how long have we been']
LOOK = {
    'coughs': 'coughs and throat clears, found by sound on every mic (a transcript hides them), each one cut or muted',
    'hum': 'every mic checked for hum or buzz',
    'hands_and_frame': "hands in every wide and the first close-ups (phones, fidgeting, drinking), and nothing of another person in anyone's close-up",
    'trailer_readback': 'the finished trailer transcribed and read cold: one story, whole sentences, no clipped starts or ends, no mouth moving in silence',
    'end': 'the last two seconds: no breath in, no cough, nothing starting, the last speaker held',
    'notes': 'every note the owner has given on this recording, checked one by one in the rendered file',
}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--ep', required=True); ap.add_argument('--section', type=int, default=1)
    a = ap.parse_args()
    ep = L.Ep(a.ep, a.section); sec = ep.need_section(); edl = L.load_edl(ep); shots = edl['shots']
    turns = (ep.load('turns') or {}).get('turns') or {}
    if not turns: sys.exit('No speaker turns yet. Run turns first.')
    words = sorted(ep.load('words', []), key=lambda w: w[0])
    gate = {**(ep.cfg.get('gate') or {}), **(sec.get('gate') or {})}
    wide = sec.get('wide'); names = list(sec['speakers'])
    owner = {sec['speakers'][k].get('cam'): k for k in names if sec['speakers'][k].get('cam')}
    fix, look = [], []

    def talk(name, x, y): return sum(max(0.0, min(e, y) - max(s, x)) for s, e in turns.get(name, []))

    # where each shot starts in the finished cut, and times as the owner's player shows them
    starts, t = [], 0.0
    for s in shots: starts.append(t); t += s['e'] - s['s']
    total, front = t, L.olen(edl)
    def at(x): return L.tc(x + front)
    def out(m):
        for s, p in zip(shots, starts):
            if s['s'] <= m < s['e']: return p + m - s['s']
    heard = [w for w in words if any(s['s'] - 0.02 <= w[0] < s['e'] for s in shots)]

    # ---- the picture
    for i, s in enumerate(shots):
        d = s['e'] - s['s']; who = owner.get(s['cam'])
        if d < 0.5: fix.append(f'{at(starts[i])} flash: a {d:.2f} s shot')
        if i and shots[i - 1]['cam'] == s['cam'] and s['s'] - shots[i - 1]['e'] > 0.2 and s['cam'] != wide:
            look.append(f'{at(starts[i])} same camera across a {s["s"] - shots[i - 1]["e"]:.1f} s cut: look at both frames, and cover it if the person visibly jumps')
        if who:
            mine = talk(who, s['s'], s['e']); theirs = max([talk(q, s['s'], s['e']) for q in names if q != who] or [0])
            if mine < 0.25 and theirs > 0.6 * d and d < 9:
                look.append(f'{at(starts[i])} on {who} for {d:.1f} s while they say nothing: keep it only if the reaction is big enough to read')
            if theirs > 2.5 and mine < 0.15 * theirs and d > 3:
                fix.append(f'{at(starts[i])} wrong person on screen: {who} for {d:.1f} s while someone else talks for {theirs:.1f} s')
    if wide:
        limit, last = float(gate.get('wide_every', 100)), 0.0
        for i, s in enumerate(shots):
            if s['cam'] == wide:
                if starts[i] - last > limit: look.append(f'{at(last)} to {at(starts[i])}: {starts[i] - last:.0f} s without the wide')
                last = starts[i] + s['e'] - s['s']

    # ---- the words
    for w in heard:
        if FILLER.match(w[3]) and not any(talk(q, w[0] - 0.2, w[1] + 0.2) > 0.2 for q in names if q != w[2]):
            look.append(f'{at(out(w[0]) or 0)} {w[2]} says "{w[3]}"')
    text = ' '.join(w[3] for w in heard).lower()
    for phrase in PRODUCTION_TALK + [p.lower() for p in gate.get('production_talk', [])]:
        if phrase in text: fix.append(f'production talk still in the cut: "{phrase}"')
    if any(SWEAR.match(w[3]) for w in heard if (out(w[0]) or 99) < 20): look.append('swearing in the first 20 seconds of the conversation')

    # ---- the trailer
    trailer = (edl.get('open') or {}).get('trailer') or []
    if trailer:
        lines = []
        for s in trailer:      # shots that run on from each other are one spoken line
            if lines and abs(lines[-1][-1]['e'] - s['s']) < 0.05: lines[-1].append(s)
            else: lines.append([s])
        secs = sum(s['e'] - s['s'] for s in trailer)
        if not 25 <= secs <= 55: fix.append(f'the trailer is {secs:.0f} s; about 30 to 50 holds a stranger')
        print('TRAILER. Read it cold, as a stranger: is it one story, and would you stay?')
        for j, line in enumerate(lines):
            x, y = line[0]['s'], line[-1]['e']; who = max(names, key=lambda k: talk(k, x, y))
            said = [w for w in words if w[2] == who and x - 0.12 <= w[0] < y - 0.05]; txt = ' '.join(w[3] for w in said)
            print(f'   {who}: {txt}')
            runs_on = j + 1 < len(lines) and lines[j + 1][0]['cam'] == line[-1]['cam'] and 0 <= lines[j + 1][0]['s'] - y < 1.5
            if said and said[-1][3][-1] not in '.?!…' and not runs_on: look.append(f'trailer line {j + 1} may not end on a finished sentence: "...{txt[-40:]}"')
            if any(SWEAR.match(w[3]) for w in said): fix.append(f'swearing in the trailer: "{txt}"')
        print()
    elif gate.get('trailer'): fix.append('no trailer: this show opens every episode with one')
    else: look.append('no trailer. Fine if the owner does not want one; otherwise build it after the cut is approved')

    # ---- the end
    if heard:
        lw = max(heard, key=lambda w: w[1]); air = shots[-1]['e'] - lw[1]
        if air < 0.5: look.append(f'only {air:.2f} s of air after the last word "{lw[3]}": about a second is right, with no breath in')
        if lw[3][-1] not in '.?!…': look.append(f'the last word "{lw[3]}" may not end the sentence')

    # ---- what was looked at
    f = ep.ed / 'qc' / f'looked_s{ep.n}.json'
    seen = json.loads(f.read_text()) if f.exists() else {}
    for k, what in LOOK.items():
        if k == 'trailer_readback' and not trailer: continue
        if len(str(seen.get(k, '')).split()) < 4: fix.append(f'not looked at yet: {k} ({what})')

    print(f'{sec.get("name", "Episode")}: {total / 60:.1f} min, {len(shots)} shots')
    for b in fix: print('  x', b)
    for b in look: print('  ?', b)
    print(('\nREADY' if not fix else f'\nNOT READY: {len(fix)} to fix') + f' ({len(look)} to look at)')
    sys.exit(1 if fix else 0)


if __name__ == '__main__': main()
