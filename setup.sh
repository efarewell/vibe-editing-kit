#!/usr/bin/env bash
# Vibe Editing Kit setup: Python packages and the speech models. Safe to run again; it skips what is already there.
#   ./setup.sh            everything
#   ./setup.sh longform   only what one skill needs (longform | reel | testimonial)
set -euo pipefail
cd "$(dirname "$0")"
WHAT="${1:-all}"
REL="https://github.com/k2-fsa/sherpa-onnx/releases/download"
command -v ffmpeg >/dev/null || { echo "ffmpeg is missing. Install it first (macOS: brew install ffmpeg)."; exit 1; }
PIP="python3 -m pip install -q"
python3 -m pip install -q --upgrade pip >/dev/null 2>&1 || true
$PIP numpy pillow sherpa-onnx soundfile 2>/dev/null || $PIP --break-system-packages numpy pillow sherpa-onnx soundfile
if [ "$WHAT" = all ] || [ "$WHAT" = reel ]; then $PIP pocketsphinx 2>/dev/null || $PIP --break-system-packages pocketsphinx; fi
if [ "$WHAT" = all ] || [ "$WHAT" = testimonial ]; then $PIP opencv-python pillow-heif 2>/dev/null || $PIP --break-system-packages opencv-python pillow-heif; fi
mkdir -p models && cd models
fetch() {  # fetch <url> <folder it unpacks to> <name we keep>
  if [ -e "$3" ]; then echo "have $3"; return; fi
  echo "downloading $3 ..."; curl -L --fail -o dl.tar.bz2 "$1"; tar xjf dl.tar.bz2; rm dl.tar.bz2
  [ "$2" = "$3" ] || mv "$2" "$3"
}
if [ "$WHAT" = all ] || [ "$WHAT" = longform ]; then
  fetch "$REL/asr-models/sherpa-onnx-whisper-turbo.tar.bz2" sherpa-onnx-whisper-turbo whisper-turbo
  fetch "$REL/speaker-segmentation-models/sherpa-onnx-pyannote-segmentation-3-0.tar.bz2" sherpa-onnx-pyannote-segmentation-3-0 sherpa-onnx-pyannote-segmentation-3-0
  [ -e speaker_embedding.onnx ] || { echo "downloading speaker_embedding.onnx ..."; curl -L --fail -o speaker_embedding.onnx "$REL/speaker-recongition-models/nemo_en_titanet_small.onnx"; }
fi
# word-timed transcripts for captions, shorts and testimonials
fetch "$REL/asr-models/sherpa-onnx-nemo-parakeet-tdt-0.6b-v2-int8.tar.bz2" sherpa-onnx-nemo-parakeet-tdt-0.6b-v2-int8 sherpa-onnx-nemo-parakeet-tdt-0.6b-v2-int8
echo "Setup complete. Next: copy shared/brand-pack-template, fill it in, and run: python3 shared/tools/brand.py check <your brand pack>"
