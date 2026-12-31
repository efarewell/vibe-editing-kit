#!/usr/bin/env python3
"""reel.py - part of Vibe Video by Eric Farewell.

Turn one talking-head video + its verbatim transcript into a finished, branded vertical reel.

Commands
  align   --video V --transcript T.txt --out words.json      time every transcript word against the audio
  render  --recipe recipe.json                               build the reel described by a recipe
  words   --words words.json                                 print the transcript with sentence numbers (to pick cuts)

Transcript format (one sentence per line, start time optional):  [12.3] Sentence text.
Needs: ffmpeg (with libass), Python 3.10+, pip install pocketsphinx pillow
"""
import argparse, json, os, re, subprocess, sys, wave
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent.parent / 'shared' / 'tools'))

# ---------------------------------------------------------------- helpers
def run(cmd):
    r = subprocess.run(cmd, capture_output=True, text=True)
    if r.returncode != 0:
        sys.exit('ffmpeg failed:\n' + r.stderr[-3000:])
    return r

def key(t):
    return re.sub(r"[^a-z']", '', t.lower())

def ends_sentence(t):
    return bool(re.search(r"[.?!][\"')\]]?$", t))

def hexass(h, a='00'):
    h = h.lstrip('#'); return f"&H{a}{h[4:6]}{h[2:4]}{h[0:2]}"

def ass_time(t):
    return f"{int(t // 3600)}:{int(t % 3600 // 60):02d}:{t % 60:05.2f}"

def wav16k(video, out):
    run(['ffmpeg', '-v', 'error', '-y', '-i', str(video), '-map', '0:a:0', '-ac', '1', '-ar', '16000', str(out)])

def silences(wav, th=-40, d=0.12):
    r = subprocess.run(['ffmpeg', '-hide_banner', '-i', str(wav), '-af', f'silencedetect=n={th}dB:d={d}', '-f', 'null', '-'],
                       capture_output=True, text=True).stderr
    return list(zip([float(x) for x in re.findall(r'silence_start: ([\d.]+)', r)],
                    [float(x) for x in re.findall(r'silence_end: ([\d.]+)', r)]))

