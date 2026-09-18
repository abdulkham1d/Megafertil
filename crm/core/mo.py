"""Minimal .po -> .mo compiler (GNU gettext binary catalogue format).

Django's `compilemessages` shells out to `msgfmt`, which is not installed on the
developer laptop nor in slim Docker images. Our catalogues use plain msgid/msgstr
pairs (no plurals, no contexts), which is all this compiler supports; it refuses
anything else so a mistake cannot silently produce an empty catalogue.
"""

from __future__ import annotations

import ast
import struct
from pathlib import Path

MO_MAGIC = 0x950412DE


class POError(ValueError):
    pass


def _unquote(line: str) -> str:
    try:
        value = ast.literal_eval(line.strip())
    except (SyntaxError, ValueError) as exc:
        raise POError(f"bad string literal: {line!r}") from exc
    if not isinstance(value, str):
        raise POError(f"bad string literal: {line!r}")
    return value


def parse_po(text: str) -> dict[str, str]:
    """-> {msgid: msgstr}, including the "" header entry. Fuzzy entries are skipped."""
    entries: dict[str, str] = {}
    msgid: list[str] | None = None
    msgstr: list[str] | None = None
    fuzzy = False  # flag of the entry being read
    next_fuzzy = False  # "#, fuzzy" comment seen; applies to the next msgid

    def flush() -> None:
        nonlocal msgid, msgstr, fuzzy
        if msgid is not None and msgstr is not None and not fuzzy:
            entries["".join(msgid)] = "".join(msgstr)
        msgid, msgstr, fuzzy = None, None, False

    for raw in text.splitlines():
        line = raw.strip()
        if not line:
            flush()
            continue
        if line.startswith("#"):
            if line.startswith("#,") and "fuzzy" in line:
                next_fuzzy = True
            continue
        if line.startswith(("msgctxt", "msgid_plural", "msgstr[")):
            raise POError(f"unsupported directive: {line}")
        if line.startswith("msgid "):
            flush()
            fuzzy, next_fuzzy = next_fuzzy, False
            msgid = [_unquote(line[len("msgid ") :])]
        elif line.startswith("msgstr "):
            if msgid is None:
                raise POError("msgstr without msgid")
            msgstr = [_unquote(line[len("msgstr ") :])]
        elif line.startswith('"'):
            target = msgstr if msgstr is not None else msgid
            if target is None:
                raise POError(f"stray string: {line}")
            target.append(_unquote(line))
        else:
            raise POError(f"unexpected line: {line}")
    flush()
    return entries


def compile_mo(entries: dict[str, str]) -> bytes:
    """Build a little-endian .mo file from {msgid: msgstr} (untranslated ids are dropped)."""
    pairs = sorted(
        (k.encode("utf-8"), v.encode("utf-8")) for k, v in entries.items() if v or k == ""
    )
    n = len(pairs)
    keys_start = 7 * 4
    values_start = keys_start + n * 8
    strings_start = values_start + n * 8
    ids = b""
    strs = b""
    key_table: list[tuple[int, int]] = []
    value_table: list[tuple[int, int]] = []
    for k, v in pairs:
        key_table.append((len(k), strings_start + len(ids)))
        ids += k + b"\0"
        value_table.append((len(v), 0))  # offset patched once ids' total length is known
        strs += v + b"\0"
    value_table = [
        (ln, strings_start + len(ids) + off)
        for (ln, _), off in zip(value_table, _offsets(pairs), strict=True)
    ]
    header = struct.pack("<7I", MO_MAGIC, 0, n, keys_start, values_start, 0, 0)
    body = b"".join(struct.pack("<II", ln, off) for ln, off in key_table)
    body += b"".join(struct.pack("<II", ln, off) for ln, off in value_table)
    return header + body + ids + strs


def _offsets(pairs: list[tuple[bytes, bytes]]) -> list[int]:
    out, pos = [], 0
    for _k, v in pairs:
        out.append(pos)
        pos += len(v) + 1
    return out


def compile_file(po_path: Path) -> Path:
    mo_path = po_path.with_suffix(".mo")
    mo_path.write_bytes(compile_mo(parse_po(po_path.read_text(encoding="utf-8"))))
    return mo_path
