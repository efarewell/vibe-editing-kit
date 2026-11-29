#!/usr/bin/env python3
"""manifest.py - remember which file is behind which post. Part of Vibe Video by Eric Farewell.

    python3 manifest.py add --file "Shorts/short-07.mp4" --where instagram,facebook --at 2026-03-04T12:00 --id POST_ID [--id ...]
    python3 manifest.py list [--status scheduled]
    python3 manifest.py status --file "Shorts/short-07.mp4" --set held|scheduled|published|replaced

Keep one publish_manifest.json per brand (default: the current folder; --manifest to name it).
Add a line every time something is scheduled or posted. It is how a fix made next week finds the
posts it has to replace, and how reel/tools/audit_shorts.py tells you what has not gone out yet.
"""
import argparse, json, sys
from pathlib import Path

STATES = ('scheduled', 'held', 'published', 'replaced')


def load(p): return json.loads(p.read_text()) if p.exists() else {'posts': []}


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--manifest', default='publish_manifest.json')
    sub = ap.add_subparsers(dest='cmd', required=True)
    a_ = sub.add_parser('add'); a_.add_argument('--file', required=True); a_.add_argument('--where', required=True)
    a_.add_argument('--at', required=True); a_.add_argument('--id', action='append', default=[]); a_.add_argument('--title', default='')
    l_ = sub.add_parser('list'); l_.add_argument('--status')
    s_ = sub.add_parser('status'); s_.add_argument('--file', required=True); s_.add_argument('--set', required=True, choices=STATES)
    a = ap.parse_args(); p = Path(a.manifest); m = load(p)
    if a.cmd == 'add':
        m['posts'].append({'file': a.file, 'platforms': [w.strip() for w in a.where.split(',') if w.strip()], 'publish_at': a.at,
                           'post_ids': a.id, 'title': a.title, 'status': 'scheduled'})
        p.write_text(json.dumps(m, indent=1)); print(f'recorded: {a.file} -> {a.where} at {a.at}')
    elif a.cmd == 'status':
        hit = [x for x in m['posts'] if x['file'] == a.file]
        if not hit: sys.exit(f'no posts recorded for {a.file}')
        for x in hit: x['status'] = a.set
        p.write_text(json.dumps(m, indent=1)); print(f'{len(hit)} post(s) for {a.file} now {a.set}')
    else:
        rows = [x for x in sorted(m['posts'], key=lambda x: x['publish_at']) if not a.status or x.get('status') == a.status]
        for x in rows: print(f"{x['publish_at']}  {x.get('status', '?'):9}  {', '.join(x.get('platforms', [])):28}  {x['file']}")
        print(f'{len(rows)} post(s)')


if __name__ == '__main__':
    main()
