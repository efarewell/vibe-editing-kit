#!/usr/bin/env python3
"""Quality checkpoint for finished shorts.

python3 audit_shorts.py --roots DIR [DIR ...] [--scheduled pending.json] [--manifest publish_manifest.json]

Lists every finished short, the quality level it was built at (from <file>.build.json, or inferred
from its build date), and whether it is behind the latest material fix in quality_fixes.json.
Cross-references publish_manifest.json (which local file is behind which scheduled post) and,
if given, a fresh dump of the scheduler's posts (a JSON list under "data", each with a uuid, a draft flag and per-network status), so stale files are split into:
  NOT YET PUBLISHED  -> repair before they go out (default recommendation)
  ALREADY PUBLISHED  -> repair only if the owner wants the live posts replaced
  NOT SCHEDULED      -> repair before anyone schedules them
"""
import json, os, sys, argparse, datetime
from pathlib import Path
K = Path(__file__).resolve().parent
QF = json.load(open(K / 'quality_fixes.json'))
LATEST = max(f['level'] for f in QF['fixes'])

def level_for_date(d):
    return max([0] + [f['level'] for f in QF['fixes'] if f['date'] <= d])

def build_info(mp4):
    st = Path(str(mp4) + '.build.json')
    if st.exists():
        b = json.load(open(st)); return b['quality_level'], b['built'][:10], 'stamp'
    work = mp4.parent / (mp4.stem + '_work') / 'head.mov'
    t = (work if work.exists() else mp4).stat().st_mtime
    d = datetime.datetime.fromtimestamp(t, datetime.timezone.utc).strftime('%Y-%m-%d')
    # a fix dated D is only in renders made after it landed; same-day renders count as before (conservative)
    return max([0] + [f['level'] for f in QF['fixes'] if f['date'] < d]), d, 'inferred'

def main():
    ap = argparse.ArgumentParser(); ap.add_argument('--scheduled'); ap.add_argument('--roots', nargs='+', required=True); ap.add_argument('--manifest', default=str(K / 'publish_manifest.json'))
    a = ap.parse_args()
    roots = [Path(r).resolve() for r in a.roots]; DOCS = Path(os.path.commonpath([str(r) for r in roots])).parent
    files = []
    for r in roots:
        for p in r.rglob('*.mp4'):
            s = str(p)
            if '_work' in s or '/_' in s.replace(str(r), '') or 'PROOF' in p.name or 'FINAL' in p.name: continue
            if 'Shorts' not in s and 'Reel' not in s: continue
            files.append(p)
    ign = json.load(open(K / 'audit_ignore.json'))['ignore'] if (K / 'audit_ignore.json').exists() else []
    man = json.load(open(a.manifest)) if Path(a.manifest).exists() else {'posts': []}
    pending = None
    if a.scheduled:
        pending = {}
        for x in json.load(open(a.scheduled)).get('data', []):
            st = {pr.get('status') for pr in x.get('providers', [])}
            pending[str(x['uuid'])] = 'draft' if x.get('draft') else ('published' if st == {'PUBLISHED'} else 'pending')
    by_file = {}
    for post in man['posts']:
        by_file.setdefault(post['file'], []).append(post)
    rows = {'NOT YET PUBLISHED': [], 'ALREADY PUBLISHED': [], 'NOT SCHEDULED': []}
    for p in sorted(files):
        lvl, d, how = build_info(p)
        if lvl >= LATEST: continue
        rel = str(p.relative_to(DOCS))
        posts = by_file.get(rel, [])
        if not posts and any(Path(rel).match(g['glob']) or __import__('fnmatch').fnmatch(rel, g['glob']) for g in ign): continue
        states = [(pending or {}).get(str(u), po.get('status', '?')) for po in posts for u in po.get('post_ids', [])]
        bucket = 'NOT SCHEDULED' if not posts else ('NOT YET PUBLISHED' if any(s in ('pending', 'draft', 'scheduled', 'held') for s in states) else 'ALREADY PUBLISHED')
        rows[bucket].append((rel, lvl, d, how, sorted({po['publish_at'][:10] for po in posts})))
    print(f'Latest material fix: level {LATEST} ({[f for f in QF["fixes"] if f["level"] == LATEST][0]["what"]})')
    for k, v in rows.items():
        print(f'\n{k}: {len(v)} file(s) built before it')
        for rel, lvl, d, how, dates in v:
            print(f'  level {lvl} ({how}, built {d})  {rel}' + (f'  posts {", ".join(dates)}' if dates else ''))
    print('\nCHECKPOINT: ask the owner whether to repair the NOT YET PUBLISHED files (recommended), all files, or none.')

if __name__ == '__main__': main()
