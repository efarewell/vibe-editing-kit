import os
"""Transcribe isolated source spans (what the mix actually contains) to validate cut points."""
import numpy as np, soundfile as sf, sys
sys.argv = [sys.argv[0]]
import transcribe as T
X, SR = sf.read(os.path.join((os.environ.get('WORK') or sys.exit('Set WORK to the folder with the interview wav and words')), os.path.splitext(os.environ.get('TESTIMONIALS', 'TESTIMONIALS.mp4'))[0] + '.wav'), dtype='float32')
def asr(a, b, pad=0.4, fade=0.012):
    x = X[int(a*SR):int(b*SR)].copy()
    n = int(fade*SR); r = np.linspace(0, 1, n)
    x[:n] *= r; x[-n:] *= r[::-1]
    x = np.concatenate([np.zeros(int(pad*SR), np.float32), x, np.zeros(int(pad*SR), np.float32)])
    st = T.rec.create_stream(); st.accept_waveform(SR, x); T.rec.decode_stream(st)
    return st.result.text.strip()

def asr_multi(spans, pad=0.4, fade=0.012, gap=0.0):
    parts = [np.zeros(int(pad*SR), np.float32)]
    for a, b in spans:
        x = X[int(a*SR):int(b*SR)].copy(); n = int(fade*SR); r = np.linspace(0, 1, n)
        x[:n] *= r; x[-n:] *= r[::-1]; parts += [x, np.zeros(int(gap*SR), np.float32)]
    parts.append(np.zeros(int(pad*SR), np.float32))
    st = T.rec.create_stream(); st.accept_waveform(SR, np.concatenate(parts)); T.rec.decode_stream(st)
    return st.result.text.strip()