# ---------------------------------------------------------------- align
def align(video, transcript, out, extra_words=None):
    from pocketsphinx import Decoder, get_model_path
    mp = os.path.join(get_model_path(), 'en-us')
    tmp = Path(out).with_suffix('.wav'); wav16k(video, tmp)
    w = wave.open(str(tmp), 'rb'); raw = w.readframes(w.getnframes())
    lines = []
    for l in Path(transcript).read_text().splitlines():
        m = re.match(r'\s*(?:\[[\d.:]+\])?\s*(.+)', l)
        if m and m.group(1).strip(): lines.append(m.group(1).strip())
    toks, sid = [], []
    for i, t in enumerate(lines):
        for tok in re.findall(r"[A-Za-z0-9']+[^\sA-Za-z0-9']*", t): toks.append(tok); sid.append(i)
    known = set(l.split()[0] for l in open(os.path.join(mp, 'cmudict-en-us.dict')))
    pron = dict(extra_words or {})
    for t in toks:
        k = key(t)
        if k and k not in known and k not in pron:
            sys.exit(f'Unknown word "{k}": add it to "pronunciations" in the brand file (CMU phones), e.g. "kombucha": "K AH M B UW CH AH"')
    gram = Path(out).with_suffix('.gram')
    gram.write_text('#JSGF V1.0;\ngrammar g;\npublic <s> = ' + ' '.join(key(t) for t in toks if key(t)) + ' ;\n')
    segs = None
    for beam, pbeam, wbeam in ((1e-60, 1e-60, 1e-50), (1e-40, 1e-40, 1e-30), (1e-20, 1e-20, 1e-15)):
        d = Decoder(hmm=os.path.join(mp, 'en-us'), dict=os.path.join(mp, 'cmudict-en-us.dict'), loglevel='FATAL',
                    beam=beam, pbeam=pbeam, wbeam=wbeam)
        for k, v in pron.items(): d.add_word(k, v, True)
        d.set_jsgf_file('g', str(gram)); d.activate_search('g')
        d.start_utt(); d.process_raw(raw, False, True); d.end_utt()
        raw_segs = d.seg()
        if raw_segs is not None:
            segs = [(s.word, s.start_frame / 100, (s.end_frame + 1) / 100) for s in raw_segs
                    if not s.word.startswith(('<', '[')) and s.word != 'sil']
            if segs: break
    if not segs:
        sys.exit('Alignment failed: the decoder found no path even with relaxed beams. '
                 'Check the transcript matches the audio word for word (watch for crosstalk or a mistranscribed word).')
    toks2 = [(t, i) for t, i in zip(toks, sid) if key(t)]
    # Reconcile decoded segments to transcript tokens by matching recognized word
    # labels (not just position/count): pocketsphinx can occasionally merge or
    # drop a short function word's own segment even on an otherwise valid path,
    # so a strict len(segs) == len(toks2) check rejects good alignments outright.
    # Walk both lists in order, matching by word key with a small lookahead window;
    # anything that can't be matched gets an estimated span from its neighbors.
    words = []
    si = 0
    for t, i in toks2:
        k = key(t)
        matched = False
        for look in range(si, min(si + 4, len(segs))):
            if segs[look][0] == k:
                _, a, b = segs[look]
                words.append([t, round(a, 3), round(b, 3), i])
                si = look + 1
                matched = True
                break
        if not matched:
            prev_end = words[-1][2] if words else (segs[si][1] if si < len(segs) else 0.0)
            next_start = segs[si][1] if si < len(segs) else prev_end + 0.3
            a = prev_end
            b = max(a + 0.15, min(next_start, a + 0.35))
            words.append([t, round(a, 3), round(b, 3), i])
    if len(words) != len(toks2):
        sys.exit(f'Alignment failed ({len(segs)} of {len(toks2)} words). Check the transcript matches the audio word for word.')
    for w_ in words:  # pull edges out of detected silences
        for s, e in silences(tmp):
            if s <= w_[1] < e and w_[2] > e: w_[1] = e
            if s < w_[2] <= e and w_[1] < s: w_[2] = s
    json.dump({'video': str(video), 'sentences': lines, 'words': words}, open(out, 'w'), indent=0)
    for _f in (tmp, gram):
        try: _f.unlink()
        except OSError: pass
    print(f'aligned {len(words)} words in {len(lines)} sentences -> {out}')

def show_words(path):
    d = json.load(open(path))
    for i, s in enumerate(d['sentences']):
        ws = [w for w in d['words'] if w[3] == i]
        print(f'[{i:2d}] {ws[0][1]:6.2f}s  {s}')

# ---------------------------------------------------------------- edit decisions
def build_cut(words, keep, start_word, keep_pause, wav, excise=None, spans_override=None):
    """Return kept intervals (source time) for the chosen sentences, opening on start_word.
    excise: optional list of [start,end] source-time ranges to force out of the cut regardless
    of what the silence detector finds -- e.g. a cough or stumble sitting in a pause too short
    or too loud to register as silence on its own."""
    first = 0
    if start_word:
        first = next(i for i, w in enumerate(words) if key(w[0]) == key(start_word))
    idx = [i for i, w in enumerate(words) if (keep == 'all' or w[3] in keep) and i >= first]
    groups, cur = [], [idx[0]]
    for i in idx[1:]:
        if i == cur[-1] + 1: cur.append(i)
        else: groups.append(cur); cur = [i]
    groups.append(cur)
    spans = []
    for g in groups:
        a, b = g[0], g[-1]
        prev_end = words[a - 1][2] if a > 0 else 0.0
        nxt = words[b + 1][1] if b + 1 < len(words) else words[b][2] + 0.5
        start = max(words[a][1] - 0.08, (prev_end + words[a][1]) / 2) if a > first else words[a][1] - 0.04
        end = min(words[b][2] + 0.14, (words[b][2] + nxt) / 2)
        spans.append((start, end))
    if spans_override:  # explicit [start,end] per kept group, e.g. from a word-timed ASR pass (2026-11-25)
        spans = [(float(x), float(y)) for x, y in spans_override]
    sil = silences(wav, -40, 0.30)
    keeps = []
    for a, b in spans:  # squeeze long pauses inside a span down to keep_pause
        cur = a
        for s, e in sil:
            if s > cur and e < b and e - s > keep_pause:
                keeps.append((cur, s + keep_pause / 2)); cur = e - keep_pause / 2
        keeps.append((cur, b))
    keeps = [(round(a, 3), round(b, 3)) for a, b in keeps if b - a > 0.05]
    if excise:
        keeps = _excise_ranges(keeps, excise)
    return keeps, set(idx)

