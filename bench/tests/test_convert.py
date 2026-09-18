from __future__ import annotations

from bench.stt.convert import build_command


def test_build_command() -> None:
    cmd = build_command("rubaistt_v2_medium", "int8_float16")
    assert cmd[0] == "ct2-transformers-converter"
    assert "islomov/rubaistt_v2_medium" in cmd
    assert cmd[cmd.index("--quantization") + 1] == "int8_float16"
    assert cmd[cmd.index("--output_dir") + 1].replace("\\", "/").endswith("ct2/rubaistt_v2_medium")
