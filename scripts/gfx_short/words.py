"""Word-level German transcript of a recording (local faster-whisper, cached next to the output).

    python -m scripts.gfx_short.words RECORDING.MP4 OUT.json
"""

import glob
import json
import os
import subprocess
import sys
from pathlib import Path

import numpy as np
from faster_whisper import WhisperModel

MODEL_GLOB = "~/.cache/huggingface/hub/models--dropbox-dash--faster-whisper-large-v3-turbo/snapshots/*"


def transcribe(video: Path) -> list[dict]:
    pcm = subprocess.run(
        ["ffmpeg", "-loglevel", "error", "-i", str(video), "-vn", "-f", "f32le", "-ac", "1",
         "-ar", "16000", "-"], capture_output=True, check=True,
    ).stdout
    audio = np.frombuffer(pcm, np.float32)
    model_dir = glob.glob(os.path.expanduser(MODEL_GLOB))[0]
    model = WhisperModel(model_dir, device="cpu", compute_type="int8")
    segments, _ = model.transcribe(audio, language="de", vad_filter=True, word_timestamps=True,
                                   condition_on_previous_text=False)
    return [{"w": w.word.strip(), "s": round(w.start, 3), "e": round(w.end, 3)}
            for seg in segments for w in seg.words if w.word.strip()]


if __name__ == "__main__":
    os.environ.setdefault("HF_HUB_OFFLINE", "1")
    out = transcribe(Path(sys.argv[1]))
    Path(sys.argv[2]).write_text(json.dumps(out, ensure_ascii=False, indent=0), encoding="utf-8")
    print(len(out), "words")