def _excise_ranges(keeps, excise):
    """Cut the given [start,end] source-time ranges out of the kept intervals, splitting
    an interval in two when a range falls in its middle."""
    out = []
    for a, b in keeps:
        cur = a
        for s, e in sorted(excise):
            s, e = max(s, a), min(e, b)
            if s >= e: continue
            if s > cur: out.append((cur, s))
            cur = max(cur, e)
        if cur < b: out.append((cur, b))
    return out

def remap(t, keeps):
    acc = 0.0
    for a, b in keeps:
        if a - 0.02 <= t <= b + 0.02: return acc + min(max(t, a), b) - a
        acc += b - a
    return None

def edited_words(words, idx, keeps, total):
    ed = []
    for i, (t, a, b, s) in enumerate(words):
        if i not in idx: continue
        mid = remap((a + b) / 2, keeps)
        if mid is None: continue
        na, nb = remap(a, keeps), remap(b, keeps)
        ed.append([t, max(0.0, mid - 0.05 if na is None else na), min(total, mid + 0.05 if nb is None else nb), i])
    for i, w in enumerate(ed):  # capitalize sentence starts, including after a cut
        if i == 0 or ends_sentence(ed[i - 1][0]):
            w[0] = w[0][:1].upper() + w[0][1:]
    return ed

def find(ed, phrase):
    ws = phrase.split()
    for i in range(len(ed) - len(ws) + 1):
        if all(key(ed[i + k][0]) == key(ws[k]) for k in range(len(ws))): return i
    sys.exit(f'Phrase not found in the cut: "{phrase}"')

# ---------------------------------------------------------------- captions
SMALL = {'a', 'an', 'the', 'to', 'for', 'of', 'my', 'her', 'his', 'their', 'your', 'our', 'and', 'from', 'in', 'at',
         'with', 'it', 'that', 'i', 'was', 'be', 'but', 'so', 'they', 'we', 'you', 'plus', 'not', 'on', 'or'}

def chunks(ed, max_chars, max_words):
    L = lambda ws: len(' '.join(x[0] for x in ws))
    out, cur = [], []
    for w in ed:
        gap = bool(cur) and w[1] - cur[-1][2] > 0.3
        if cur and (gap or L(cur + [w]) > max_chars or len(cur) >= max_words):
            carry = []
            while len(cur) > 1 and key(cur[-1][0]) in SMALL and not re.search(r"[.,?!]$", cur[-1][0]) and not gap:
                carry.insert(0, cur.pop())
            out.append(cur); cur = carry
        cur.append(w)
        if re.search(r"[.,?!]$", w[0]) and (len(cur) >= 2 or ends_sentence(w[0])): out.append(cur); cur = []
    if cur: out.append(cur)
    res, i = [], 0
    while i < len(out):
        c = out[i]
        if len(c) == 1 and key(c[0][0]) in SMALL and i + 1 < len(out) and out[i + 1][0][1] - c[0][2] < 0.3:
            out[i + 1] = c + out[i + 1]
        else:
            res.append(c)
        i += 1
    return res

