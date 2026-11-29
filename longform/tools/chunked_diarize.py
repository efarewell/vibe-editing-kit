#!/usr/bin/env python3
"""chunked_diarize.py - part of the Vibe Editing Kit by Eric Farewell.

Resumable, identity-stable speaker diarization for long shared-mic recordings.

longform.py's cmd_turns calls sherpa_onnx's OfflineSpeakerDiarization over the WHOLE
recording in a single call. That's fine for short clips, but for a 45+ minute episode it
doesn't finish inside one ~180s shell burst, and cmd_turns has no budget check / partial
save for that path, so a timeout wastes the whole call every time.

This script processes the recording in short time chunks (each one a fast, independent
diarization + clustering call), and instead of trusting cluster id 0/1 to mean the same
person across chunks (it doesn't), it classifies each returned segment against two
reference voice embeddings (extracted once from known-identity audio) using cosine
similarity. State is checkpointed to --state after every chunk, so it's resumable exactly
like the rest of the tool: run it again and it picks up where it left off.

Usage:
  python3 chunked_diarize.py init --wav cam1.wav --state state.json \
      --name-a Jordan --a-start 200.0 --a-end 210.0 \
      --name-b Sam --b-start 1030.0 --b-end 1040.0

  python3 chunked_diarize.py run --wav cam1.wav --dur 2813.31 --chunk 240 --state state.json
      (repeat until it prints DONE)

  python3 chunked_diarize.py finish --state state.json --out turns_s1.json
"""
import argparse, json, sys, time, wave
from pathlib import Path
import numpy as np

import os
MODELS = Path(os.environ.get('VIBE_MODELS') or Path(__file__).resolve().parent.parent.parent / 'models')
BUDGET = 155
T0 = time.time()


def left():
    return BUDGET - (time.time() - T0)


def read_wav(path, start=0.0, dur=None):
    w = wave.open(str(path)); sr = w.getframerate()
    w.setpos(min(int(start * sr), w.getnframes()))
    n = w.getnframes() - w.tell() if dur is None else int(dur * sr)
    a = np.frombuffer(w.readframes(n), dtype=np.int16)
    if w.getnchannels() > 1: a = a.reshape(-1, w.getnchannels()).mean(axis=1)
    return a.astype(np.float32) / 32768, sr


def make_extractor():
    import sherpa_onnx
    md = MODELS
    cfg = sherpa_onnx.SpeakerEmbeddingExtractorConfig(model=str(md / 'speaker_embedding.onnx'), num_threads=4)
    return sherpa_onnx.SpeakerEmbeddingExtractor(cfg)


def embed(extractor, wav_path, start, end):
    x, sr = read_wav(wav_path, start, end - start)
    if len(x) < sr * 0.3: return None
    st = extractor.create_stream()
    st.accept_waveform(sr, x)
    st.input_finished()
    if not extractor.is_ready(st): return None
    v = np.array(extractor.compute(st), dtype=np.float32)
    n = np.linalg.norm(v)
    return v / n if n > 0 else None


def cos(a, b):
    return float(np.dot(a, b))


def make_diarizer(n_speakers):
    import sherpa_onnx
    md = MODELS
    cfg = sherpa_onnx.OfflineSpeakerDiarizationConfig(
        segmentation=sherpa_onnx.OfflineSpeakerSegmentationModelConfig(
            pyannote=sherpa_onnx.OfflineSpeakerSegmentationPyannoteModelConfig(
                model=str(md / 'sherpa-onnx-pyannote-segmentation-3-0' / 'model.onnx')), num_threads=4),
        embedding=sherpa_onnx.SpeakerEmbeddingExtractorConfig(model=str(md / 'speaker_embedding.onnx'), num_threads=4),
        clustering=sherpa_onnx.FastClusteringConfig(num_clusters=n_speakers),
        min_duration_on=0.3, min_duration_off=0.4)
    return sherpa_onnx.OfflineSpeakerDiarization(cfg)


