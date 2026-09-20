"""Convert a hub Whisper fine-tune (transformers format) to CTranslate2 for faster-whisper.

    uv run python -m bench.stt.convert rubaistt_v2_medium [--quantization float16|int8_float16|int8]

Wraps `ct2-transformers-converter` from the ctranslate2 package, then writes the fast
`tokenizer.json` that faster-whisper loads from the model directory: the Uzbek
fine-tunes on the hub ship only the slow tokenizer files (vocab.json + merges.txt), so
transformers builds the fast one. Output goes to MODELS_DIR/ct2/<candidate id>/
(MODELS_DIR defaults to ./models, gitignored).
"""

from __future__ import annotations

import argparse
import subprocess
import sys
from pathlib import Path

from bench.candidates import STT_CANDIDATES, get_stt
from bench.stt.backends.faster_whisper import ct2_dir

COPY_FILES = ("preprocessor_config.json",)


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
        *COPY_FILES,
        "--quantization",
        quantization,
        "--force",
    ]


def write_fast_tokenizer(hf_id: str, out_dir: Path) -> Path:
    """faster-whisper reads <model dir>/tokenizer.json; build it from the hub tokenizer."""
    from transformers import WhisperTokenizerFast

    tokenizer = WhisperTokenizerFast.from_pretrained(hf_id)
    tokenizer.save_pretrained(out_dir)
    path = out_dir / "tokenizer.json"
    if not path.exists():
        raise FileNotFoundError(f"transformers did not write {path}")
    return path


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("candidate", choices=[c.id for c in STT_CANDIDATES])
    parser.add_argument("--quantization", default="float16")
    args = parser.parse_args(argv)
    cmd = build_command(args.candidate, args.quantization)
    print("$", " ".join(cmd), flush=True)
    code = subprocess.call(cmd)
    if code != 0:
        return code
    candidate = get_stt(args.candidate)
    path = write_fast_tokenizer(candidate.hf_id, ct2_dir(candidate))
    print(f"tokenizer -> {path}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