def caption_ass(ed, total, brand, style, path):
    from PIL import ImageFont
    C = brand['colors']; fam = brand['fonts']['caption_family']
    font = ImageFont.truetype(str(brand['_dir'] / brand['fonts']['caption']), 100)
    emph = set(key(x) for x in brand.get('emphasis', []))
    hdr = f"""[Script Info]
ScriptType: v4.00+
PlayResX: 1080
PlayResY: 1920
WrapStyle: 2
ScaledBorderAndShadow: yes

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: Cap,{fam},100,{hexass(C['cream'])},{hexass(C['cream'])},&H00000000,&H90000000,0,0,0,0,100,100,1,0,1,6,4,5,0,0,0,1
"""
    hdr += "\n[Events]\nFormat: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text\n"
    hz = style == 'bold'
    cs = chunks(ed, 15 if hz else 20, 3 if hz else 4)
    hi, base = hexass(C['highlight' if hz else 'gold_light']), hexass(C['cream'])
    x, y = (500, 1240) if hz else (540, 1300)
    size = 100 if hz else 82
    lines = []
    for ci, c in enumerate(cs):
        c0 = c[0][1]
        c1 = cs[ci + 1][0][1] if ci + 1 < len(cs) and cs[ci + 1][0][1] - c[-1][2] < 0.5 else c[-1][2] + 0.15
        c1 = min(c1, total)
        words = [(re.sub(r'[.,]$', '', w[0]).upper() if hz else w[0]) for w in c]
        width = font.getlength(' '.join(words)) * size / 100
        sc = min(100, int(780 / max(width, 1) * 100))
        if hz:  # one event per spoken word, that word lit up
            for k, w in enumerate(c):
                s = c0 if k == 0 else w[1]; e = c[k + 1][1] if k + 1 < len(c) else c1
                if e - s < 0.02: continue
                txt = ' '.join(('{\\c' + hi + '}' + t + '{\\c' + base + '}') if j == k else t for j, t in enumerate(words))
                pop = f'\\fscx{int(sc*.85)}\\fscy{int(sc*.85)}\\t(0,80,\\fscx{sc}\\fscy{sc})' if k == 0 else f'\\fscx{sc}\\fscy{sc}'
                lines.append(f"Dialogue: 0,{ass_time(s)},{ass_time(e)},Cap,,0,0,0,,{{\\an5\\pos({x},{y})\\fs{size}{pop}}}{txt}")
        else:   # whole phrase, brand words in gold
            txt = ' '.join(('{\\c' + hi + '}' + t + '{\\c' + base + '}') if key(t) in emph else t for t in words)
            pop = f'\\fscx{int(sc*.92)}\\fscy{int(sc*.92)}\\t(0,90,\\fscx{sc}\\fscy{sc})'
            lines.append(f"Dialogue: 0,{ass_time(c0)},{ass_time(c1)},Cap,,0,0,0,,{{\\an5\\pos({x},{y})\\fs{size}{pop}}}{txt}")
    Path(path).write_text(hdr + '\n'.join(lines) + '\n')

# ---------------------------------------------------------------- graphics
def logo_badge(brand, path, width=600):
    from PIL import Image, ImageDraw, ImageFilter
    logo = Image.open(brand['_dir'] / brand['logo']).convert('RGBA')
    lw = width - 96; logo = logo.resize((lw, round(logo.height * lw / logo.width)), Image.LANCZOS)
    pad, cw, ch = 40, width, logo.height + 64
    canvas = Image.new('RGBA', (cw + pad * 2, ch + pad * 2), (0, 0, 0, 0))
    sh = Image.new('RGBA', canvas.size, (0, 0, 0, 0))
    ImageDraw.Draw(sh).rounded_rectangle([pad, pad + 8, pad + cw, pad + ch + 8], 34, fill=(0, 0, 0, 120))
    canvas = Image.alpha_composite(canvas, sh.filter(ImageFilter.GaussianBlur(16)))
    r, g, b = (int(brand['colors']['cream'][i:i + 2], 16) for i in (1, 3, 5))
    ImageDraw.Draw(canvas).rounded_rectangle([pad, pad, pad + cw, pad + ch], 34, fill=(r, g, b, 250))
    canvas.alpha_composite(logo, (pad + 48, pad + 32)); canvas.save(path)

