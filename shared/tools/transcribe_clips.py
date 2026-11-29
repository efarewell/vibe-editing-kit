#!/usr/bin/env python3
"""transcribe_clips.py - plain transcript of finished clips, in 25 second pieces. Vibe Editing Kit by Eric Farewell.

    python3 transcribe_clips.py clip1.mp4 [clip2.mp4 ...]

Use it to read back a rendered short or trailer and confirm the first and last words are whole.
"""
import os, sys, subprocess, numpy as np
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent.parent
paths = [Path(p) for p in sys.argv[1:]]

import sherpa_onnx

md = Path(os.environ.get('VIBE_MODELS') or REPO / 'models') / 'whisper-turbo'
rec = sherpa_onnx.OfflineRecognizer.from_whisper(
    encoder=str(md / 'turbo-encoder.int8.onnx'), decoder=str(md / 'turbo-decoder.int8.onnx'),
    tokens=str(md / 'turbo-tokens.txt'), num_threads=4, language='en', task='transcribe')

chunk = 25.0
for mp4_path in paths:
    p = subprocess.run(['ffprobe','-v','error','-show_entries','format=duration','-of','csv=p=0', str(mp4_path)],
                        capture_output=True, text=True, check=True)
    dur = float(p.stdout.strip())
    t = 0.0
    full_text = []
    while t < dur:
        clen = min(chunk, dur - t)
        p = subprocess.run(
            ['ffmpeg', '-v', 'error', '-ss', f'{t:.3f}', '-t', f'{clen:.3f}', '-i', str(mp4_path),
             '-f', 's16le', '-ac', '1', '-ar', '16000', '-'],
            capture_output=True, check=True)
        x = np.frombuffer(p.stdout, dtype=np.int16).astype(np.float32) / 32768.0
        if len(x) < 1600:
            t += chunk; continue
        st = rec.create_stream()
        st.accept_waveform(16000, x)
        rec.decode_stream(st)
        text = st.result.text.strip()
        full_text.append(f"[{t:.1f}-{t+clen:.1f}] {text}")
        t += chunk
    print(f"FILE: {mp4_path.name}")
    print(f"DURATION_S: {dur:.2f}")
    for line in full_text:
        print(line)
    print("---")
    sys.stdout.flush()
