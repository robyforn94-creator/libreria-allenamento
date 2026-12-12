import sys, glob, os
import numpy as np
from faster_whisper import WhisperModel
src, out = sys.argv[1], sys.argv[2]
m = WhisperModel("small", device="cpu", compute_type="int8")
for f in sorted(glob.glob(os.path.join(src, "*.raw"))):
    a = np.fromfile(f, dtype=np.int16).astype(np.float32) / 32768.0
    segs, info = m.transcribe(a, language="it", vad_filter=True)
    txt = " ".join(s.text.strip() for s in segs)
    open(os.path.join(out, os.path.basename(f)[:-4] + ".txt"), "w").write(txt)
    print(os.path.basename(f), len(txt), flush=True)