def end_card(brand, path):
    from PIL import Image, ImageDraw, ImageFont
    C = brand['colors']; ec = brand['end_card']
    # bg/logo/heading/url colors are overridable per-brand (e.g. a black card with a
    # white-on-dark logo) via end_card.bg / end_card.logo / end_card.heading_color /
    # end_card.url_color; brands that don't set them keep the original cream-card look.
    bg = ec.get('bg', C['cream'])
    img = Image.new('RGB', (1080, 1920), bg); d = ImageDraw.Draw(img)
    head = ImageFont.truetype(str(brand['_dir'] / brand['fonts']['serif']), 120)
    url = ImageFont.truetype(str(brand['_dir'] / brand['fonts']['sans']), 52)
    logo_path = ec.get('logo', brand['logo'])
    logo = Image.open(brand['_dir'] / logo_path).convert('RGBA')
    logo = logo.resize((700, round(logo.height * 700 / logo.width)), Image.LANCZOS)
    # the block below (logo, divider, optional heading lines, url) is sized up front and
    # vertically centered on the card -- without this, a brand with no end_card.lines (just
    # a logo lockup + url) renders stuck near the top with a big dead gap underneath.
    lines = ec.get('lines', [])
    content_h = logo.height + 220 + 110 + len(lines) * 140 + 67
    y0 = round((1920 - content_h) / 2)
    img.paste(logo, (190, y0), logo)
    d.line([(495, y0 + 220), (585, y0 + 220)], fill=C['gold'], width=3)
    def center(y, t, f, fill):
        d.text(((1080 - d.textlength(t, font=f)) / 2, y), t, font=f, fill=fill)
    heading_color = ec.get('heading_color', C['teal'])
    url_color = ec.get('url_color', C['ink'])
    for i, t in enumerate(lines): center(y0 + 270 + i * 140, t, head, heading_color)
    center(y0 + 270 + len(lines) * 140 + 60, ec['url'], url, url_color)
    img.save(path)

def broll_clip(img, dur, k, out):
    frames = int(dur * 29.97) + 2
    z = f"1.0+0.06*on/{frames}" if k % 2 == 0 else f"1.06-0.06*on/{frames}"
    run(['ffmpeg', '-v', 'error', '-y', '-loop', '1', '-framerate', '30000/1001', '-t', f'{dur + 0.1:.3f}', '-i', str(img),
         '-vf', f"scale=2160:3840:force_original_aspect_ratio=increase,crop=2160:3840,"
                f"zoompan=z='{z}':x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':d=1:s=1080x1920:fps=30000/1001,format=yuv420p",
         '-c:v', 'libx264', '-preset', 'veryfast', '-crf', '18', str(out)])

