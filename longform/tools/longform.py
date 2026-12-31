#!/usr/bin/env python3
"""longform.py - multi-camera podcast editor. Part of Vibe Video by Eric Farewell.

Every step is resumable and fits in short work sessions: run a command again until it
prints DONE. All state lives in <episode folder>/_edit/. Times the user gives are
always PROOF times (what the video player shows); the tool maps them to the footage.

Commands (all take --ep <episode folder>; most take --section N, default 1):
  probe        list the media files, grab a frame from each camera, draft episode.json
  brand        check a brand pack and set it for this episode (titles and the open need one)
  sync         line up every camera and mic against the master clock
  audio        build the aligned per-mic files and the master mix
  gaps         list long silences (where the people on screen may change) + frames
  turns        work out who is talking when (per-mic levels, or voice matching)
  transcribe   precise transcript, resumable
  plan         first camera cut (speaker, wide, reactions) and dead-air trims
  script       print the transcript with proof timecodes (for shorts and trailer lines)
  context      show the shots and words around a proof time
  notes        read the owner's timecoded notes, apply the simple ones, show context for the rest
  cut / cam / silence / undo    small edits to the cut
  titles       place a name title on each speaker's first sustained close-up
  trailer      build the cold open: one short story told in whole lines from the episode
  open         add a recorded intro; the order is trailer, splash, intro, sting, episode
  proof        low-res review video (only changed parts re-render)
  final        full-quality video
  export       timeline of the same cut for Final Cut Pro, Premiere Pro and DaVinci Resolve
  captions     an .srt caption file of the cut, for the video host
  clip         vertical clip of a range, ready for the reel skill
"""
import argparse, hashlib, json, math, os, re, shutil, subprocess, sys, time, wave
from pathlib import Path
import numpy as np

KIT = Path(__file__).resolve().parent
REPO = KIT.parent.parent
MODELS = Path(os.environ.get('VIBE_MODELS') or REPO / 'models')   # speech models, fetched by setup.sh
sys.path.insert(0, str(REPO / 'shared' / 'tools'))
VIDEO_EXT = {'.mp4', '.mov', '.m4v', '.mxf', '.mkv', '.mts'}
AUDIO_EXT = {'.wav', '.mp3', '.m4a', '.aac', '.flac', '.aif', '.aiff'}
BUDGET = float(os.environ.get('VIBE_BUDGET', 155))          # seconds of work per call before stopping to be resumed (set VIBE_BUDGET to how long one shell call may run)
T0 = time.time()


def left(): return BUDGET - (time.time() - T0)


def run(cmd, check=True):
    p = subprocess.run(cmd, capture_output=True, text=True)
    if check and p.returncode:
        sys.exit('FAILED: ' + ' '.join(map(str, cmd[:6])) + ' ...\n' + p.stderr[-1500:])
    return p


