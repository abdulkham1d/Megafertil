"""Convert a hub Whisper fine-tune (transformers format) to CTranslate2 for faster-whisper.

    uv run python -m bench.stt.convert rubaistt_v2_medium [--quantization float16|int8_float16]

Wraps `ct2-transformers-converter` from the ctranslate2 package. Output goes to
MODELS_DIR/ct2/<candidate id>/ (MODELS_DIR defaults to ./models, gitignored).
"""

from __future__ import annotations

import argparse
import subprocess
import sys

from bench.candidates import STT_CANDIDATES, get_stt
from bench.stt.backends.faster_whisper import ct2_dir


def build_command(candidate_id: str, quantization: str) -> list[str]:
    candidate = get_stt(candidate_id)
    out = ct2_dir(candidate)
    return [
        "ct2-transformers-converter",
        "--model",
        candidate.hf_id,
        "--output_dir",
        str(out),
        "--copy_files",
        "tokenizer.json",
        "preprocessor_config.json",
        "--quantization",
        quantization,
        "--force",
    ]


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("candidate", choices=[c.id for c in STT_CANDIDATES])
    parser.add_argument("--quantization", default="float16")
    args = parser.parse_args(argv)
    cmd = build_command(args.candidate, args.quantization)
    print("$", " ".join(cmd))
    return subprocess.call(cmd)


if __name__ == "__main__":
    sys.exit(main())