# ---------------------------------------------------------------- render
def render(recipe_path):
    rp = Path(recipe_path).resolve(); R = json.load(open(rp)); base = rp.parent
    P = lambda p: (base / p).resolve() if not Path(p).is_absolute() else Path(p)
    import brand as B
    bp = P(R['brand']); brand = B.require(bp if bp.is_dir() else bp.parent, ('identity', 'colors', 'fonts', 'logo', 'logo_dark', 'end_card'))
    W = json.load(open(P(R['words']))); words = W['words']
    video = P(R.get('video') or W['video'])
    out = P(R['out']); work = out.parent / (out.stem + '_work'); work.mkdir(parents=True, exist_ok=True)
    style = R.get('style', 'clean')
    punch_in = R.get('punch_in', False)  # per-cut alternating zoom; reads as erratic, off by default
    wav = work / 'a.wav'; wav16k(video, wav)
    keeps, idx = build_cut(words, R.get('keep_sentences', 'all'), R.get('start_at_word'), R.get('keep_pause', 0.22), wav, R.get('excise'), R.get('spans'))
    # clamp against the source's real duration: forced-alignment can place the last word's
    # end a hair past the file's actual end, which would otherwise make that one segment's
    # audio and video truncate to different (and then, after the exact-duration fix below,
    # mismatched) lengths.
    src_probe = subprocess.run(['ffprobe', '-v', 'error', '-show_entries', 'format=duration',
                                 '-of', 'default=noprint_wrappers=1:nokey=1', str(video)], capture_output=True, text=True)
    try:
        src_dur = float(src_probe.stdout.strip()) - 0.02
        keeps = [(a, min(b, src_dur)) for a, b in keeps if a < src_dur]
    except ValueError:
        pass
    # snap every kept span to a whole number of output frames (30000/1001) so each segment's video and audio
    # come out the same length; otherwise per-segment frame rounding accumulates into audible A/V drift (2026-11-25)
    keeps = [(max(0.0, a), b) for a, b in keeps]  # a span starting before 0 gives seg000 one extra video frame (40ms A/V offset for the whole clip) -- 2026-11-26
    _fd = 1001 / 30000
    keeps = [(a, round(a + max(1, round((b - a) / _fd)) * _fd, 4)) for a, b in keeps]
    total = sum(b - a for a, b in keeps)
    # optional recipe field: "mute": [[start,end], ...] source-time ranges to silence in place
    # (word stays on screen/in captions, e.g. starred out, but the audio is zeroed) -- 2026-11-26
    mute_ranges = R.get('mute', [])
    # stage 1: talking head, one encode per jump cut; punch in on alternate cuts, only if punch_in is set
    parts, zoom = [], False
    for i, (a, b) in enumerate(keeps):
        if punch_in and i > 0 and b - a >= 1.0: zoom = not zoom
        zf = ",scale=1232:2190,crop=1080:1920:(iw-1080)/2:(ih-1920)*0.28" if zoom else ""
        seg = work / f'seg{i:03d}.mov'
        mute_af = ''
        for ms, me in mute_ranges:
            os_, oe = max(ms, a), min(me, b)
            if oe > os_ + 0.01:
                mute_af += f",volume=enable='between(t,{os_ - a:.3f},{oe - a:.3f})':volume=0"
        run(['ffmpeg', '-v', 'error', '-y', '-ss', f'{a:.3f}', '-to', f'{b:.3f}', '-i', str(video), '-map', '0:v:0', '-map', '0:a:0',
             '-vf', f"scale=1080:1920:force_original_aspect_ratio=increase,crop=1080:1920,setsar=1{zf},fps=30000/1001,format=yuv420p",
             '-af', f"afade=t=in:d=0.012,afade=t=out:st={max(0, b - a - 0.012):.3f}:d=0.012,"
                    f"atrim=0:{b - a:.3f},apad=whole_dur={b - a:.3f}{mute_af}",
             '-c:v', 'libx264', '-preset', 'veryfast', '-crf', '16', '-c:a', 'pcm_s16le', '-ar', '48000',
             '-frames:v', str(max(1, round((b - a) * 30000 / 1001))), '-t', f'{b - a:.3f}', str(seg)])
        parts.append(seg)
    (work / 'list.txt').write_text(''.join(f"file '{p}'\n" for p in parts))
    head = work / 'head.mov'
    run(['ffmpeg', '-v', 'error', '-y', '-f', 'concat', '-safe', '0', '-i', str(work / 'list.txt'), '-c', 'copy', str(head)])
    # the math sum of kept spans can drift a few frames from what actually got encoded/concatenated
    # (per-segment -ss/-to rounding); re-anchor 'total' to the real head.mov duration so the end-card
    # xfade offset lands exactly at the end of the real footage instead of short/long of it.
    probe = subprocess.run(['ffprobe', '-v', 'error', '-show_entries', 'format=duration',
                             '-of', 'default=noprint_wrappers=1:nokey=1', str(head)], capture_output=True, text=True)
    try:
        real_total = float(probe.stdout.strip())
        if real_total > 0: total = real_total
    except ValueError:
        pass
    ed = edited_words(words, idx, keeps, total)
    ass = work / 'captions.ass'; caption_ass(ed, total, brand, style, ass)
    # B-roll accents: land on a phrase, never spill past that sentence
    brolls = []
    for k, b in enumerate([]):      # b-roll is not part of version one; a recipe's "broll" list is ignored
        i = find(ed, b['on']); t0 = ed[i][1] - 0.04
        j = i
        while j < len(ed) - 1 and not ends_sentence(ed[j][0]): j += 1
        t1 = min(t0 + b.get('max_secs', 1.9), ed[j][2] + 0.06, total - 0.5)
        clip = work / f'broll{k}.mp4'; broll_clip(P(b['image']), t1 - t0, k, clip)
        brolls.append((t0, t1, clip))
    mentions = []
    for i, w in enumerate(ed):
        if key(w[0]) in set(key(x) for x in brand.get('logo_words', [])):
            mentions.append((max(0, w[1] - 0.15), min(total - 0.2, w[1] + 2.9)))
    card = work / 'end_card.png'; end_card(brand, card)
    badge = work / 'logo_badge.png'; logo_badge(brand, badge)
    cs = R.get('end_card_secs', 2.6)
    whoosh = work / 'whoosh.wav'
    run(['ffmpeg', '-v', 'error', '-y', '-f', 'lavfi', '-i', 'anoisesrc=color=pink:duration=0.42:sample_rate=48000', '-af',
         'highpass=f=300,lowpass=f=5000,afade=t=in:d=0.16:curve=exp,afade=t=out:st=0.16:d=0.26,volume=0.12', '-ac', '2', str(whoosh)])
    # stage 2: B-roll, logo, captions, end card (video chain), rendered as its own encode
    # (kept separate from the audio chain below: muxing both from one process, with input 0
    # feeding both a video and an audio consumer, let ffmpeg's EOF-on-input-0 cut the xfade/
    # end-card short in practice -- splitting into two passes plus a copy-mux sidesteps that).
    fc_v = ["[0:v]setpts=PTS-STARTPTS,format=yuv420p[m0]"]
    last, n_in = 'm0', 3
    for k, (t0, t1, _) in enumerate(brolls):
        dur = t1 - t0
        fi, fo = min(0.3, dur * 0.22), min(0.4, dur * 0.28)
        fc_v.append(f"[{n_in + k}:v]format=rgba,fade=t=in:st=0:d={fi:.3f}:alpha=1,"
                    f"fade=t=out:st={max(0, dur - fo):.3f}:d={fo:.3f}:alpha=1,"
                    f"setpts=PTS-STARTPTS+{t0:.3f}/TB[bv{k}]")
        fc_v.append(f"[{last}][bv{k}]overlay=0:0:eof_action=pass:enable='between(t,{t0:.3f},{t1:.3f})'[m{k + 1}]")
        last = f'm{k + 1}'
    if mentions:
        fc_v.append(f"[2:v]format=rgba,split={len(mentions)}" + ''.join(f'[lg{k}]' for k in range(len(mentions))))
        for k, (t0, t1) in enumerate(mentions):
            fc_v.append(f"[lg{k}]fade=t=in:st={t0:.3f}:d=0.2:alpha=1,fade=t=out:st={t1 - 0.3:.3f}:d=0.3:alpha=1[lf{k}]")
            fc_v.append(f"[{last}][lf{k}]overlay=x=(W-w)/2:y='190-30*max(0,1-(t-{t0:.3f})/0.2)':eval=frame:shortest=1:"
                        f"enable='between(t,{t0:.3f},{t1:.3f})'[g{k}]")
            last = f'g{k}'
    fc_v.append(f"[{last}]subtitles={ass}:fontsdir={brand['_dir'] / 'fonts'},fps=30000/1001,settb=1001/30000,format=yuv420p[sv]")
    fc_v.append(f"[1:v]scale=1080:1920,fps=30000/1001,format=yuv420p,trim=0:{cs + 0.45},setpts=PTS-STARTPTS,settb=1001/30000[card]")
    xfd = max(0.04, float(R.get('end_xfade_secs', 0.45)))  # crossfade into the end card (recipe: end_xfade_secs). Set it to the silence after the last word so the card never starts while they are still talking. The offset must leave this much real buffer before the talking video ends,
    # or xfade runs out of stream-0 frames mid-transition and the whole output truncates there.
    fc_v.append(f"[sv][card]xfade=transition=fade:duration={xfd}:offset={max(0.0, total - xfd):.3f}[vout]")
    cmd_v = ['ffmpeg', '-v', 'error', '-y', '-reinit_filter', '0', '-i', str(head), '-loop', '1', '-t', f'{cs + 1:.2f}', '-i', str(card),
             '-loop', '1', '-framerate', '30000/1001', '-t', f'{total + 1:.2f}', '-i', str(badge)]
    for _, _, clip in brolls: cmd_v += ['-i', str(clip)]
    vout = work / 'vout.mp4'
    cmd_v += ['-filter_complex', ';'.join(fc_v), '-map', '[vout]', '-an', '-c:v', 'libx264', '-preset', 'veryfast',
              '-crf', '19', '-t', f'{total + cs + 0.4:.3f}', str(vout)]
    run(cmd_v)

    # audio chain, fully separate process (see note above)
    fc_a = ["[0:a]asetpts=PTS-STARTPTS[ca]",
            f"[ca]apad=pad_dur={cs + 0.45},afade=t=out:st={total:.3f}:d=0.6,loudnorm=I=-14:TP=-1.5:LRA=11[voice]"]
    cmd_a = ['ffmpeg', '-v', 'error', '-y', '-i', str(head)]
    if brolls and style == 'bold':
        cmd_a += ['-i', str(whoosh)]
        wi = 1
        fc_a.append(f"[{wi}:a]asplit={len(brolls)}" + ''.join(f'[w{k}]' for k in range(len(brolls))) if len(brolls) > 1 else f"[{wi}:a]anull[w0]")
        for k, (t0, _, _) in enumerate(brolls):
            d = max(0, int((t0 - 0.12) * 1000)); fc_a.append(f"[w{k}]adelay={d}|{d}[wd{k}]")
        fc_a.append("[voice]" + ''.join(f'[wd{k}]' for k in range(len(brolls))) +
                    f"amix=inputs={len(brolls) + 1}:duration=first:normalize=0,alimiter=limit=0.89[aout]")
    else:
        fc_a.append("[voice]anull[aout]")
    aout = work / 'aout.m4a'
    cmd_a += ['-filter_complex', ';'.join(fc_a), '-map', '[aout]', '-c:a', 'aac', '-b:a', '192k', '-ar', '48000',
              '-t', f'{total + cs + 0.4:.3f}', str(aout)]
    run(cmd_a)

    # mux: copy both final streams together, no re-encode
    run(['ffmpeg', '-v', 'error', '-y', '-i', str(vout), '-i', str(aout), '-map', '0:v', '-map', '1:a',
         '-c', 'copy', '-movflags', '+faststart', str(out)])

    # name title: the speaker's lower third and the logo, burned in once the opening line has landed
    if R.get('title'):
        import titles as TT
        t = R['title']; role = t['role'] if 'role' in t else brand.get('titles', {}).get(t['name'])
        if role is None: sys.exit(f'No role for "{t["name"]}". Add them under "titles" in brand.json, or give the recipe title a "role".')
        png = work / 'title.png'; TT.lower_third(brand, t['name'], role, 1080, 1920, png, logo=t.get('logo', True))
        tmp = work / 'titled.mp4'; TT.burn(out, png, tmp, t.get('start', 0.8), t.get('secs', 4.8)); os.replace(tmp, out)

    # build stamp: records which quality fixes this render includes, so audit_shorts.py can
    # flag files built before a material caption or sync fix and offer to repair them before they publish
    try:
        import datetime, hashlib
        qf = json.load(open(Path(__file__).resolve().parent / 'quality_fixes.json'))
        drift = 0.0
        for sp in parts:
            pr = subprocess.run(['ffprobe', '-v', 'error', '-select_streams', 'v:0', '-count_packets', '-show_entries',
                                 'stream=nb_read_packets', '-of', 'csv=p=0', str(sp)], capture_output=True, text=True)
            pa = subprocess.run(['ffprobe', '-v', 'error', '-select_streams', 'a:0', '-show_entries', 'stream=duration',
                                 '-of', 'csv=p=0', str(sp)], capture_output=True, text=True)
            drift += int(pr.stdout.strip()) * 1001 / 30000 - float(pa.stdout.strip())
        stamp = {'file': out.name, 'built': datetime.datetime.now(datetime.timezone.utc).isoformat(timespec='seconds'),
                 'quality_level': max(f['level'] for f in qf['fixes']), 'recipe': str(rp),
                 'words_retimed': bool(W.get('retimed')), 'av_drift_end_s': round(drift, 4),
                 'size': out.stat().st_size}
        json.dump(stamp, open(str(out) + '.build.json', 'w'), indent=1)
    except Exception as e:
        print(f'(build stamp skipped: {e})')
    print(f'{out.name}: {total + cs:.1f}s, logo pops at {[round(m[0], 1) for m in mentions]}')

if __name__ == '__main__':
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest='cmd', required=True)
    a = sub.add_parser('align'); a.add_argument('--video', required=True); a.add_argument('--transcript', required=True)
    a.add_argument('--out', required=True); a.add_argument('--brand')
    r = sub.add_parser('render'); r.add_argument('--recipe', required=True)
    w = sub.add_parser('words'); w.add_argument('--words', required=True)
    args = ap.parse_args()
    if args.cmd == 'align':
        pron = json.load(open(args.brand)).get('pronunciations', {}) if args.brand else {}
        align(args.video, args.transcript, args.out, pron)
    elif args.cmd == 'render': render(args.recipe)
    else: show_words(args.words)
