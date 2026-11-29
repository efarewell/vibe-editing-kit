"""Steadiness + exposure stability per 0.5 s window. Usage: surfscan.py file ss dur [fps]"""
import sys, subprocess, numpy as np, cv2
f, ss, dur = sys.argv[1], float(sys.argv[2]), float(sys.argv[3]); fps = float(sys.argv[4]) if len(sys.argv) > 4 else 12
raw = subprocess.run(['ffmpeg','-v','error','-ss',str(ss),'-t',str(dur),'-i',f,'-vf',f'fps={fps},scale=320:180,format=gray','-f','rawvideo','-'],capture_output=True).stdout
g = np.frombuffer(raw, np.uint8).reshape(-1,180,320).astype(np.float32)
top = g[:, :80]                       # horizon / shore band: less fooled by moving water
win = cv2.createHanningWindow((320,80), cv2.CV_32F)
d = np.array([cv2.phaseCorrelate(a,b,win)[0] for a,b in zip(top[:-1],top[1:])])
k = np.ones(5)/5
j = np.hypot(d[:,0]-np.convolve(d[:,0],k,'same'), d[:,1]-np.convolve(d[:,1],k,'same'))
lum = g.mean((1,2)); dl = np.abs(np.diff(lum))
step = int(fps/2)
for i in range(0, len(j), step):
    print(f"{ss+i/fps:7.2f} jit {j[i:i+step].mean():5.2f} pan {np.hypot(*d[i:i+step].mean(0)):5.2f} lum {lum[i]:5.1f} dlum {dl[i:i+step].max():4.1f}")
