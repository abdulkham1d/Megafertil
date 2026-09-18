#!/usr/bin/env bash
# Download Phase 0 model weights into $BENCH_MODELS_DIR (default ./models, gitignored).
# Every model here is license-verified in bench/LICENSES.md. Nothing is > 5 GB per
# model (CLAUDE.md section 12); the whole set is ~12 GB, so run it on the GPU box.
#
#   bench/scripts/download_models.sh            # everything
#   bench/scripts/download_models.sh stt        # one group: stt | tts-uz | tts-ru | piper
#
# Requires: uv (for huggingface-cli via `uvx`), git, and network access.
set -euo pipefail

MODELS_DIR="${BENCH_MODELS_DIR:-$(cd "$(dirname "$0")/../.." && pwd)/models}"
mkdir -p "$MODELS_DIR"
GROUP="${1:-all}"

hf() { uvx --from huggingface_hub huggingface-cli download "$@"; }

download_stt() {
  echo "== STT"
  hf islomov/rubaistt_v2_medium
  hf OvozifyLabs/whisper-small-uz-v1
  # faster-whisper fetches large-v3-turbo itself on first use; the transformers
  # backend uses the hub id. Nothing else to do here.
}

download_tts_uz() {
  echo "== TTS uz (navoiy = CosyVoice runtime + base model + checkpoint)"
  if [ ! -d "$MODELS_DIR/CosyVoice" ]; then
    git clone --recursive https://github.com/FunAudioLLM/CosyVoice.git "$MODELS_DIR/CosyVoice"
  fi
  hf FunAudioLLM/CosyVoice2-0.5B --local-dir "$MODELS_DIR/CosyVoice2-0.5B"
  hf aisha-org/navoiy-tts --local-dir "$MODELS_DIR/navoiy-tts"
  cat <<MSG
Set before running the uz TTS bench:
  export NAVOIY_COSYVOICE_DIR=$MODELS_DIR/CosyVoice
  export NAVOIY_BASE_MODEL_DIR=$MODELS_DIR/CosyVoice2-0.5B
  export NAVOIY_REPO_DIR=$MODELS_DIR/navoiy-tts
  export NAVOIY_REFERENCE_WAV=<consented reference speaker wav>
Install the CosyVoice requirements into the bench env (see bench/README.md).
MSG
}

download_tts_ru() {
  echo "== TTS ru"
  hf Qwen/Qwen3-TTS-12Hz-1.7B-CustomVoice
  # Chatterbox downloads its weights on first from_pretrained().
}

download_piper() {
  echo "== Piper ru voices (CC0 only)"
  mkdir -p "$MODELS_DIR/piper"
  for v in denis dmitri; do
    hf rhasspy/piper-voices "ru/ru_RU/$v/medium/ru_RU-$v-medium.onnx" "ru/ru_RU/$v/medium/ru_RU-$v-medium.onnx.json" \
      --local-dir "$MODELS_DIR/piper/_hf"
    cp "$MODELS_DIR/piper/_hf/ru/ru_RU/$v/medium/ru_RU-$v-medium.onnx" "$MODELS_DIR/piper/"
    cp "$MODELS_DIR/piper/_hf/ru/ru_RU/$v/medium/ru_RU-$v-medium.onnx.json" "$MODELS_DIR/piper/"
  done
}

case "$GROUP" in
  all) download_stt; download_tts_uz; download_tts_ru; download_piper ;;
  stt) download_stt ;;
  tts-uz) download_tts_uz ;;
  tts-ru) download_tts_ru ;;
  piper) download_piper ;;
  *) echo "unknown group: $GROUP (all|stt|tts-uz|tts-ru|piper)"; exit 2 ;;
esac
echo "done -> $MODELS_DIR"
