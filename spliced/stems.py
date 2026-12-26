# /// script
# requires-python = ">=3.12,<3.13"
# dependencies = ["demucs", "soundfile"]
# ///
"""A piece of audio split into vocals, drums, bass and the rest with Demucs' htdemucs, in an environment of its own (sound.separate).

  stems.py <44.1 kHz stereo wav> <folder for the four wavs>
"""
import os, sys

HERE = os.path.dirname(os.path.realpath(__file__))
sys.path[:] = [p for p in sys.path if os.path.realpath(p) != HERE]   # (Demucs and what it needs find their own modules, not Spliced's)

import numpy as np, soundfile as sf, torch
from demucs.apply import apply_model
from demucs.pretrained import get_model

m = get_model("htdemucs")
m.eval()
x, sr = sf.read(sys.argv[1], dtype="float32", always_2d=True)
assert sr == m.samplerate, sr
w = torch.from_numpy(x.T.copy())
ref = w.mean(0)
w = (w - ref.mean()) / (ref.std() + 1e-8)
dev = "mps" if torch.backends.mps.is_available() else "cpu"
with torch.no_grad():
    out = apply_model(m, w[None], device=dev, split=True, overlap=0.25, progress=False)[0]
out = out * (ref.std() + 1e-8) + ref.mean()
for name, s in zip(m.sources, out):
    sf.write(f"{sys.argv[2]}/{name}.wav", s.cpu().numpy().T, sr)