def tc(t):
    t = max(0, t); h, m, s = int(t // 3600), int(t % 3600 // 60), t % 60
    return f'{h}:{m:02d}:{s:04.1f}' if h else f'{m}:{s:04.1f}'


def parse_tc(s):
    s = s.strip().lstrip(':')
    parts = [float(x) for x in s.split(':')]
    return sum(v * 60 ** i for i, v in enumerate(reversed(parts)))


# ---------------------------------------------------------------- episode state
class Ep:
    def __init__(self, folder, section=1):
        self.dir = Path(folder).expanduser().resolve()
        self.ed = self.dir / '_edit'
        self.ed.mkdir(exist_ok=True)
        for d in ('audio', 'chunks', 'frames', 'history'): (self.ed / d).mkdir(exist_ok=True)
        self.path = self.ed / 'episode.json'
        self.cfg = json.loads(self.path.read_text()) if self.path.exists() else {}
        self.n = section
        secs = self.cfg.get('sections') or []
        self.sec = secs[section - 1] if 0 < section <= len(secs) else None

    def save(self): self.path.write_text(json.dumps(self.cfg, indent=1))
    def src(self, key): return self.cfg['sources'][key]
    def file(self, key): return str(self.dir / self.src(key)['file'])
    def fps(self): return self.cfg.get('fps', 30.0)
    def f(self, name): return self.ed / f'{name}_s{self.n}.json'
    def load(self, name, default=None):
        p = self.f(name)
        return json.loads(p.read_text()) if p.exists() else default
    def dump(self, name, obj): self.f(name).write_text(json.dumps(obj))

    def need_section(self):
        if not self.sec: sys.exit('No such section. Fill "sections" in _edit/episode.json first (see SKILL.md).')
        return self.sec

    def src_time(self, key, m):
        """master time -> time inside that source file"""
        s = self.src(key)
        return m + s.get('offset', 0.0) + s.get('drift', 0.0) * m

    def snap(self, t):
        fps = self.fps(); return round(t * fps) / fps

    def bounds(self):
        s = self.need_section()
        end = s.get('end') or self.cfg['duration']
        return float(s.get('start', 0)), float(end)

    def mic_of(self, spk):
        d = self.sec['speakers'][spk]
        return d.get('mic') or d.get('cam')


def ffprobe(path):
    p = run(['ffprobe', '-v', 'error', '-print_format', 'json', '-show_format', '-show_streams', str(path)], check=False)
    if p.returncode: return None
    d = json.loads(p.stdout); out = {'duration': float(d['format'].get('duration', 0))}
    for st in d['streams']:
        if st['codec_type'] == 'video' and 'w' not in out and st.get('avg_frame_rate', '0/0') != '0/0':
            n, dn = st['avg_frame_rate'].split('/')
            out.update(w=st['width'], h=st['height'], fps=float(n) / float(dn or 1), fps_frac=st['avg_frame_rate'], vcodec=st['codec_name'])
            tcode = (st.get('tags') or {}).get('timecode') or (d['format'].get('tags') or {}).get('timecode')
            if tcode: out['timecode'] = tcode
        if st['codec_type'] == 'audio':
            out.setdefault('audio', []).append(st.get('channels', 1))
    return out


_sr_cache = {}
def src_sample_rate(path):
    # Only needed for the rare source with nonzero drift (see the asetrate comment in
    # cmd_audio); cached per path since it's an extra ffprobe call per chunk otherwise.
    path = str(path)
    if path not in _sr_cache:
        p = run(['ffprobe', '-v', 'error', '-select_streams', 'a:0', '-show_entries', 'stream=sample_rate',
                 '-of', 'default=noprint_wrappers=1:nokey=1', path], check=False)
        _sr_cache[path] = int(p.stdout.strip()) if not p.returncode and p.stdout.strip() else 48000
    return _sr_cache[path]


def load_audio(path, sr, start=0.0, dur=None, channel=None, stream=0):
    cmd = ['ffmpeg', '-v', 'error']
    if start > 0: cmd += ['-ss', f'{start:.3f}']
    if dur: cmd += ['-t', f'{dur:.3f}']
    cmd += ['-i', str(path), '-map', f'0:a:{stream}']
    cmd += ['-af', f'pan=mono|c0=c{channel}'] if channel is not None else ['-ac', '1']
    cmd += ['-ar', str(sr), '-f', 's16le', '-']
    p = subprocess.run(cmd, capture_output=True)
    if p.returncode: sys.exit('audio read failed: ' + p.stderr.decode()[-500:])
    return np.frombuffer(p.stdout, dtype=np.int16).astype(np.float32) / 32768


def read_wav(path, start=0.0, dur=None):
    w = wave.open(str(path)); sr = w.getframerate()
    w.setpos(min(int(start * sr), w.getnframes()))
    n = w.getnframes() - w.tell() if dur is None else int(dur * sr)
    a = np.frombuffer(w.readframes(n), dtype=np.int16)
    if w.getnchannels() > 1: a = a.reshape(-1, w.getnchannels()).mean(axis=1)
    return a.astype(np.float32) / 32768, sr


# ---------------------------------------------------------------- probe
def cmd_probe(ep, a):
    files = sorted(p for p in ep.dir.rglob('*') if p.is_file() and '_edit' not in p.parts and not p.name.startswith('.')
                   and p.suffix.lower() in VIDEO_EXT | AUDIO_EXT)
    sources, v, au = {}, 0, 0
    for p in files:
        info = ffprobe(p)
        if not info or not info['duration']: continue
        if 'w' in info:
            v += 1; key = f'cam{v}'
            run(['ffmpeg', '-v', 'error', '-y', '-ss', f"{info['duration'] * 0.3:.1f}", '-i', str(p), '-frames:v', '1',
                 '-vf', 'scale=640:-2', str(ep.ed / 'frames' / f'{key}.jpg')], check=False)
        else:
            au += 1; key = f'mic{au}'
        sources[key] = {'file': str(p.relative_to(ep.dir)), **info}
        print(f"{key:5} {tc(info['duration']):>9}  {info.get('w', '')}x{info.get('h', '')} {info.get('fps', 0):.2f}fps "
              f"audio={info.get('audio', [])} {info.get('timecode', '')}  {p.relative_to(ep.dir)}")
    if not sources: sys.exit('No media files found.')
    if not ep.cfg:
        cams = [k for k in sources if k.startswith('cam')]
        master = max(cams or sources, key=lambda k: sources[k]['duration'])
        ep.cfg = {'name': ep.dir.name, 'master': master, 'fps': sources[master].get('fps', 30.0),
                  'fps_frac': sources[master].get('fps_frac', '30/1'), 'duration': sources[master]['duration'],
                  'sources': sources, 'spellings': {}, 'sections': []}
        ep.save()
        print(f'\nDraft written: {ep.path}\nLook at _edit/frames/*.jpg, then fill "sections" (who sits at which camera and mic).')
    else:
        print('\nepisode.json already exists; not overwritten.')


# ---------------------------------------------------------------- sync
def gcc_phat(a, b, lo=None, hi=None):
    """lag (samples) such that b[t + lag] ~ a[t]; returns (lag, confidence). lo/hi limit the search."""
    n = 1 << int(math.ceil(math.log2(len(a) + len(b))))
    A, B = np.fft.rfft(a, n), np.fft.rfft(b, n)
    R = B * np.conj(A); R /= np.abs(R) + 1e-9
    c = np.fft.irfft(R, n); del A, B, R
    sd = float(np.std(c)) + 1e-9
    if lo is not None: c = c[lo:hi]
    k = int(np.argmax(c)); conf = float(c[k] / sd)
    if lo is not None: return lo + k, conf
    return (k - n if k > n // 2 else k), conf


def cmd_sync(ep, a):
    m = ep.cfg['master']; win = 1500.0
    ref = load_audio(ep.file(m), 2000, 0, win)
    for key, s in ep.cfg['sources'].items():
        if key == m or ('offset' in s and not a.force): continue
        if left() < 40: print('MORE: run sync again'); ep.save(); return
        other = load_audio(ep.file(key), 2000, 0, win + 600)
        lag, conf = gcc_phat(ref, other)
        coarse = lag / 2000.0
        # refine at three points with 8 kHz windows to get offset and drift
        pts, D = [], min(ep.cfg['duration'], s['duration'] - coarse)
        for frac in (0.12, 0.3, 0.5, 0.7, 0.88):
            t = max(5.0, frac * D - 15)
            if t + coarse < 1 or t + 31 > D: continue
            x = load_audio(ep.file(m), 8000, t, 30); y = load_audio(ep.file(key), 8000, t + coarse - 1.0, 32)
            if np.abs(x).max() < 0.01 or len(y) < 8000 * 31: continue
            l2, c2 = gcc_phat(x, y, 0, 16000)
            if c2 > 8: pts.append((t, coarse - 1.0 + l2 / 8000.0))
        drift, off0 = 0.0, (float(np.median([p[1] for p in pts])) if pts else coarse)
        if len(pts) >= 3:
            ts, offs = np.array([p[0] for p in pts]), np.array([p[1] for p in pts])
            dr, o0 = np.polyfit(ts, offs, 1)
            if np.abs(offs - (dr * ts + o0)).max() < 0.004 and abs(dr) < 1e-4: drift, off0 = dr, o0
        s['offset'], s['drift'], s['sync_conf'] = round(float(off0), 4), float(drift), round(conf, 1)
        flag = '' if conf > 8 else '   <-- LOW CONFIDENCE, check by eye'
        print(f'{key:5} offset {off0:+9.3f}s (coarse {coarse:+.3f}, {len(pts)} checks)  drift {drift * 3600 * 1000:+.0f} ms/hour  confidence {conf:.0f}{flag}')
    ep.save(); print('DONE sync')


# ---------------------------------------------------------------- audio
def mic_keys(ep):
    keys = []
    for sec in ep.cfg['sections']:
        for spk, d in sec['speakers'].items():
            k = d.get('mic') or d.get('cam')
            if k not in keys: keys.append(k)
    return keys


def mic_gate_envelope(ep, key, dur, rate=50, attack=0.3, release=0.7, floor=0.12):
    """Gain envelope (0..1) for mic/cam `key` over [0, dur] at `rate` Hz: 1.0 while any
    speaker assigned to this key is talking (per that section's turns, if computed yet),
    `floor` elsewhere. This is what keeps several always-open mics from bleeding into each
    other (the 'echo'/comb-filter sound you get summing close mics in one room). A section
    whose turns haven't been computed yet is left fully open (no gating) rather than muted,
    so this is a no-op, identical to the old always-open mix, until turns exist for it."""
    n = int(dur * rate) + 1
    g = np.ones(n, dtype=np.float32)
    for i, sec in enumerate(ep.cfg['sections'], start=1):
        s0, s1 = float(sec.get('start', 0)), float(sec.get('end') or dur)
        a0, a1 = max(0, int(s0 * rate)), min(n, int(s1 * rate) + 1)
        spks = [spk for spk, d in sec['speakers'].items() if (d.get('mic') or d.get('cam')) == key]
        if not spks: continue
        tpath = ep.ed / f'turns_s{i}.json'
        if not tpath.exists(): continue
        g[a0:a1] = floor
        T = json.loads(tpath.read_text()).get('turns', {})
        for spk in spks:
            for st, en in T.get(spk, []):
                lo = max(a0, int((st - attack) * rate)); hi = min(a1, int((en + release) * rate) + 1)
                g[lo:hi] = 1.0
    win = max(1, int(0.1 * rate))
    if win > 1: g = np.convolve(g, np.ones(win) / win, mode='same')
    return np.clip(g, floor, 1.0)


def write_envelope_wav(path, g, rate):
    pcm = (np.clip(g, 0.0, 1.0) * 32767).astype(np.int16)
    w = wave.open(str(path), 'wb'); w.setnchannels(1); w.setsampwidth(2); w.setframerate(rate)
    w.writeframes(pcm.tobytes()); w.close()


def mic_rms_db_series(ep, key, dur, rate=50, win=0.2):
    """Short-term RMS (dB) of mic/cam `key`'s own already-aligned wav, sampled at
    `rate` Hz over a trailing `win`-second window. Computed in reshape-based blocks
    (not one long cumulative sum over every raw sample) to stay well inside the
    device's limited free memory on a long episode."""
    n = int(dur * rate) + 1
    p = ep.ed / 'audio' / f'{key}.wav'
    if not p.exists(): return np.full(n, -90.0, dtype=np.float32)
    wf = wave.open(str(p), 'rb')
    sr = wf.getframerate()
    x = np.frombuffer(wf.readframes(wf.getnframes()), dtype=np.int16).astype(np.float32) / 32768.0
    wf.close()
    hop_samp = max(1, int(round(sr / rate)))
    win_hops = max(1, int(round(win * rate)))
    n_hops = (len(x) + hop_samp - 1) // hop_samp
    pad = n_hops * hop_samp - len(x)
    if pad > 0: x = np.concatenate([x, np.zeros(pad, dtype=np.float32)])
    block_sumsq = (x.reshape(n_hops, hop_samp).astype(np.float64) ** 2).sum(axis=1)
    csum = np.concatenate([[0.0], np.cumsum(block_sumsq)])
    idx = np.arange(n)
    a = np.minimum(idx, n_hops)
    b = np.minimum(idx + win_hops, n_hops)
    sumsq = csum[b] - csum[a]
    counts = np.maximum((b - a) * hop_samp, 1)
    rms = np.sqrt(sumsq / counts + 1e-12)
    return (20 * np.log10(rms + 1e-9)).astype(np.float32)


def level_duck_envelope(dbs, key, rate=50, margin_db=6.0, max_duck_db=24.0):
    """Extra gain envelope (0..1), layered on top of mic_gate_envelope: ducks this mic
    further, beyond plain turn presence, whenever another mic is clearly louder at the
    same instant. Needed for crosstalk where one speaker sustains a much louder, more
    continuous delivery than the others' brief quieter interjections (e.g. someone
    riffing/performing a bit while everyone else tosses in quick reactions) -- the
    turn-based gate alone can't catch this, since every mic's owner is nominally
    'active' at the same time, so nothing gets floored there. A no-op (1.0 everywhere)
    for any mic that, at a given instant, is as loud as or louder than every other mic.
    `dbs` is a {key: rms_db_array} map built once (via mic_rms_db_series) and shared
    across every mic's call, so each per-mic wav is only read once, not once per mic
    being gated."""
    mine = dbs[key]
    other_keys = [k for k in dbs if k != key]
    if not other_keys:
        return np.ones_like(mine)
    other_max = np.stack([dbs[k] for k in other_keys]).max(axis=0)
    gap = mine - other_max
    excess = np.clip(-gap - margin_db, 0.0, max_duck_db)
    factor = (10 ** (-excess / 20.0)).astype(np.float32)
    sm = max(1, int(0.15 * rate))
    if sm > 1: factor = np.convolve(factor, np.ones(sm) / sm, mode='same')
    return np.clip(factor, 10 ** (-max_duck_db / 20.0), 1.0).astype(np.float32)


def cmd_audio(ep, a):
    dur = ep.cfg['duration']
    keys = mic_keys(ep)
    for k in keys:
        out = ep.ed / 'audio' / f'{k}.wav'
        if out.exists() and not a.force: continue
        if left() < 30: print('MORE: run audio again'); return
        s, off = ep.src(k), ep.src_time(k, 0)
        cmd = ['ffmpeg', '-v', 'error', '-y']
        if off > 0: cmd += ['-ss', f'{off:.4f}']
        cmd += ['-i', ep.file(k), '-map', f"0:a:{s.get('stream', 0)}"]
        af = [f"pan=mono|c0=c{s['channel']}"] if s.get('channel') is not None else []
        if off < 0: af.append(f'adelay={int(-off * 1000)}:all=1')
        af.append('apad')
        cmd += ['-af', ','.join(af), '-ac', '1', '-ar', '16000', '-t', f'{dur:.3f}', str(out) + '.tmp.wav']
        run(cmd); os.replace(str(out) + '.tmp.wav', out)
        print('aligned', k)
    mix = ep.ed / 'audio' / 'mix.wav'
    if not mix.exists() or a.force:
        rate = 50
        env_paths = {}
        level_dbs = None
        for k in keys:
            epath = ep.ed / 'audio' / f'gate_{k}.wav'
            if not epath.exists() or a.force:
                if level_dbs is None:
                    level_dbs = {kk: mic_rms_db_series(ep, kk, dur, rate=rate) for kk in keys}
                g = mic_gate_envelope(ep, k, dur, rate=rate) * level_duck_envelope(level_dbs, k, rate=rate)
                write_envelope_wav(epath, np.clip(g, 0.0, 1.0), rate)
            env_paths[k] = epath
        chunk_len = 1800.0
        n_chunks = max(1, int(math.ceil(dur / chunk_len)))
        # Chunk cache must be keyed on the envelope files' actual content, not just a fixed
        # folder name: shutil.rmtree below is best-effort (connected-folder deletion is blocked
        # on this device and fails silently with ignore_errors=True), so a fixed 'mixchunks'
        # folder can leave stale chunks on disk that silently get reused by `if cpath.exists()`
        # below even after the gate envelopes change underneath them. Hashing the envelope
        # files' content means a real envelope change always lands in a fresh folder (forcing
        # a real rebuild) while repeated/resumed calls with the SAME envelopes still reuse the
        # same folder (so resumability across MORE-run calls is preserved).
        env_sig = hashlib.md5(b''.join(Path(p).read_bytes() for p in sorted(env_paths.values()))).hexdigest()[:10]
        chunk_dir = ep.ed / 'audio' / f'mixchunks_{env_sig}'; chunk_dir.mkdir(exist_ok=True)
        for ci in range(n_chunks):
            cpath = chunk_dir / f'{ci:03d}.wav'
            if cpath.exists(): continue
            if left() < 50: print('MORE: run audio again'); return
            cstart = ci * chunk_len; clen = min(chunk_len, dur - cstart)
            cmd, n, mic_inputs = ['ffmpeg', '-v', 'error', '-y'], 0, []
            filt = []
            for k in keys:
                s = ep.src(k); off = ep.src_time(k, cstart)
                if off >= 0: cmd += ['-ss', f'{off:.4f}']
                cmd += ['-i', ep.file(k)]
                mic_idx = n; n += 1
                cmd += ['-ss', f'{cstart:.4f}', '-i', str(env_paths[k])]
                env_idx = n; n += 1
                f = f"[{mic_idx}:a:{s.get('stream', 0)}]"
                f += f"pan=mono|c0=c{s['channel']}," if s.get('channel') is not None else 'aformat=channel_layouts=mono,'
                if off < 0: f += f'adelay={int(-off * 1000)}:all=1,'
                drift = s.get('drift', 0.0)
                if drift:
                    # The '-ss' seek above (off = ep.src_time(k, cstart)) only lands this mic
                    # exactly on master time at the CHUNK START. A mic with nonzero drift then
                    # silently drifts away from true master time for the rest of the chunk (up
                    # to drift*chunk_len, ~45ms/chunk measured on one three-mic
                    # episode) because the rest of the chunk is read at the source's own native rate
                    # with no further correction. Confirmed by direct cross-correlation against
                    # a zero-drift mic's bleed of the same voice (see reference/audio.md):
                    # the measured misalignment matched drift*(m-cstart) almost exactly at every
                    # test point, growing within the chunk and resetting at each boundary. This
                    # was heard as a growing-then-resetting echo specifically from this
                    # mic's own direct signal against its own bleed on the other mics, worse near
                    # the end of each chunk. asetrate+aresample re-times this mic's stream by the
                    # drift factor (a plain linear resample, verified against a numpy resample of
                    # the real file that it reproduces the mathematically-ideal continuous
                    # ep.src_time(k, m) alignment almost exactly, to well under 1ms) so every
                    # second of chunk-local master time consumes (1+drift) seconds of its own
                    # source audio, matching ep.src_time at every instant, not just at cstart.
                    # atempo was tried first (no native-rate probe needed) but its windowed
                    # algorithm didn't reproduce the ideal alignment cleanly even at this tiny
                    # ratio, so this uses a literal resample instead, which is unambiguous.
                    native_sr = src_sample_rate(ep.file(k))
                    f += f'asetrate={round(native_sr * (1.0 + drift))},aresample={native_sr},'
                filt.append(f + f'aresample=48000,aformat=sample_fmts=fltp,highpass=f=70[raw{mic_idx}]')
                filt.append(f'[{env_idx}:a]aresample=48000,aformat=sample_fmts=fltp[env{mic_idx}]')
                filt.append(f'[raw{mic_idx}][env{mic_idx}]amultiply[a{mic_idx}]')
                mic_inputs.append(f'a{mic_idx}')
            filt.append(''.join(f'[{x}]' for x in mic_inputs) + f'amix=inputs={len(mic_inputs)}:normalize=0:duration=longest,'
                        'dynaudnorm=f=300:g=15:m=6,loudnorm=I=-16:TP=-1.5:LRA=11,aresample=48000[o]')
            run(cmd + ['-filter_complex', ';'.join(filt), '-map', '[o]', '-ac', '2', '-t', f'{clen:.3f}', str(cpath) + '.tmp.wav'])
            os.replace(str(cpath) + '.tmp.wav', cpath)
        if any(not (chunk_dir / f'{i:03d}.wav').exists() for i in range(n_chunks)):
            print('MORE: run audio again'); return
        if left() < 20: print('MORE: run audio again'); return
        listfile = chunk_dir / 'list.txt'
        listfile.write_text(''.join(f"file '{(chunk_dir / f'{i:03d}.wav').resolve()}'\n" for i in range(n_chunks)))
        run(['ffmpeg', '-v', 'error', '-y', '-f', 'concat', '-safe', '0', '-i', str(listfile), '-c', 'copy', str(mix) + '.tmp.wav'])
        os.replace(str(mix) + '.tmp.wav', mix)
        shutil.rmtree(chunk_dir, ignore_errors=True)
        print('master mix built (gated)')
    print('DONE audio')


def frame_db(x, sr, hop=0.02):
    n = int(sr * hop); m = len(x) // n
    e = np.sqrt((x[:m * n].reshape(m, n) ** 2).mean(axis=1) + 1e-10)
    return 20 * np.log10(e)


def runs(mask, hop, t0=0.0):
    d = np.diff(np.concatenate([[0], mask.astype(np.int8), [0]]))
    return [[t0 + s * hop, t0 + e * hop] for s, e in zip(np.where(d == 1)[0], np.where(d == -1)[0])]


def smooth(mask, hop, fill=0.4, drop=0.3):
    m = mask.copy()
    for s, e in runs(~m, hop):
        if e - s <= fill and s > 0 and e < len(m) * hop: m[int(round(s / hop)):int(round(e / hop))] = True
    for s, e in runs(m, hop):
        if e - s < drop: m[int(round(s / hop)):int(round(e / hop))] = False
    return m


def cmd_gaps(ep, a):
    x, sr = read_wav(ep.ed / 'audio' / 'mix.wav'); db = frame_db(x, sr, 0.05)
    quiet = smooth(db < np.percentile(db, 95) - 28, 0.05, fill=0.3, drop=1.0)
    wide = ep.cfg['sections'][0].get('wide') if ep.cfg.get('sections') else ep.cfg['master']
    out = [(s, e) for s, e in runs(quiet, 0.05) if e - s >= a.min]
    print(f'{len(out)} silences of {a.min}s or more (master time). Frames saved to _edit/frames/gap_*.jpg')
    for i, (s, e) in enumerate(out[:12]):
        print(f'  {tc(s)} to {tc(e)}  ({e - s:.0f}s)   [{s:.1f} - {e:.1f}]')
        for tag, t in (('before', max(0, s - 20)), ('after', min(ep.cfg['duration'] - 1, e + 20))):
            run(['ffmpeg', '-v', 'error', '-y', '-ss', f'{ep.src_time(wide, t):.2f}', '-i', ep.file(wide), '-frames:v', '1',
                 '-vf', 'scale=640:-2', str(ep.ed / 'frames' / f'gap_{i + 1}_{tag}.jpg')], check=False)


# ---------------------------------------------------------------- who is talking
def diarize(wav_path, start, end, n):
    import sherpa_onnx
    md = MODELS
    cfg = sherpa_onnx.OfflineSpeakerDiarizationConfig(
        segmentation=sherpa_onnx.OfflineSpeakerSegmentationModelConfig(
            pyannote=sherpa_onnx.OfflineSpeakerSegmentationPyannoteModelConfig(
                model=str(md / 'sherpa-onnx-pyannote-segmentation-3-0' / 'model.onnx')), num_threads=4),
        embedding=sherpa_onnx.SpeakerEmbeddingExtractorConfig(model=str(md / 'speaker_embedding.onnx'), num_threads=4),
        clustering=sherpa_onnx.FastClusteringConfig(num_clusters=n), min_duration_on=0.3, min_duration_off=0.4)
    sd = sherpa_onnx.OfflineSpeakerDiarization(cfg)
    x, sr = read_wav(wav_path, start, end - start)
    res = sd.process(x).sort_by_start_time()
    return [(start + r.start, start + r.end, r.speaker) for r in res]


def cmd_turns(ep, a):
    sec = ep.need_section(); s0, s1 = ep.bounds(); hop = 0.02
    by_mic = {}
    for spk in sec['speakers']: by_mic.setdefault(ep.mic_of(spk), []).append(spk)
    dbs = {}
    for k in by_mic:
        x, sr = read_wav(ep.ed / 'audio' / f'{k}.wav', s0, s1 - s0); dbs[k] = frame_db(x, sr, hop)
    n = min(len(v) for v in dbs.values()); turns = {}
    stack = np.stack([dbs[k][:n] for k in by_mic])
    for i, (k, spks) in enumerate(by_mic.items()):
        d = stack[i]; floor = np.percentile(d, 15)
        act = d > max(floor + 12, np.percentile(d, 97) - 30)
        if len(by_mic) > 1:
            others = np.delete(stack, i, axis=0).max(axis=0)
            act &= d > others - a.bleed
        act = smooth(act, hop)
        if len(spks) == 1:
            turns[spks[0]] = [[round(s0 + s, 2), round(s0 + e, 2)] for s, e in runs(act, hop)]
        else:   # several people on one mic: match voices
            dmap = sec.get('voice_map', {}).get(k)
            segs = diarize(ep.ed / 'audio' / f'{k}.wav', s0, s1, len(spks))
            for spk in spks: turns[spk] = []
            for (s, e, c) in segs:
                name = dmap[c] if dmap else spks[c] if c < len(spks) else spks[0]
                turns[name].append([round(s, 2), round(e, 2)])
            if not dmap:
                print(f'Shared mic {k}: voices matched but NOT yet named. Check a few moments by eye, then add '
                      f'"voice_map": {{"{k}": [names in voice order]}} to the section. Voice order now assumed: {spks}')
                for c in range(len(spks)):
                    ex = [f'{tc(s)}' for s, e, cc in segs if cc == c and e - s > 3][:4]
                    print(f'   voice {c} speaks at (master time): {", ".join(ex)}')
    speech = np.zeros(n, bool)
    for spk, tl in turns.items():
        for s, e in tl: speech[int((s - s0) / hop):int((e - s0) / hop)] = True
        print(f'{spk:12} {len(tl):5} turns, {sum(e - s for s, e in tl) / 60:.1f} min talking')
    ep.dump('turns', {'turns': turns, 'speech': [[round(s, 2), round(e, 2)] for s, e in runs(speech, hop, s0)]})
    print('DONE turns')


# ---------------------------------------------------------------- transcribe
def utterances(turns, maxlen=24.0):
    out = []
    for spk, tl in turns.items():
        cur = None
        for s, e in tl:
            if cur and s - cur[1] <= 0.7 and e - cur[0] <= maxlen: cur[1] = e
            else:
                if cur: out.append(cur)
                cur = [s, e, spk]
        if cur: out.append(cur)
    res = []
    for s, e, spk in out:
        while e - s > maxlen + 4: res.append([s, s + maxlen, spk]); s += maxlen
        if e - s >= 0.35: res.append([s, e, spk])
    return sorted(res)


def cmd_transcribe(ep, a):
    import sherpa_onnx
    ep.need_section(); T = ep.load('turns')
    if not T: sys.exit('Run turns first.')
    utts = utterances(T['turns']); done = ep.load('utts', {})
    todo = [u for u in utts if f'{u[2]}|{u[0]:.2f}|{u[1]:.2f}' not in done]
    if todo:
        md = MODELS / 'whisper-turbo'
        rec = sherpa_onnx.OfflineRecognizer.from_whisper(
            encoder=str(md / 'turbo-encoder.int8.onnx'), decoder=str(md / 'turbo-decoder.int8.onnx'),
            tokens=str(md / 'turbo-tokens.txt'), num_threads=4, language=ep.cfg.get('language', 'en'), task='transcribe')
        wavs = {}
        for s, e, spk in todo:
            if left() < 25: break
            k = ep.mic_of(spk)
            if k not in wavs: wavs[k] = wave.open(str(ep.ed / 'audio' / f'{k}.wav'))
            w = wavs[k]; w.setpos(int(max(0, s - 0.15) * 16000))
            x = np.frombuffer(w.readframes(int((e - s + 0.3) * 16000)), dtype=np.int16).astype(np.float32) / 32768
            st = rec.create_stream(); st.accept_waveform(16000, x); rec.decode_stream(st)
            text = st.result.text.strip()
            for wrong, right in ep.cfg.get('spellings', {}).items(): text = re.sub(re.escape(wrong), right, text, flags=re.I)
            done[f'{spk}|{s:.2f}|{e:.2f}'] = text
        ep.dump('utts', done)
    rem = sum(1 for u in utts if f'{u[2]}|{u[0]:.2f}|{u[1]:.2f}' not in done)
    if rem: print(f'MORE: {len(utts) - rem}/{len(utts)} utterances done, run transcribe again'); return
    words = []
    for s, e, spk in utts:
        toks = done[f'{spk}|{s:.2f}|{e:.2f}'].split()
        if not toks: continue
        tot = sum(len(t) + 1 for t in toks); pos = 0
        for t in toks:
            words.append([round(s + (e - s) * pos / tot, 2), round(s + (e - s) * (pos + len(t) + 1) / tot, 2), spk, t])
            pos += len(t) + 1
    words.sort(); ep.dump('words', words)
    print(f'DONE transcribe: {len(words)} words')


# ---------------------------------------------------------------- the cut (EDL)
def load_edl(ep):
    e = ep.load('edl')
    if not e: sys.exit('No cut yet. Run plan first.')
    return e


def save_edl(ep, edl, why):
    old = ep.f('edl')
    if old.exists():
        n = len(list((ep.ed / 'history').glob(f'edl_s{ep.n}_*.json')))
        shutil.copy(old, ep.ed / 'history' / f'edl_s{ep.n}_{n:03d}.json')
    shots = sorted((s for s in edl['shots'] if s['e'] - s['s'] > 0.02), key=lambda s: s['s'])
    last = -1e9
    for s in shots:      # on the frame grid, never overlapping
        s['s'], s['e'] = max(ep.snap(s['s']), last), ep.snap(s['e']); last = max(last, s['e'])
    shots = [s for s in shots if s['e'] - s['s'] > 0.02]
    merged = []
    for s in shots:
        if merged and merged[-1]['cam'] == s['cam'] and abs(merged[-1]['e'] - s['s']) < 1e-3 and not s.get('img') and not merged[-1].get('img'):
            merged[-1]['e'] = s['e']
        else: merged.append(s)
    edl['shots'] = merged; edl.setdefault('log', []).append(why)
    ep.dump('edl', edl)


def out_len(edl): return sum(s['e'] - s['s'] for s in edl['shots'])


def out_to_src(edl, t):
    t = max(0.0, t - olen(edl)); acc = 0.0
    for s in edl['shots']:
        d = s['e'] - s['s']
        if t < acc + d: return s['s'] + (t - acc)
        acc += d
    return edl['shots'][-1]['e']


def src_to_out(edl, m):
    acc = olen(edl)
    for s in edl['shots']:
        if m < s['s']: return acc
        if m < s['e']: return acc + (m - s['s'])
        acc += s['e'] - s['s']
    return acc


def proof_map(ep):
    """the cut the owner watched: their note times refer to this version"""
    p = ep.f('edl_proof')
    return json.loads(p.read_text()) if p.exists() else load_edl(ep)


def remove_range(shots, a, b):
    out = []
    for s in shots:
        if s['e'] <= a or s['s'] >= b: out.append(s); continue
        if s['s'] < a: out.append({**s, 'e': a})
        if s['e'] > b: out.append({**s, 's': b})
    return out


def set_range(shots, a, b, **kw):
    out, placed = [], False
    for s in shots:
        if s['e'] <= a or s['s'] >= b: out.append(s); continue
        if s['s'] < a: out.append({**s, 'e': a})
        mid = {**s, 's': max(s['s'], a), 'e': min(s['e'], b)}
        mid.pop('img', None); mid.pop('focus_y', None); mid.update(kw)
        if kw.get('img') and placed and abs(out[-1]['e'] - mid['s']) < 1e-3: out[-1]['e'] = mid['e']
        else: out.append(mid); placed = True
        if s['e'] > b: out.append({**s, 's': b})
    return out


def quiet_near(ep, t, reach=0.3):
    """nearest moment of silence to master time t (so cuts never clip a word)"""
    sp = (ep.load('turns') or {}).get('speech', [])
    for s, e in sp:
        if s < t < e:
            if t - s <= reach: return max(s - 0.05, t - reach)
            if e - t <= reach: return min(e + 0.05, t + reach)
            return t
    return t


def cmd_plan(ep, a):
    sec = ep.need_section(); T = ep.load('turns')
    if not T: sys.exit('Run turns first.')
    s0, s1 = ep.bounds(); g = 0.1; n = int((s1 - s0) / g)
    names = list(sec['speakers']); wide = sec.get('wide')
    cam = {k: sec['speakers'][k].get('cam') or wide for k in names}
    act = np.zeros((len(names), n), np.float32)
    for i, k in enumerate(names):
        for s, e in T['turns'].get(k, []): act[i, max(0, int((s - s0) / g)):min(n, int((e - s0) / g))] = 1
    win = int(2.0 / g); ker = np.ones(win) / win
    load = np.stack([np.convolve(r, ker, mode='same') for r in act])
    # Rule: a short response doesn't steal the shot from someone mid-monologue, even
    # once their rolling 'load' crosses the usual switch threshold (a burst of brief, close-
    # together interjections can do that on its own). A turn of MONO_MIN+ seconds counts as a
    # monologue; while the current holder is inside one, only switch to a challenger who is
    # ALSO inside a turn that long right now, i.e. a real handoff, not a quick reaction.
    MONO_MIN = 4.0
    long_turn = np.zeros((len(names), n), bool)
    for i, k in enumerate(names):
        for s, e in T['turns'].get(k, []):
            if e - s >= MONO_MIN: long_turn[i, max(0, int((s - s0) / g)):min(n, int((e - s0) / g))] = True
    holder = np.zeros(n, int); cur = int(np.argmax(act[:, :int(30 / g)].sum(axis=1)))
    for t in range(n):
        j = int(np.argmax(load[:, t]))
        if load[j, t] > 0.3 and load[j, t] > load[cur, t] + 0.1:
            if not (long_turn[cur, t] and not long_turn[j, t]): cur = j
        holder[t] = cur
    crosstalk = (np.sort(load, axis=0)[-2] > 0.4) if len(names) > 1 and wide else np.zeros(n, bool)
    lab = [wide if crosstalk[t] else cam[names[holder[t]]] for t in range(n)]
    # runs of the same camera
    R = []
    for t in range(n):
        if R and R[-1][2] == lab[t]: R[-1][1] = t + 1
        else: R.append([t, t + 1, lab[t]])
    # snap each change to the new speaker's first word, a breath early
    onsets = sorted(s for k in names for s, e in T['turns'].get(k, []) if e - s >= 0.8)
    for i in range(1, len(R)):
        t = s0 + R[i][0] * g
        near = [o for o in onsets if abs(o - t) <= 1.2]
        if near:
            nt = int((min(near, key=lambda o: abs(o - t)) - 0.15 - s0) / g)
            if R[i - 1][0] < nt < R[i][1]: R[i - 1][1] = R[i][0] = nt
    # no shot shorter than the minimum: fold short shots into the one before
    ms = int(a.min_shot / g); M = []
    for r in R:
        if M and (r[1] - r[0] < ms or M[-1][2] == r[2]): M[-1][1] = r[1]
        else: M.append(r)
    # quick back-and-forth: stay on the wide instead of ping-ponging
    if wide:
        i = 0
        while i + 3 < len(M):
            if (M[i + 3][0] - M[i][1]) * g <= 7.0 and all((m[1] - m[0]) * g < 5 for m in M[i + 1:i + 3]):
                M[i + 1][1] = M[i + 2][1]; M[i + 1][2] = wide; del M[i + 2]
            i += 1
    # long stretches on one person: reaction shot of the listener or a breath on the wide
    out, flip = [], 0
    for b0, b1, c in M:
        d = (b1 - b0) * g
        if c == wide or d < a.relief * 1.4 or len(names) < 2:
            out.append([b0, b1, c]); continue
        t, last_spk = b0, names[holder[min(n - 1, b0 + 5)]]
        while (b1 - t) * g > a.relief * 1.4:
            cut = t + int(a.relief / g)
            sil = [k for k in range(cut - int(4 / g), cut + int(4 / g)) if 0 <= k < n and act[:, k].sum() == 0]
            if sil: cut = min(sil, key=lambda k: abs(k - cut))
            others = [k for k in names if k != last_spk and cam[k] != wide and cam[k] != c]
            if flip % 2 == 0 and others:
                prev = [names[holder[k]] for k in range(max(0, b0 - int(60 / g)), b0) if names[holder[k]] in others]
                alt, ln = cam[prev[-1] if prev else others[0]], int(3.0 / g)
            else: alt, ln = (wide or c), int(5.0 / g)
            if cut + ln > b1 - ms or cut - t < ms: break
            out += [[t, cut, c], [cut, cut + ln, alt]]; t = cut + ln; flip += 1
        out.append([t, b1, c])
    shots = [{'s': s0 + b0 * g, 'e': s0 + b1 * g, 'cam': c} for b0, b1, c in out if b1 > b0]
    # tighten dead air
    trimmed = 0
    sp = T['speech']
    gaps = [(sp[i][1], sp[i + 1][0]) for i in range(len(sp) - 1)]
    if sp: gaps = [(s0, sp[0][0])] + gaps + [(sp[-1][1], s1)]
    for i, (gs, ge) in enumerate(gaps):
        edge = i == 0 or i == len(gaps) - 1
        keep = 1.0 if edge else a.keep
        if ge - gs > (2.0 if edge else a.dead_air):
            if i == 0: x, y = gs, ge - keep
            elif edge: x, y = gs + keep, ge
            else: x, y = gs + keep / 2, ge - keep / 2
            shots = remove_range(shots, x, y); trimmed += y - x
    edl = {'shots': shots, 'log': []}
    if wide and shots:      # open and close on the room
        L = out_len(edl)
        edl['shots'] = set_range(edl['shots'], shots[0]['s'], out_to_src(edl, a.open_wide), cam=wide)
        edl['shots'] = set_range(edl['shots'], out_to_src(edl, L - 4.0), shots[-1]['e'], cam=wide)
    save_edl(ep, edl, 'plan'); edl = load_edl(ep)
    cams = {}
    for s in edl['shots']: cams[s['cam']] = cams.get(s['cam'], 0) + s['e'] - s['s']
    L = out_len(edl)
    print(f'Cut planned: {tc(L)} long, {len(edl["shots"])} shots, average {L / len(edl["shots"]):.1f}s, dead air removed {trimmed:.0f}s')
    for c, d in cams.items(): print(f'   {c:8} {100 * d / L:4.0f}% of screen time')


def words_out(ep, edl):
    out = []
    for s, e, spk, w in ep.load('words', []):
        for sh in edl['shots']:
            if sh['s'] <= s < sh['e']: out.append((src_to_out(edl, s), spk, w)); break
    return out


def cmd_script(ep, a):
    edl = proof_map(ep) if a.proof else load_edl(ep)
    lo = parse_tc(a.frm) if a.frm else 0; hi = parse_tc(a.to) if a.to else 1e9
    line, spk0, t0, last = [], None, 0, 0
    def flush():
        if line: print(f'[{tc(t0)}] {spk0}: {" ".join(line)}')
    for t, spk, w in words_out(ep, edl):
        if not lo <= t <= hi: continue
        if spk != spk0 or (line and (t - last > 1.5 or (len(line) > 28 and line[-1][-1:] in '.?!'))):
            flush(); line, spk0, t0 = [], spk, t
        line.append(w); last = t
    flush()


def show_context(ep, t, win=8.0):
    pm, edl = proof_map(ep), load_edl(ep)
    m = out_to_src(pm, t)
    print(f'--- proof {tc(t)}  =  footage {tc(m)} ({m:.2f}s)')
    acc = olen(pm)
    for s in pm['shots']:
        d = s['e'] - s['s']
        if acc + d > t - win and acc < t + win:
            mark = ' <<' if acc <= t < acc + d else ''
            print(f'   shot {tc(acc)}-{tc(acc + d)} {s["cam"]}{" + b-roll " + Path(s["img"]).name if s.get("img") else ""}{mark}')
        if acc > 0 and acc - 0.01 < t + win and acc > t - win and abs(s['s'] - prev_e) > 0.05:
            print(f'   (cut here at {tc(acc)}: {s["s"] - prev_e:.1f}s of footage removed)')
        prev_e = s['e']; acc += d
    ws = [(tt, spk, w) for tt, spk, w in words_out(ep, pm) if abs(tt - t) <= win]
    line, spk0 = [], None
    for tt, spk, w in ws:
        if spk != spk0:
            if line: print('   ' + ' '.join(line))
            line, spk0 = [f'[{tc(tt)}] {spk}:'], spk
        line.append(('>>' if abs(tt - t) < 0.3 else '') + w)
    if line: print('   ' + ' '.join(line))
    sp = (ep.load('turns') or {}).get('speech', [])
    for i in range(len(sp) - 1):
        gs, ge = sp[i][1], sp[i + 1][0]
        if ge - gs >= 0.8 and abs((gs + ge) / 2 - m) < win:
            print(f'   silence {tc(src_to_out(pm, gs))} for {ge - gs:.1f}s (footage)')


def cmd_context(ep, a): show_context(ep, parse_tc(a.at), a.win)


def do_cut(ep, t_out, secs=None, to_out=None, exact=False):
    pm, edl = proof_map(ep), load_edl(ep)
    x = out_to_src(pm, t_out); y = out_to_src(pm, to_out if to_out is not None else t_out + secs)
    if not exact: x, y = quiet_near(ep, x), quiet_near(ep, y)
    edl['shots'] = remove_range(edl['shots'], x, y)
    save_edl(ep, edl, f'cut {tc(t_out)} {y - x:.1f}s'); print(f'cut {y - x:.1f}s at proof {tc(t_out)}')


def cmd_cut(ep, a):
    do_cut(ep, parse_tc(a.at), a.secs, parse_tc(a.to) if a.to else None, a.exact)


def cmd_cam(ep, a):
    pm, edl = proof_map(ep), load_edl(ep); t = parse_tc(a.at)
    if a.cam not in ep.cfg['sources']: sys.exit(f'unknown camera {a.cam}')
    x = out_to_src(pm, t); y = out_to_src(pm, parse_tc(a.to) if a.to else t + a.secs)
    edl['shots'] = set_range(edl['shots'], x, y, cam=a.cam)
    save_edl(ep, edl, f'cam {a.cam} {tc(t)}'); print(f'{a.cam} for {y - x:.1f}s at proof {tc(t)}')


def cmd_silence(ep, a):
    pm, edl = proof_map(ep), load_edl(ep); t = parse_tc(a.at); m = out_to_src(pm, t)
    kept = [(s['s'], s['e']) for s in edl['shots']]
    sp = [(s, e) for s, e in (ep.load('turns') or {}).get('speech', [])]
    # a "silence" on the proof is any stretch with nobody talking, measured across what is kept
    best = None
    for i in range(len(sp) - 1):
        gs, ge = sp[i][1], sp[i + 1][0]
        dist = 0 if gs <= m <= ge else min(abs(gs - m), abs(ge - m))
        if dist <= a.reach and (best is None or dist < best[0]): best = (dist, gs, ge)
    if not best:
        if m < sp[0][0] + a.reach: best = (0, ep.bounds()[0], sp[0][0])
        else: sys.exit('no silence found near that time; use cut instead')
    _, gs, ge = best
    cur = sum(max(0, min(e, ge) - max(s, gs)) for s, e in kept)
    if cur <= a.keep + 0.05: print(f'silence there is already {cur:.1f}s'); return
    drop = cur - a.keep; mid = (gs + ge) / 2
    edl['shots'] = remove_range(edl['shots'], mid - drop / 2, mid + drop / 2) if drop < ge - gs else remove_range(edl['shots'], gs + a.keep / 2, ge - a.keep / 2)
    save_edl(ep, edl, f'silence {tc(t)} to {a.keep}s'); print(f'silence at proof {tc(t)}: {cur:.1f}s -> {a.keep:.1f}s')


def cmd_undo(ep, a):
    h = sorted((ep.ed / 'history').glob(f'edl_s{ep.n}_*.json'))
    if not h: sys.exit('nothing to undo')
    shutil.copy(h[-1], ep.f('edl')); h[-1].rename(h[-1].with_suffix('.undone'))
    print('last change undone; cut is', tc(out_len(load_edl(ep))))


NOTE = re.compile(r'^\s*((?:\d+:)?\d*:\d{1,2}(?:\.\d+)?)\s*[-:,]?\s*(.*)$')


def cmd_notes(ep, a):
    text = Path(a.file).read_text() if a.file else a.text.replace(';', '\n')
    todo = []
    for ln in text.splitlines():
        m = NOTE.match(ln)
        if not m:
            if ln.strip(): todo.append((None, ln.strip()))
            continue
        t, body = parse_tc(m.group(1)), m.group(2).strip()
        c = re.match(r'^(?:cut|remove|trim|delete)\s+(\d+(?:\.\d+)?)\s*(?:s|sec|secs|seconds?)\.?$', body, re.I)
        r = re.match(r'^(?:cut|remove|delete)\s+(?:to|until|through)\s+((?:\d+:)?\d*:\d{1,2})\.?$', body, re.I)
        if c: do_cut(ep, t, secs=float(c.group(1)))
        elif r: do_cut(ep, t, to_out=parse_tc(r.group(1)))
        else: todo.append((t, body))
    print(f'\n{len(todo)} note(s) need a judgment call:')
    for t, body in todo:
        print(f'\nNOTE {tc(t) if t is not None else ""}: {body}')
        if t is not None: show_context(ep, t, 6.0)


def words_master(ep, edl):
    """kept words (inside a non-broll shot), in master/footage time"""
    out = []
    for s, e, spk, w in ep.load('words', []):
        for sh in edl['shots']:
            if sh['s'] <= s < sh['e'] and not sh.get('img'): out.append((s, e, spk, w)); break
    return out


def caption_cues(ep, edl, max_chars=36, max_gap=0.6):
    """group kept words into caption lines, in master/footage time"""
    words = words_master(ep, edl)
    cues, cur, spk0, t0, last_e = [], [], None, 0.0, 0.0
    def flush():
        if cur: cues.append({'s': t0, 'e': max(last_e + 0.15, t0 + 0.9), 'text': ' '.join(cur)})
    for s, e, spk, w in words:
        line_len = sum(len(x) for x in cur) + len(cur) + len(w)
        if cur and (spk != spk0 or s - last_e > max_gap or line_len > max_chars):
            flush(); cur = []
        if not cur: t0 = s
        cur.append(w); spk0, last_e = spk, e
    flush()
    for i in range(len(cues) - 1): cues[i]['e'] = min(cues[i]['e'], cues[i + 1]['s'])
    return cues


def local_cues(cues, p):
    """cues overlapping piece p, clipped and shifted to the piece's own 0-based time"""
    out = []
    for c in cues:
        if c['e'] <= p['s'] or c['s'] >= p['e']: continue
        a, b = max(0.0, c['s'] - p['s']), min(p['e'], c['e']) - p['s']
        if b > a + 0.05: out.append((round(a, 3), round(b, 3), c['text']))
    return out


def srt_tc(t):
    h, r = divmod(max(0.0, t), 3600); m, s = divmod(r, 60)
    return f'{int(h):02d}:{int(m):02d}:{int(s):02d},{int(round((s % 1) * 1000)):03d}'


def write_srt(path, cues):
    path.write_text('\n'.join(f'{i}\n{srt_tc(a)} --> {srt_tc(b)}\n{text}\n' for i, (a, b, text) in enumerate(cues, 1)))


# ---------------------------------------------------------------- rendering
MODES = {'proof': dict(w=640, h=360, crf=30, preset='ultrafast', grid=30.0),
         'final': dict(w=1920, h=1080, crf=18, preset='fast', grid=20.0),
         'vertical': dict(w=1080, h=1920, crf=18, preset='fast', grid=1e9)}


def pieces(ep, edl, grid):
    """split the cut into render chunks on a footage-time grid, so an edit only touches its own chunk"""
    chunks, cur, key = [], [], None
    for s in edl['shots']:
        parts, x = [], s['s']
        while not s.get('img') and math.floor((x + 1e-6) / grid) < math.floor((s['e'] - 1e-3) / grid):
            nx = math.ceil((math.floor((x + 1e-6) / grid) + 1) * grid * ep.fps() - 1e-6) / ep.fps(); parts.append({**s, 's': x, 'e': nx}); x = nx
        parts.append({**s, 's': x, 'e': s['e']})
        for p in parts:
            if p['e'] - p['s'] < 0.5 / ep.fps(): continue
            k = math.floor((p['s'] + 1e-6) / grid)
            if k != key and cur: chunks.append(cur); cur = []
            key = k; cur.append(p)
    if cur: chunks.append(cur)
    return chunks


def render_chunk(ep, chunk, mode, out, crop=None, captions=None):
    M, fps = MODES[mode], ep.cfg.get('fps_frac', '30/1')
    W, H = M['w'], M['h']; cmd, filt, n = ['ffmpeg', '-v', 'error', '-y'], [], 0
    for i, p in enumerate(chunk):
        d = p['e'] - p['s']; nf = max(1, round(d * ep.fps()))
        cmd += ['-ss', f"{max(0, ep.src_time(p['cam'], p['s'])):.4f}", '-t', f'{d + 1.0:.3f}', '-i', ep.file(p['cam'])]
        vi = n; n += 1
        if mode == 'vertical':
            cx = (crop or {}).get(p['cam'], 0.5)
            base = f"[{vi}:v:0]scale=-2:{H},crop={W}:{H}:(iw-{W})*{cx}:0"
        else:
            base = f"[{vi}:v:0]scale={W}:{H}:force_original_aspect_ratio=decrease,pad={W}:{H}:(ow-iw)/2:(oh-ih)/2"
        base += f",fps={fps},tpad=stop_mode=clone:stop_duration=2,trim=end_frame={nf},setpts=PTS-STARTPTS,setsar=1,format=yuv420p"
        if p.get('img'):
            fi, fo = min(0.25, d / 4), min(0.2, d / 4); fy = p.get('focus_y', 0.5)
            cmd += ['-loop', '1', '-framerate', fps, '-t', f'{d + 0.5:.3f}', '-i', p['img']]
            ii = n; n += 1
            filt.append(base + f'[b{i}]')
            filt.append(f"[{ii}:v]scale={int(W * 1.08)}:{int(H * 1.08)}:force_original_aspect_ratio=increase,"
                        f"crop={int(W * 1.08)}:{int(H * 1.08)}:(iw-ow)/2:(ih-oh)*{fy},"
                        f"scale=w='{W}*(1.08-0.05*t/{d:.3f})':h=-2:eval=frame,crop={W}:{H},setsar=1,format=yuva420p,"
                        f"fade=t=in:st=0:d={fi:.2f}:alpha=1,fade=t=out:st={d - fo:.3f}:d={fo:.2f}:alpha=1[g{i}]")
            filt.append(f'[b{i}][g{i}]overlay=(W-w)/2:(H-h)/2:shortest=1,trim=end_frame={nf},setpts=PTS-STARTPTS[v{i}]')
        else:
            lc = local_cues(captions, p) if captions else []
            if lc:
                srt = ep.ed / 'cap_tmp' / f'c{i}_{int(p["s"] * 1000)}.srt'
                srt.parent.mkdir(parents=True, exist_ok=True)
                write_srt(srt, lc)
                fs = max(14, round(H * 0.07)); mv = round(H * 0.08)
                base += (f",subtitles=filename='{srt}':force_style='FontName=Lato,FontSize={fs},"
                         f"PrimaryColour=&H00FFFFFF,OutlineColour=&H00000000,BorderStyle=3,Outline=1,MarginV={mv},Alignment=2'")
            tt = title_for(getattr(render, 'titles', None), p)
            if tt:
                png = title_png(ep, tt, W, H); ls = tt['m'] - p['s']
                cmd += ['-loop', '1', '-framerate', fps, '-t', f'{d + 0.5:.3f}', '-i', str(png)]
                ti = n; n += 1
                filt.append(base + f'[q{i}]')
                filt.append(f"[{ti}:v]format=rgba,fade=t=in:st={ls:.3f}:d=0.4:alpha=1,fade=t=out:st={ls + tt['secs'] - 0.4:.3f}:d=0.4:alpha=1[t{i}]")
                filt.append(f'[q{i}][t{i}]overlay=0:0:eof_action=pass,trim=end_frame={nf},setpts=PTS-STARTPTS,format=yuv420p[v{i}]')
            else: filt.append(base + f'[v{i}]')
    filt.append(''.join(f'[v{i}]' for i in range(len(chunk))) + f'concat=n={len(chunk)}:v=1:a=0[o]')
    cmd += ['-filter_complex', ';'.join(filt), '-map', '[o]', '-an', '-c:v', 'libx264', '-preset', M['preset'], '-crf', str(M['crf']),
            '-pix_fmt', 'yuv420p', '-video_track_timescale', '90000', str(out)]
    run(cmd)


def build_audio(ep, edl, out):
    src = wave.open(str(ep.ed / 'audio' / (ep.sec or {}).get('mix', 'mix.wav'))); sr, ch = src.getframerate(), src.getnchannels()
    dst = wave.open(str(out), 'wb'); dst.setnchannels(ch); dst.setsampwidth(2); dst.setframerate(sr)
    fade = int(0.008 * sr); ramp = np.linspace(0, 1, fade, dtype=np.float32)[:, None]
    spans = []
    for s in edl['shots']:
        if spans and abs(spans[-1][1] - s['s']) < 1e-3: spans[-1][1] = s['e']
        else: spans.append([s['s'], s['e']])
    fps = ep.fps()
    for a0, a1 in spans:
        n = int(round(round((a1 - a0) * fps) / fps * sr)); src.setpos(min(int(round(a0 * sr)), src.getnframes()))
        x = np.frombuffer(src.readframes(n), dtype=np.int16).reshape(-1, ch).astype(np.float32)
        if len(x) < n: x = np.vstack([x, np.zeros((n - len(x), ch), np.float32)])
        if len(x) > 2 * fade: x[:fade] *= ramp; x[-fade:] *= ramp[::-1]
        dst.writeframes(x.astype(np.int16).tobytes())
    dst.close()


def render(ep, edl, mode, out, crop=None, captions=None, tag=''):
    render.titles = edl.get('titles') if mode != 'vertical' else None
    chunks = pieces(ep, edl, MODES[mode]['grid']); files, missing = [], 0
    for t in (render.titles or []) if not tag else []:
        if not any(title_for([t], p) for ch in chunks for p in ch):
            print(f'NOTE: the name title for {t["name"]} no longer fits its shot after an edit. Run titles again.')
    for ch in chunks:
        sig = json.dumps([[p['cam'], round(p['s'], 4), round(p['e'], 4), p.get('img'), p.get('focus_y')] for p in ch]) + mode + json.dumps(crop or {}) \
            + json.dumps([[ep.src(p['cam']).get('offset', 0), ep.src(p['cam']).get('drift', 0)] for p in ch]) \
            + (json.dumps([local_cues(captions, p) for p in ch]) if captions else '') \
            + json.dumps([[t['name'], t['role'], t['m'], t['secs']] for p in ch for t in [title_for(render.titles, p)] if t and not p.get('img')])
        f = ep.ed / 'chunks' / f"{mode}_{hashlib.md5(sig.encode()).hexdigest()[:14]}.mp4"
        files.append(f)
        if f.exists(): continue
        if left() < getattr(render, 'last', 20) * 1.5 + 8: missing += 1; continue
        t = time.time(); tmp = f.with_suffix('.tmp.mp4'); render_chunk(ep, ch, mode, tmp, crop, captions); os.replace(tmp, f)
        render.last = time.time() - t
    if missing:
        print(f'MORE: {len(chunks) - missing}/{len(chunks)} parts rendered, run again'); return False
    lst = ep.ed / f'list_{mode}{tag}.txt'
    lst.write_text(''.join(f"file '{f}'\n" for f in files))
    aud = ep.ed / f'audio_{mode}_s{ep.n}{tag}.wav'; build_audio(ep, edl, aud)
    ab = '96k' if mode == 'proof' else '192k'
    run(['ffmpeg', '-v', 'error', '-y', '-f', 'concat', '-safe', '0', '-i', str(lst), '-i', str(aud), '-map', '0:v', '-map', '1:a',
         '-c:v', 'copy', '-c:a', 'aac', '-b:a', ab, '-movflags', '+faststart', str(out)])
    return True


def sec_name(ep): return re.sub(r'[^\w\- ]', '', ep.sec.get('name') or f'{ep.cfg["name"]} part {ep.n}').strip()


def cmd_proof(ep, a):
    ep.need_section(); edl = load_edl(ep)
    v = ep.cfg.setdefault('proof_v', {}).get(str(ep.n), 0) + 1
    out = ep.dir / f'{sec_name(ep)} PROOF v{v}.mp4'
    cues = caption_cues(ep, edl) if a.captions else None
    if render(ep, edl, 'proof', out, captions=cues) and finish_open(ep, edl, 'proof', out):
        ep.cfg['proof_v'][str(ep.n)] = v; ep.save(); shutil.copy(ep.f('edl'), ep.f('edl_proof'))
        print(f'DONE proof v{v}: {out.name}  length {tc(out_len(edl) + olen(edl))}  size {out.stat().st_size / 1e6:.0f} MB')


def cmd_final(ep, a):
    ep.need_section(); edl = load_edl(ep)
    if a.height: MODES['final'].update(h=a.height, w=int(a.height * 16 / 9 / 2) * 2)
    out = ep.dir / f'{sec_name(ep)} FINAL.mp4'
    cues = caption_cues(ep, edl) if a.captions else None
    if render(ep, edl, 'final', out, captions=cues) and finish_open(ep, edl, 'final', out):
        chk = ffprobe(out)      # a file cut off mid-write still looks complete; probe it before calling it done
        if not chk or abs(chk['duration'] - out_len(edl) - olen(edl)) > 1.0:
            sys.exit('The final file did not finish writing. Run final again: every part is cached, so only the last step repeats.')
        print(f'DONE final: {out.name}  length {tc(out_len(edl) + olen(edl))}')


def cmd_clip(ep, a):
    sec = ep.need_section(); pm = proof_map(ep) if a.proof else load_edl(ep); T = ep.load('turns')['turns']
    x, y = out_to_src(pm, parse_tc(a.frm)), out_to_src(pm, parse_tc(a.to))
    shots = [dict(s) for s in remove_range(remove_range(pm['shots'], -1e9, x), y, 1e9)]
    cam = {k: d.get('cam') for k, d in sec['speakers'].items()}
    for s in shots:      # a vertical clip stays on a person: swap the wide for whoever is talking
        s.pop('img', None)
        if s['cam'] == sec.get('wide') or a.speaker:
            talk = {k: sum(max(0, min(e, s['e']) - max(b, s['s'])) for b, e in T.get(k, [])) for k in cam if cam[k]}
            who = a.speaker or (max(talk, key=talk.get) if talk else None)
            if who and cam.get(who): s['cam'] = cam[who]
    crop = {d['cam']: d.get('crop_x', 0.5) for d in sec['speakers'].values() if d.get('cam')}
    out = Path(a.out) if a.out else ep.dir / f'{sec_name(ep)} CLIP {a.frm.replace(":", ".")}.mp4'
    if render(ep, {'shots': shots}, 'vertical', out, crop): print(f'DONE clip: {out}  ({y - x:.1f}s of footage)')


# ---------------------------------------------------------------- brand pack
def brand_of(ep, need=None):
    import brand as B
    d = ep.cfg.get('brand')
    if not d: sys.exit('No brand pack set for this episode. Run: brand --ep <episode folder> --dir <brand pack folder>')
    return B.require(d, need or B.NEEDS['longform'])


def cmd_brand(ep, a):
    import brand as B
    b = B.require(a.dir, B.NEEDS['longform'])
    ep.cfg['brand'] = str(Path(a.dir).expanduser().resolve()); ep.save()
    print(f'DONE brand: {b["name"]} is complete and set for this episode')


# ---------------------------------------------------------------- name titles
def _one_chunk(m, secs):
    """a title must sit inside one render chunk in every mode, so it is drawn once and cached with its shot"""
    return all(math.floor((m + 1e-6) / g) == math.floor((m + secs - 1e-3) / g) for g in (MODES['proof']['grid'], MODES['final']['grid']))


def cmd_titles(ep, a):
    sec = ep.need_section(); edl = load_edl(ep)
    if a.clear:
        edl.pop('titles', None); save_edl(ep, edl, 'titles cleared'); print('name titles removed'); return
    b = brand_of(ep, ('identity', 'colors', 'fonts', 'titles')); T = (ep.load('turns') or {}).get('turns', {}); out = []
    for name, d in sec['speakers'].items():
        cam = d.get('cam'); full = d.get('full_name') or name
        role = d.get('title') if d.get('title') is not None else b['titles'].get(full)
        if not cam: print(f'{name}: no close-up camera, so no title'); continue
        if role is None:
            sys.exit(f'No role for "{full}". Add them under "titles" in brand.json, or set "full_name" and "title" for {name} in episode.json.')
        for s in edl['shots']:
            if s['cam'] != cam or s.get('img') or s['e'] - s['s'] < a.secs + 1.2: continue
            talk = sum(max(0, min(e, s['e']) - max(x, s['s'])) for x, e in T.get(name, []))
            if T and talk < 0.5 * (s['e'] - s['s']): continue
            m = ep.snap(s['s'] + 0.6)
            while m + a.secs + 0.4 <= s['e'] and not _one_chunk(m, a.secs): m = ep.snap(m + 0.5)
            if m + a.secs + 0.4 > s['e']: continue
            out.append({'name': full, 'role': role, 'm': m, 'secs': a.secs})
            print(f'{full} ({role}): title at proof {tc(src_to_out(edl, m))}'); break
        else: print(f'{name}: no close-up long enough for a title yet')
    edl['titles'] = out; save_edl(ep, edl, f'titles x{len(out)}')
    print(f'DONE titles: {len(out)} placed. They show in the next proof and in every exported timeline.')


def title_png(ep, t, W, H):
    import titles as TT
    b = brand_of(ep, ('colors', 'fonts'))
    key = hashlib.md5(f"{t['name']}|{t['role']}|{W}x{H}|{b['colors']['accent']}|{b['fonts']['heading']}".encode()).hexdigest()[:10]
    p = ep.ed / 'titles' / f'title_{key}.png'
    if not p.exists(): TT.lower_third(b, t['name'], t['role'], W, H, p)
    return p


def title_for(edl_titles, p):
    for t in edl_titles or []:
        if p['s'] - 1e-3 <= t['m'] and t['m'] + t['secs'] <= p['e'] + 1e-3: return t
    return None


# ---------------------------------------------------------------- the open: trailer, splash, intro, sting
def olen(edl): return float((edl.get('open') or {}).get('len', 0.0))


def _frames(ep, secs): return max(1, round(secs * ep.fps()))


def _talker_cam(ep, x, y):
    sec = ep.sec; T = (ep.load('turns') or {}).get('turns', {})
    talk = {k: sum(max(0, min(e, y) - max(b, x)) for b, e in T.get(k, [])) for k in sec['speakers']}
    who = max(talk, key=talk.get) if talk and max(talk.values()) > 0 else None
    return (sec['speakers'][who].get('cam') if who else None) or sec.get('wide') or ep.cfg['master']


def _media_secs(path):
    p = run(['ffprobe', '-v', 'error', '-show_entries', 'format=duration', '-of', 'csv=p=0', str(path)])
    return float(p.stdout.strip())


def open_layout(ep, edl):
    """the parts that play before the conversation, in order. Order is fixed:
    trailer, brand splash, recorded intro, short sting (a different clip from the splash), then the episode."""
    o = edl.get('open') or {}; parts = []
    tr, intro = o.get('trailer') or [], o.get('intro') or []
    if not tr and not intro: return parts
    b = brand_of(ep)
    if tr: parts.append({'kind': 'shots', 'role': 'trailer', 'shots': tr})
    parts.append({'kind': 'file', 'role': 'splash', 'path': str(b['_dir'] / b['splash'])})
    if intro:
        parts.append({'kind': 'shots', 'role': 'intro', 'shots': intro})
        parts.append({'kind': 'file', 'role': 'sting', 'path': str(b['_dir'] / b['sting'])})
    for p in parts:
        p['frames'] = sum(_frames(ep, s['e'] - s['s']) for s in p['shots']) if p['kind'] == 'shots' else _frames(ep, _media_secs(p['path']))
    return parts


def _save_open(ep, edl, why):
    o = edl.get('open') or {}
    if not o.get('trailer') and not o.get('intro'): edl.pop('open', None)
    else: edl['open'] = o; o['len'] = sum(p['frames'] for p in open_layout(ep, edl)) / ep.fps()
    save_edl(ep, edl, why)
    parts = open_layout(ep, edl) if edl.get('open') else []
    acc = 0.0
    for p in parts:
        d = p['frames'] / ep.fps(); print(f'   {tc(acc)}  {p["role"]:8} {d:.1f}s'); acc += d
    if parts: print(f'   {tc(acc)}  episode\nThe open adds {acc:.1f}s. Times in the next proof include it.')


RANGE = re.compile(r'^\s*((?:\d+:)*\d+(?:\.\d+)?)\s*(?:-|to)\s*((?:\d+:)*\d+(?:\.\d+)?)\s*$')


def cmd_trailer(ep, a):
    ep.need_section(); edl = load_edl(ep); pm = proof_map(ep)
    o = edl.setdefault('open', {})
    if a.clear:
        o.pop('trailer', None); o.pop('music', None); _save_open(ep, edl, 'trailer cleared'); print('trailer removed'); return
    if not a.lines: sys.exit('--lines needed: proof time ranges, for example "12:40-12:46; 25:10-25:15.5"')
    brand_of(ep); shots, total, count = [], 0.0, 0
    for part in re.split(r'[;\n]+', a.lines):
        if not part.strip(): continue
        m = RANGE.match(part)
        if not m: sys.exit(f'could not read "{part.strip()}" (use start-end, for example 12:40-12:46)')
        x, y = out_to_src(pm, parse_tc(m.group(1))), out_to_src(pm, parse_tc(m.group(2)))
        x, y = ep.snap(quiet_near(ep, x)), ep.snap(quiet_near(ep, y))
        if y - x < 0.5: sys.exit(f'"{part.strip()}" is shorter than half a second')
        line = [{'cam': s['cam'], 's': s['s'], 'e': s['e']} for s in remove_range(remove_range(edl['shots'], -1e9, x), y, 1e9)]
        if not line or abs(sum(s['e'] - s['s'] for s in line) - (y - x)) > 0.05:
            line = [{'cam': _talker_cam(ep, x, y), 's': x, 'e': y}]      # the line was trimmed out of the episode: take it straight from the footage
        if a.tight:
            for s in line: s['cam'] = _talker_cam(ep, s['s'], s['e'])
        shots += line; total += y - x; count += 1
        print(f'   line {count} at {tc(parse_tc(m.group(1)))}: {y - x:.1f}s')
    o['trailer'] = shots; o['lines'] = count; o['last_line'] = sum(s['e'] - s['s'] for s in line); o['caption'] = not a.no_caption
    if a.music:
        if not Path(a.music).exists(): sys.exit(f'music file not found: {a.music}')
        o['music'] = str(Path(a.music).expanduser().resolve())
    if not 25 <= total <= 55: print(f'NOTE: the trailer runs {total:.0f}s. About 30 to 50 seconds of whole thoughts is the target.')
    _save_open(ep, edl, f'trailer {count} lines {total:.1f}s')
    print(f'DONE trailer: {count} lines, {total:.1f}s' + ('' if o.get('music') else ' (no music bed: pass --music <file> to add one)'))


def cmd_open(ep, a):
    ep.need_section(); edl = load_edl(ep); o = edl.setdefault('open', {})
    if a.clear:
        edl.pop('open', None); save_edl(ep, edl, 'open cleared'); print('open removed: the episode starts on the conversation'); return
    if a.no_intro: o.pop('intro', None)
    if a.intro_src:
        m = RANGE.match(a.intro_src)
        if not m: sys.exit('--intro-src takes footage times, for example 1:28:39.6-1:29:00.5')
        x, y = ep.snap(parse_tc(m.group(1))), ep.snap(parse_tc(m.group(2)))
        cam = a.intro_cam or _talker_cam(ep, x, y)
        if cam not in ep.cfg['sources']: sys.exit(f'no such camera: {cam}')
        o['intro'] = [{'cam': cam, 's': x, 'e': y}]
    brand_of(ep); _save_open(ep, edl, 'open')
    print('DONE open' if edl.get('open') else 'Nothing to open with yet: add a trailer or an intro first.')


def _fit_wav(x, n):
    if len(x) < n: x = np.vstack([x, np.zeros((n - len(x), x.shape[1]), x.dtype)])
    return x[:n]


def _read_pcm(path, sr, ch, secs=None):
    cmd = ['ffmpeg', '-v', 'error', '-i', str(path), '-vn', '-ac', str(ch), '-ar', str(sr), '-f', 's16le']
    if secs: cmd += ['-t', f'{secs:.4f}']
    p = subprocess.run(cmd + ['-'], capture_output=True)
    return np.frombuffer(p.stdout, dtype=np.int16).reshape(-1, ch).copy() if p.stdout else np.zeros((0, ch), np.int16)


def _mix_format(ep):
    w = wave.open(str(ep.ed / 'audio' / (ep.sec or {}).get('mix', 'mix.wav'))); sr, ch = w.getframerate(), w.getnchannels(); w.close()
    return sr, ch


def build_open(ep, edl, mode):
    """render every part of the open for this mode. Returns [(video file, int16 audio)] or None when more work is left."""
    parts = open_layout(ep, edl)
    if not parts: return []
    M, fps, o, b = MODES[mode], ep.cfg.get('fps_frac', '30/1'), edl['open'], brand_of(ep)
    W, H = M['w'], M['h']; od = ep.ed / 'open'; od.mkdir(exist_ok=True); sr, ch = _mix_format(ep)
    enc = ['-c:v', 'libx264', '-preset', M['preset'], '-crf', str(M['crf']), '-pix_fmt', 'yuv420p', '-video_track_timescale', '90000']
    out = []
    for p in parts:
        n = int(round(p['frames'] / ep.fps() * sr))
        if p['kind'] == 'file':
            src = Path(p['path']); st = src.stat()
            f = od / f"{mode}_{p['role']}_{hashlib.md5(f'{src}|{st.st_size}|{st.st_mtime}|{W}x{H}|{fps}'.encode()).hexdigest()[:10]}.mp4"
            if not f.exists():
                if left() < 30: print('MORE: building the open, run again'); return None
                tmp = f.with_suffix('.tmp.mp4')
                run(['ffmpeg', '-v', 'error', '-y', '-i', str(src), '-vf',
                     f'scale={W}:{H}:force_original_aspect_ratio=decrease,pad={W}:{H}:(ow-iw)/2:(oh-ih)/2,fps={fps},tpad=stop_mode=clone:stop_duration=2,'
                     f'trim=end_frame={p["frames"]},setpts=PTS-STARTPTS,setsar=1,format=yuv420p', '-an'] + enc + [str(tmp)])
                os.replace(tmp, f)
            out.append((f, _fit_wav(_read_pcm(src, sr, ch, p['frames'] / ep.fps()), n))); continue
        raw = od / f"{mode}_{p['role']}_raw.mp4"; tag = f"_{p['role']}"
        if not render(ep, {'shots': p['shots']}, mode, raw, tag=tag): return None
        w = wave.open(str(ep.ed / f'audio_{mode}_s{ep.n}{tag}.wav'))
        x = _fit_wav(np.frombuffer(w.readframes(w.getnframes()), dtype=np.int16).reshape(-1, ch).copy(), n); w.close()
        f = raw
        if p['role'] == 'trailer':
            L = p['frames'] / ep.fps()
            if o.get('music'):
                # the bed sits about 13 dB under the voices and is gone by the time the last line starts
                fo = max(0.5, L - (o.get('last_line', 0.0) if o.get('lines', 1) > 1 else 0.0) - 0.6)
                pm = subprocess.run(['ffmpeg', '-v', 'error', '-i', o['music'], '-t', f'{L:.3f}', '-af',
                                     f'loudnorm=I=-29:TP=-3:LRA=11,afade=t=in:d=0.3,afade=t=out:st={fo:.3f}:d=0.6',
                                     '-ac', str(ch), '-ar', str(sr), '-f', 's16le', '-'], capture_output=True)
                mus = _fit_wav(np.frombuffer(pm.stdout, dtype=np.int16).reshape(-1, ch).copy(), n) if pm.stdout else np.zeros((n, ch), np.int16)
                x = np.clip(x.astype(np.int32) + mus.astype(np.int32), -32768, 32767).astype(np.int16)
                wv = wave.open(str(od / 'trailer_music.wav'), 'wb'); wv.setnchannels(ch); wv.setsampwidth(2); wv.setframerate(sr); wv.writeframes(mus.tobytes()); wv.close()
            if o.get('caption', True):
                import titles as TT
                cap = od / f'caption_{W}x{H}.png'
                if not cap.exists(): TT.episode_caption(b, W, H, cap)
                sig = hashlib.md5(json.dumps([p['shots'], W, H, cap.stat().st_size]).encode()).hexdigest()[:10]
                f = od / f'{mode}_trailer_{sig}.mp4'
                if not f.exists():
                    if left() < 40: print('MORE: building the trailer, run again'); return None
                    hold = min(4.5, L - 0.9); tmp = f.with_suffix('.tmp.mp4')
                    run(['ffmpeg', '-v', 'error', '-y', '-i', str(raw), '-loop', '1', '-framerate', fps, '-t', f'{L + 0.5:.3f}', '-i', str(cap),
                         '-filter_complex', f"[1:v]format=rgba,fade=t=in:st=0.3:d=0.4:alpha=1,fade=t=out:st={0.3 + hold - 0.4:.3f}:d=0.4:alpha=1[t];"
                         f"[0:v][t]overlay=0:0:eof_action=pass,trim=end_frame={p['frames']},setpts=PTS-STARTPTS,format=yuv420p[v]",
                         '-map', '[v]', '-an'] + enc + [str(tmp)])
                    os.replace(tmp, f)
        out.append((f, x))
    return out


def finish_open(ep, edl, mode, out):
    """put the open in front of a rendered episode. True when done (or when there is no open)."""
    if not edl.get('open'): return True
    parts = build_open(ep, edl, mode)
    if parts is None: return False
    sr, ch = _mix_format(ep)
    main = wave.open(str(ep.ed / f'audio_{mode}_s{ep.n}.wav'))
    allw = ep.ed / f'audio_{mode}_s{ep.n}_open.wav'; w = wave.open(str(allw), 'wb'); w.setnchannels(ch); w.setsampwidth(2); w.setframerate(sr)
    for _, x in parts: w.writeframes(x.tobytes())
    while True:
        buf = main.readframes(sr * 30)
        if not buf: break
        w.writeframes(buf)
    w.close(); main.close()
    body = ep.ed / f'body_{mode}_s{ep.n}.mp4'; os.replace(out, body)
    lst = ep.ed / f'list_{mode}_open.txt'; lst.write_text(''.join(f"file '{f}'\n" for f, _ in parts) + f"file '{body}'\n")
    tmp = out.with_suffix('.tmp.mp4')
    run(['ffmpeg', '-v', 'error', '-y', '-f', 'concat', '-safe', '0', '-i', str(lst), '-i', str(allw), '-map', '0:v:0', '-map', '1:a',
         '-c:v', 'copy', '-c:a', 'aac', '-b:a', '96k' if mode == 'proof' else '192k', '-movflags', '+faststart', str(tmp)])
    os.replace(tmp, out)
    return True


# ---------------------------------------------------------------- timelines for Final Cut Pro, Premiere Pro and DaVinci Resolve
def timeline_model(ep, edl):
    """one description of the finished sequence that every exporter writes from.
    items: clips on the main track in order (camera footage or a whole file); overlays: clips on the track above;
    audio: extra sound under the picture. All positions are frames in the sequence."""
    import titles as TT
    fps = ep.fps(); items, overlays, audio, acc = [], [], [], 0
    m = ep.src(ep.cfg['master']); W, H = m['w'], m['h']; frac = ep.cfg.get('fps_frac', '30/1')
    od = ep.ed / 'open'; td = ep.ed / 'titles'
    for p in (open_layout(ep, edl) if edl.get('open') else []):
        if p['kind'] == 'file':
            od.mkdir(exist_ok=True); dst = od / f"{p['role']}{Path(p['path']).suffix.lower()}"
            if not dst.exists() or dst.stat().st_size != Path(p['path']).stat().st_size: shutil.copy(p['path'], dst)   # every file the timeline needs lives inside the episode folder
            items.append({'kind': 'file', 'role': p['role'], 'path': dst, 'at': acc, 'frames': p['frames']}); acc += p['frames']; continue
        start = acc
        for s in p['shots']:
            n = _frames(ep, s['e'] - s['s']); items.append({'kind': 'cam', 'role': p['role'], 'cam': s['cam'], 's': s['s'], 'at': acc, 'frames': n}); acc += n
        if p['role'] == 'trailer':
            o = edl['open']; L = acc - start
            if o.get('caption', True):
                b = brand_of(ep); png = od / f'caption_{W}x{H}.png'; od.mkdir(exist_ok=True)
                if not png.exists(): TT.episode_caption(b, W, H, png)
                hold = min(4.5, L / fps - 0.9); mov = od / 'episode caption.mov'
                if not mov.exists(): TT.overlay_mov(png, mov, frac, hold)
                overlays.append({'path': mov, 'at': start + round(0.3 * fps), 'frames': _frames(ep, hold), 'name': 'episode caption'})
            if o.get('music') and (od / 'trailer_music.wav').exists():
                audio.append({'path': od / 'trailer_music.wav', 'at': start, 'frames': L, 'name': 'trailer music'})
    for s in edl['shots']:
        n = _frames(ep, s['e'] - s['s']); items.append({'kind': 'cam', 'role': 'episode', 'cam': s['cam'], 's': s['s'], 'at': acc, 'frames': n}); acc += n
    for t in edl.get('titles') or []:
        png = title_png(ep, t, W, H); mov = td / (re.sub(r'[^\w\- ]', '', t['name']).strip() + ' title.mov')
        if not mov.exists(): TT.overlay_mov(png, mov, frac, t['secs'])
        overlays.append({'path': mov, 'at': round(src_to_out(edl, t['m']) * fps), 'frames': _frames(ep, t['secs']), 'name': t['name'] + ' title'})
    return {'items': items, 'overlays': overlays, 'audio': audio, 'frames': acc, 'w': W, 'h': H}


def _cam_tc0(ep, c):
    s = ep.src(c)
    if not s.get('timecode'): return 0.0
    hh, mm, ss, ff = (int(v) for v in re.split('[:;]', s['timecode']))
    return hh * 3600 + mm * 60 + ss + ff / round(s.get('fps', ep.fps()))


def write_fcpxml(ep, edl, TL, root, out, version):
    from xml.sax.saxutils import quoteattr
    from urllib.parse import quote
    num, den = (int(v) for v in ep.cfg.get('fps_frac', '30/1').split('/')); fps = num / den
    def fr(f): return f'{f * den}/{num}s' if f else '0s'
    def rt(t): return fr(round(t * fps))
    def url(p): return 'file://' + quote(root + '/' + str(Path(p).relative_to(ep.dir)))
    rate = str(round(fps * 100)) if abs(fps - round(fps)) > 0.001 else str(round(fps))
    X = ['<?xml version="1.0" encoding="UTF-8"?>', '<!DOCTYPE fcpxml>', f'<fcpxml version="{version}">', ' <resources>',
         f'  <format id="r1" name="FFVideoFormat{TL["w"]}x{TL["h"]}p{rate}" frameDuration="{den}/{num}s" width="{TL["w"]}" height="{TL["h"]}"/>']
    ids = {}
    for c in sorted({i['cam'] for i in TL['items'] if i['kind'] == 'cam'}):
        s = ep.src(c); ids[c] = f'r{len(ids) + 2}'
        X.append(f'  <asset id="{ids[c]}" name={quoteattr(Path(s["file"]).stem)} start="{rt(_cam_tc0(ep, c))}" duration="{rt(s["duration"])}" '
                 f'hasVideo="1" hasAudio="1" format="r1"><media-rep kind="original-media" src="{url(ep.dir / s["file"])}"/></asset>')
    mixf = ep.ed / 'audio' / ep.sec.get('mix', 'mix.wav')
    X.append(f'  <asset id="rA" name="master mix" start="0s" duration="{rt(ep.cfg["duration"])}" hasAudio="1" audioSources="1" audioChannels="2" '
             f'audioRate="48000"><media-rep kind="original-media" src="{url(mixf)}"/></asset>')
    def asset(p, frames, video, audio):
        k = str(p)
        if k not in ids:
            ids[k] = f'r{len(ids) + 2}'
            X.append(f'  <asset id="{ids[k]}" name={quoteattr(Path(p).stem)} start="0s" duration="{fr(frames)}" '
                     + ('hasVideo="1" format="r1" ' if video else '') + ('hasAudio="1" audioSources="1" audioChannels="2" audioRate="48000"' if audio else '')
                     + f'><media-rep kind="original-media" src="{url(p)}"/></asset>')
        return ids[k]
    for i in TL['items']:
        if i['kind'] == 'file': asset(i['path'], i['frames'], True, True)
    for o in TL['overlays']: asset(o['path'], o['frames'], True, False)
    for o in TL['audio']: asset(o['path'], o['frames'], False, True)
    X += [' </resources>', ' <library>', f'  <event name={quoteattr(ep.cfg["name"])}>', f'   <project name={quoteattr(sec_name(ep) + " cut")}>',
          f'    <sequence format="r1" duration="{fr(TL["frames"])}" tcStart="0s" tcFormat="NDF" audioLayout="stereo" audioRate="48k">', '     <spine>']
    for i in TL['items']:
        a0, a1 = i['at'], i['at'] + i['frames']
        over = [o for o in TL['overlays'] if a0 <= o['at'] < a1]; under = [o for o in TL['audio'] if a0 <= o['at'] < a1]
        if i['kind'] == 'cam':
            base = round((_cam_tc0(ep, i['cam']) + ep.src_time(i['cam'], i['s'])) * fps)
            X.append(f'      <asset-clip ref="{ids[i["cam"]]}" name="{i["cam"]}" offset="{fr(a0)}" start="{fr(base)}" duration="{fr(i["frames"])}" format="r1" tcFormat="NDF">')
            X.append('       <adjust-volume amount="-96dB"/>')
            X.append(f'       <asset-clip ref="rA" lane="-1" name="mix" offset="{fr(base)}" start="{rt(i["s"])}" duration="{fr(i["frames"])}" audioRole="dialogue"/>')
        else:
            base = 0
            X.append(f'      <asset-clip ref="{ids[str(i["path"])]}" name={quoteattr(i["role"])} offset="{fr(a0)}" start="0s" duration="{fr(i["frames"])}" format="r1" tcFormat="NDF">')
        for o in under:
            X.append(f'       <asset-clip ref="{ids[str(o["path"])]}" lane="-2" name={quoteattr(o["name"])} offset="{fr(base + o["at"] - a0)}" start="0s" duration="{fr(o["frames"])}" audioRole="music"/>')
        for o in over:
            X.append(f'       <asset-clip ref="{ids[str(o["path"])]}" lane="1" name={quoteattr(o["name"])} offset="{fr(base + o["at"] - a0)}" start="0s" duration="{fr(o["frames"])}"/>')
        X.append('      </asset-clip>')
    X += ['     </spine>', '    </sequence>', '   </project>', '  </event>', ' </library>', '</fcpxml>']
    out.write_text('\n'.join(X))


def write_xmeml(ep, edl, TL, root, out):
    """Final Cut Pro 7 XML, the timeline format Premiere Pro imports (DaVinci Resolve reads it too)."""
    from xml.sax.saxutils import escape
    from urllib.parse import quote
    num, den = (int(v) for v in ep.cfg.get('fps_frac', '30/1').split('/')); fps = num / den
    RATE = f'<rate><timebase>{round(fps)}</timebase><ntsc>{"TRUE" if den != 1 else "FALSE"}</ntsc></rate>'
    def url(p): return 'file://localhost' + quote(root + '/' + str(Path(p).relative_to(ep.dir)))
    seen, n = {}, [0]
    mixf = ep.ed / 'audio' / ep.sec.get('mix', 'mix.wav'); mw = wave.open(str(mixf)); mch, msr, mfr = mw.getnchannels(), mw.getframerate(), mw.getnframes(); mw.close()
    def filetag(p, frames, video, audio_ch, size=None):
        k = str(p)
        if k in seen: return f'<file id="{seen[k]}"/>'
        seen[k] = f'file-{len(seen) + 1}'; w, h = size or (TL['w'], TL['h']); media = ''
        if video: media += (f'<video><samplecharacteristics>{RATE}<width>{w}</width><height>{h}</height><anamorphic>FALSE</anamorphic>'
                            f'<pixelaspectratio>square</pixelaspectratio><fielddominance>none</fielddominance></samplecharacteristics></video>')
        if audio_ch: media += f'<audio><samplecharacteristics><depth>16</depth><samplerate>{msr}</samplerate></samplecharacteristics><channelcount>{audio_ch}</channelcount></audio>'
        return (f'<file id="{seen[k]}"><name>{escape(Path(p).name)}</name><pathurl>{url(p)}</pathurl>{RATE}<duration>{frames}</duration>'
                f'<timecode>{RATE}<string>00:00:00:00</string><frame>0</frame><displayformat>NDF</displayformat></timecode><media>{media}</media></file>')
    def clip(name, a0, frames, src_in, ftag, total, extra=''):
        n[0] += 1
        return (f'<clipitem id="clipitem-{n[0]}"><name>{escape(name)}</name><enabled>TRUE</enabled><duration>{total}</duration>{RATE}'
                f'<start>{a0}</start><end>{a0 + frames}</end><in>{src_in}</in><out>{src_in + frames}</out>{ftag}{extra}</clipitem>')
    def track(c): return f'<sourcetrack><mediatype>audio</mediatype><trackindex>{c + 1}</trackindex></sourcetrack>'
    v1, v2, aud, music = [], [], [[], []], [[], []]
    mix_total = round(mfr / msr * fps)
    for i in TL['items']:
        if i['kind'] == 'cam':
            s = ep.src(i['cam']); total = round(s['duration'] * fps); src_in = round(ep.src_time(i['cam'], i['s']) * fps)
            v1.append(clip(i['cam'], i['at'], i['frames'], src_in, filetag(ep.dir / s['file'], total, True, 0, (s['w'], s['h'])), total))
            for c in range(2):
                aud[c].append(clip('mix', i['at'], i['frames'], round(i['s'] * fps), filetag(mixf, mix_total, False, mch), mix_total, track(min(c, mch - 1))))
        else:
            v1.append(clip(i['role'], i['at'], i['frames'], 0, filetag(i['path'], i['frames'], True, 2), i['frames']))
            for c in range(2):
                aud[c].append(clip(i['role'], i['at'], i['frames'], 0, filetag(i['path'], i['frames'], True, 2), i['frames'], track(c)))
    for o in sorted(TL['overlays'], key=lambda o: o['at']):
        v2.append(clip(o['name'], o['at'], o['frames'], 0, filetag(o['path'], o['frames'], True, 0), o['frames']))
    for o in TL['audio']:
        for c in range(2):
            music[c].append(clip(o['name'], o['at'], o['frames'], 0, filetag(o['path'], o['frames'], False, 2), o['frames'], track(c)))
    vfmt = (f'<format><samplecharacteristics>{RATE}<width>{TL["w"]}</width><height>{TL["h"]}</height><anamorphic>FALSE</anamorphic>'
            f'<pixelaspectratio>square</pixelaspectratio><fielddominance>none</fielddominance></samplecharacteristics></format>')
    tracks_v = f'<track>{"".join(v1)}</track>' + (f'<track>{"".join(v2)}</track>' if v2 else '')
    tracks_a = ''.join(f'<track>{"".join(t)}</track>' for t in aud + (music if TL['audio'] else []))
    out.write_text('<?xml version="1.0" encoding="UTF-8"?>\n<!DOCTYPE xmeml>\n<xmeml version="4">'
                   f'<sequence id="sequence-1"><name>{escape(sec_name(ep) + " cut")}</name><duration>{TL["frames"]}</duration>{RATE}'
                   f'<timecode>{RATE}<string>00:00:00:00</string><frame>0</frame><displayformat>NDF</displayformat></timecode>'
                   f'<media><video>{vfmt}{tracks_v}</video><audio><numOutputChannels>2</numOutputChannels>'
                   f'<format><samplecharacteristics><depth>16</depth><samplerate>{msr}</samplerate></samplecharacteristics></format>{tracks_a}</audio></media>'
                   '</sequence></xmeml>\n')


def cmd_captions(ep, a):
    """a caption file for the video host (YouTube and others read .srt). The full episode carries no burned-in captions."""
    ep.need_section(); edl = load_edl(ep); rows = []
    for c in caption_cues(ep, edl):
        t = src_to_out(edl, c['s']); rows.append((t, t + (c['e'] - c['s']), c['text']))
    out = ep.dir / f'{sec_name(ep)} captions.srt'; write_srt(out, rows)
    print(f'DONE captions: {out.name} ({len(rows)} lines). Times match this cut, including the open. '
          'If the owner trims in their editor afterwards, make the file again or let the host caption it.')


EDITORS = {'fcp': ('Final Cut Pro', 'fcpxml'), 'premiere': ('Premiere Pro', 'xml'), 'resolve': ('DaVinci Resolve', 'fcpxml')}


def cmd_export(ep, a):
    ep.need_section(); edl = load_edl(ep)
    root = (a.media_root or ep.cfg.get('media_root') or ep.cfg.get('mac_dir') or str(ep.dir)).rstrip('/')
    if (edl.get('open') or {}).get('music') and not (ep.ed / 'open' / 'trailer_music.wav').exists():
        print('NOTE: the trailer music is leveled when a proof is rendered. Run proof once, then export, to include it in the timeline.')
    TL = timeline_model(ep, edl)
    for ed in (['fcp', 'premiere', 'resolve'] if a.editor == 'all' else [a.editor]):
        label, ext = EDITORS[ed]; out = ep.dir / f'{sec_name(ep)} timeline ({label}).{ext}'
        if ed == 'premiere': write_xmeml(ep, edl, TL, root, out)
        else: write_fcpxml(ep, edl, TL, root, out, '1.10' if ed == 'fcp' else '1.9')
        print(f'DONE timeline for {label}: {out.name} ({len(TL["items"])} clips, {len(TL["overlays"])} overlays)')


def cmd_fcpxml(ep, a):
    a.editor = 'fcp'; a.media_root = getattr(a, 'mac_dir', None); cmd_export(ep, a)


# ---------------------------------------------------------------- cli
def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest='cmd', required=True)
    def add(name, fn, *args):
        p = sub.add_parser(name); p.set_defaults(fn=fn)
        p.add_argument('--ep', required=True); p.add_argument('--section', type=int, default=1)
        for flags, kw in args: p.add_argument(*flags, **kw)
        return p
    force = (['--force'], dict(action='store_true'))
    at = (['--at'], dict(required=True))
    add('probe', cmd_probe); add('brand', cmd_brand, (['--dir'], dict(required=True))); add('sync', cmd_sync, force); add('audio', cmd_audio, force)
    add('gaps', cmd_gaps, (['--min'], dict(type=float, default=15.0)))
    add('turns', cmd_turns, (['--bleed'], dict(type=float, default=4.0)))
    add('transcribe', cmd_transcribe)
    add('plan', cmd_plan, (['--min-shot'], dict(type=float, default=2.5, dest='min_shot')),
        (['--relief'], dict(type=float, default=28.0)), (['--open-wide'], dict(type=float, default=5.0, dest='open_wide')),
        (['--dead-air'], dict(type=float, default=2.5, dest='dead_air')), (['--keep'], dict(type=float, default=1.0)))
    add('script', cmd_script, (['--from'], dict(dest='frm')), (['--to'], {}), (['--proof'], dict(action='store_true')))
    add('context', cmd_context, at, (['--win'], dict(type=float, default=8.0)))
    add('notes', cmd_notes, (['--file'], {}), (['--text'], dict(default='')))
    add('cut', cmd_cut, at, (['--secs'], dict(type=float)), (['--to'], {}), (['--exact'], dict(action='store_true')))
    add('cam', cmd_cam, at, (['--cam'], dict(required=True)), (['--secs'], dict(type=float, default=4.0)), (['--to'], {}))
    add('silence', cmd_silence, at, (['--keep'], dict(type=float, default=0.6)), (['--reach'], dict(type=float, default=3.0)))
    add('undo', cmd_undo); add('proof', cmd_proof, (['--captions'], dict(action='store_true'))); add('final', cmd_final, (['--height'], dict(type=int)), (['--captions'], dict(action='store_true')))
    add('titles', cmd_titles, (['--secs'], dict(type=float, default=4.8)), (['--clear'], dict(action='store_true')))
    add('trailer', cmd_trailer, (['--lines'], {}), (['--music'], {}), (['--no-caption'], dict(action='store_true', dest='no_caption')),
        (['--tight'], dict(action='store_true')), (['--clear'], dict(action='store_true')))
    add('open', cmd_open, (['--intro-src'], dict(dest='intro_src')), (['--intro-cam'], dict(dest='intro_cam')),
        (['--no-intro'], dict(action='store_true', dest='no_intro')), (['--clear'], dict(action='store_true')))
    add('export', cmd_export, (['--editor'], dict(choices=['fcp', 'premiere', 'resolve', 'all'], default='all')), (['--media-root'], dict(dest='media_root')))
    add('captions', cmd_captions)
    add('fcpxml', cmd_fcpxml, (['--mac-dir'], dict(dest='mac_dir')))
    add('clip', cmd_clip, (['--from'], dict(dest='frm', required=True)), (['--to'], dict(required=True)), (['--out'], {}),
        (['--speaker'], {}), (['--proof'], dict(action='store_true')))
    a = ap.parse_args()
    a.fn(Ep(a.ep, a.section), a)


if __name__ == '__main__':
    main()