def cmd_init(a):
    extractor = make_extractor()
    ref = {}
    for name, s, e in [(a.name_a, a.a_start, a.a_end), (a.name_b, a.b_start, a.b_end)]:
        v = embed(extractor, a.wav, s, e)
        if v is None: sys.exit(f'could not embed reference for {name} ({s}-{e}); pick a longer/cleaner window')
        ref[name] = v.tolist()
    state = {'wav': str(a.wav), 'ref': ref, 'names': [a.name_a, a.name_b], 'next_start': 0.0, 'segments': []}
    Path(a.state).write_text(json.dumps(state))
    print(f'DONE init: reference embeddings for {a.name_a} and {a.name_b} saved to {a.state}')


def cmd_run(a):
    state = json.loads(Path(a.state).read_text())
    ref = {k: np.array(v, dtype=np.float32) for k, v in state['ref'].items()}
    names = state['names']
    extractor = make_extractor()
    start = state['next_start']
    if start >= a.dur:
        print('DONE run: all chunks processed'); return
    while left() > 25 and start < a.dur:
        end = min(start + a.chunk, a.dur)
        if end - start < 5.0:
            end = a.dur  # fold a tiny tail chunk into this one rather than leaving a sliver
        diarizer = make_diarizer(2)
        x, sr = read_wav(a.wav, start, end - start)
        res = diarizer.process(x).sort_by_start_time()
        for r in res:
            s, e = start + r.start, start + r.end
            if e - s < 0.35: continue
            v = embed(extractor, a.wav, s, e)
            if v is None:
                name = None
            else:
                sims = {n: cos(v, ref[n]) for n in names}
                name = max(sims, key=sims.get)
            state['segments'].append([round(s, 2), round(e, 2), name])
        print(f'chunk {start:.0f}-{end:.0f}s: {len(res)} segments ({left():.0f}s left this call)')
        start = end
        state['next_start'] = start
        Path(a.state).write_text(json.dumps(state))
    if start >= a.dur:
        print('DONE run: all chunks processed')
    else:
        print(f'MORE: processed up to {start:.0f}/{a.dur:.0f}s, run again')


def cmd_finish(a):
    state = json.loads(Path(a.state).read_text())
    names = state['names']
    turns = {n: [] for n in names}
    unresolved = 0
    for s, e, name in state['segments']:
        if name is None:
            unresolved += 1; continue
        turns[name].append([s, e])
    hop = 0.02
    dur = state['next_start']
    speech = np.zeros(int(dur / hop) + 1, bool)
    for n in names:
        for s, e in turns[n]:
            speech[int(s / hop):int(e / hop)] = True
    d = np.diff(np.concatenate([[0], speech.astype(np.int8), [0]]))
    runs = [[round(float(s * hop), 2), round(float(e * hop), 2)] for s, e in
            zip(np.where(d == 1)[0], np.where(d == -1)[0])]
    out = {'turns': turns, 'speech': runs}
    Path(a.out).write_text(json.dumps(out))
    for n in names:
        tot = sum(e - s for s, e in turns[n])
        print(f'{n:12} {len(turns[n]):5} turns, {tot/60:.1f} min talking')
    print(f'{unresolved} segments too short to classify, dropped')
    print(f'DONE finish: wrote {a.out}')


ap = argparse.ArgumentParser()
sub = ap.add_subparsers(dest='cmd', required=True)
pi = sub.add_parser('init')
pi.add_argument('--wav', required=True); pi.add_argument('--state', required=True)
pi.add_argument('--name-a', required=True); pi.add_argument('--a-start', type=float, required=True); pi.add_argument('--a-end', type=float, required=True)
pi.add_argument('--name-b', required=True); pi.add_argument('--b-start', type=float, required=True); pi.add_argument('--b-end', type=float, required=True)
pi.set_defaults(fn=cmd_init)
pr = sub.add_parser('run')
pr.add_argument('--wav', required=True); pr.add_argument('--dur', type=float, required=True)
pr.add_argument('--chunk', type=float, default=240.0); pr.add_argument('--state', required=True)
pr.set_defaults(fn=cmd_run)
pf = sub.add_parser('finish')
pf.add_argument('--state', required=True); pf.add_argument('--out', required=True)
pf.set_defaults(fn=cmd_finish)
args = ap.parse_args()
args.fn(args)
