from __future__ import annotations

import gettext
import io

import pytest
from django.conf import settings
from django.utils import translation

from core.mo import POError, compile_file, compile_mo, parse_po

PO = r"""msgid ""
msgstr ""
"Content-Type: text/plain; charset=UTF-8\n"

# comment
msgid "Leads"
msgstr "Лиды"

msgid "multi"
"line"
msgstr "много"
"строк"

#, fuzzy
msgid "Fuzzy"
msgstr "нет"

msgid "untranslated"
msgstr ""
"""


def test_parse_po():
    entries = parse_po(PO)
    assert entries["Leads"] == "Лиды"
    assert entries["multiline"] == "многострок"
    assert "Fuzzy" not in entries
    assert entries["untranslated"] == ""
    assert entries[""].startswith("Content-Type")


def test_compile_mo_is_readable_by_gettext():
    mo = compile_mo(parse_po(PO))
    catalog = gettext.GNUTranslations(io.BytesIO(mo))
    assert catalog.gettext("Leads") == "Лиды"
    assert catalog.gettext("multiline") == "многострок"
    assert catalog.gettext("untranslated") == "untranslated"


@pytest.mark.parametrize(
    "bad", ['msgid "a"\nmsgstr[0] "b"\n', 'msgstr "x"\n', 'msgid "a"\nmsgstr b\n']
)
def test_parse_rejects(bad):
    with pytest.raises(POError):
        parse_po(bad)


def test_project_catalogue_compiles_and_django_uses_it():
    po = settings.LOCALE_PATHS[0] / "ru" / "LC_MESSAGES" / "django.po"
    compile_file(po)
    translation.trans_real._translations.clear()
    with translation.override("ru"):
        assert translation.gettext("Escalations") == "Эскалации"
        assert translation.gettext("Approve selected entries (client sign-off)").startswith(
            "Утвердить"
        )


def test_every_msgid_in_code_is_translated():
    """Every _() string in crm/ has a non-empty Russian translation."""
    import ast
    import re
    from pathlib import Path

    root = Path(settings.BASE_DIR)
    ids: set[str] = set()
    for path in root.rglob("*.py"):
        if "migrations" in path.parts or "tests" in path.parts:
            continue
        for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
            if (
                isinstance(node, ast.Call)
                and isinstance(node.func, ast.Name)
                and node.func.id in {"_", "gettext_lazy", "gettext"}
                and node.args
                and isinstance(node.args[0], ast.Constant)
                and isinstance(node.args[0].value, str)
            ):
                ids.add(node.args[0].value)
    for path in root.rglob("*.html"):
        text = path.read_text(encoding="utf-8")
        ids.update(re.findall(r'{%\s*translate\s+"([^"]+)"\s*%}', text))
        ids.update(re.findall(r"{%\s*translate\s+'([^']+)'\s*%}", text))
    po = settings.LOCALE_PATHS[0] / "ru" / "LC_MESSAGES" / "django.po"
    entries = parse_po(po.read_text(encoding="utf-8"))
    missing = sorted(i for i in ids if not entries.get(i))
    assert not missing, f"missing Russian translations: {missing}"
