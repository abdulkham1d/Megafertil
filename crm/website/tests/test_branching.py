"""B2-1 (plans/megafertil-finish.md): audience branching for the free test. `show_if` on
the definition, the server as the authority on which questions a visitor is asked, and
proof that the routing verdict never comes from the mechanism (CLAUDE.md rules 1, 10, 11).

The repo YAML is version 2 with EVERY show_if empty, so it behaves exactly like v1 (the
row the client is reviewing). The audience conditions proposed in
docs/TEST_BRANCHING_TABLE.md are unsigned: they are exercised here on a test-only
definition built from the repo YAML plus the conditions in the shared case file, and are
never written to the YAML.
"""

from __future__ import annotations

import hashlib
import itertools
import json
import random
from io import StringIO
from pathlib import Path

import pytest
import yaml
from django.core.cache import cache
from django.core.management import CommandError, call_command
from django.test import Client

from agent.rules import hard_stops
from website import testing
from website.models import TestDefinition, TestSubmission
from website.testing import (
    DEFINITION_PATH,
    QUESTIONS_ASKED,
    Definition,
    DefinitionError,
    evaluate,
    facts_from_answers,
    parse_definition,
    public_questions,
    visible_answers,
    visible_questions,
)

REPO = Path(__file__).resolve().parents[3]
FIXTURES = Path(__file__).resolve().parent / "fixtures"
CASES = json.loads((FIXTURES / "test_branching_cases.json").read_text(encoding="utf-8"))
V1_PATH = FIXTURES / "test_definition_v1.yaml"
# The v1 text the live database stores (the row the client is reviewing), verbatim.
V1_CHECKSUM = "4cee5cdfc26b6a0ee6d959732f56a06baa4464e9f9c34e1a06808d9f019e7c52"
# Change these only together with a docs/DECISIONS.md line: routing is agent/rules' job
# and B2 must not touch it. Line endings are normalised (Windows checkouts use CRLF).
ROUTING_CHECKSUMS = {
    "agent/rules/routing.yaml": "9d1530eda16558d4fedcef67e3dece11d3927ddbba8d107d2ed856c07efa7071",
    "agent/rules/routing.py": "237c13e53b83491c64b7a02271ec32d0fa3061cec6535ea09540ed01189f725d",
    "agent/rules/hard_stops.py": "78218284e2697ce6b728c3e2ce4f8271fc74e7be63c572d00605171594f97675",
}
SEED = 20260922
RANDOM_PATHS = 5000
BASE = "/api/public"
ATTR = {"session_id": "session-branching"}


def _text(path: Path) -> str:
    return path.read_text(encoding="utf-8").replace("\r\n", "\n")


def with_show_if(text: str, show_if: dict[str, list[dict]]) -> str:
    """The definition text with these show_if lists on its questions (others empty)."""
    data = yaml.safe_load(text)
    for question in data["questions"]:
        question["show_if"] = show_if.get(question["key"], [])
    return yaml.safe_dump(data, allow_unicode=True, sort_keys=False)


def named_text(name: str) -> str:
    return with_show_if(_text(DEFINITION_PATH), CASES["definitions"][name]["show_if"])


LIVE = parse_definition(_text(DEFINITION_PATH))
V1 = parse_definition(_text(V1_PATH))
PROPOSAL = parse_definition(named_text("proposal"))
NEUTRAL: dict[str, str] = CASES["definitions"]["proposal"]["neutral"]


def keys(questions) -> list[str]:
    return [q.key for q in questions]


def random_paths(definition: Definition, n: int, seed: int) -> list[dict[str, str]]:
    rng = random.Random(seed)
    return [{q.key: rng.choice(q.options).key for q in definition.questions} for _ in range(n)]


def decision(outcome: testing.Outcome) -> tuple:
    return outcome.verdict, outcome.rule_id, outcome.kb, outcome.hard_stop_id


# ------------------------------------------------------------------ v2 == v1


def test_repo_yaml_is_v2_with_every_show_if_empty():
    assert LIVE.version == 2 and V1.version == 1
    assert [q.show_if for q in LIVE.questions] == [[]] * 15
    assert [q.text_by_planning for q in LIVE.questions] == [{}] * 15  # no approved wording
    assert QUESTIONS_ASKED == 15  # rule 10: the whole test is still the question budget


def test_v2_text_is_the_v1_text():
    assert testing.checksum(_text(V1_PATH)) == V1_CHECKSUM
    # everything but the version number: every question, option, fact and result text
    assert LIVE.model_dump(exclude={"version"}) == V1.model_dump(exclude={"version"})


def test_v2_behaves_exactly_like_v1():
    paths = random_paths(V1, RANDOM_PATHS, SEED)
    paths.append({})  # and the empty test
    for answers in paths:
        assert keys(visible_questions(LIVE, answers)) == keys(V1.questions)
        assert visible_answers(LIVE, answers) == answers
        assert evaluate(LIVE, answers) == evaluate(V1, answers)
    for lang in ("uz", "ru"):
        live, v1 = public_questions(LIVE, lang), public_questions(V1, lang)
        assert all(q.pop("show_if") == [] and q.pop("text_by_planning") == {} for q in live)
        assert all(q.pop("show_if") == [] and q.pop("text_by_planning") == {} for q in v1)
        assert live == v1


# ------------------------------------------------------------------ the mechanism


@pytest.mark.parametrize("case", CASES["cases"], ids=[c["name"] for c in CASES["cases"]])
def test_visibility_cases(case):
    definition = parse_definition(named_text(case["definition"]))
    assert keys(visible_questions(definition, case["answers"])) == case["visible"]
    visible = visible_answers(definition, case["answers"])
    assert visible == {k: v for k, v in case["answers"].items() if k in case["visible"]}


def test_public_questions_carry_show_if():
    questions = {q["key"]: q for q in public_questions(PROPOSAL, "uz")}
    assert questions["age_female"]["show_if"] == [
        {"question": "planning", "in": ["female", "both"]}
    ]
    assert questions["sperm_quality"]["show_if"] == [
        {"question": "tests_done", "in": ["spermogram", "sperm_us", "all"]}
    ]
    assert questions["planning"]["show_if"] == []


def _bad(show_if: dict[str, list[dict]]) -> str:
    return with_show_if(_text(DEFINITION_PATH), show_if)


@pytest.mark.parametrize(
    ("text", "message"),
    [
        (_bad({"age_female": [{"question": "tests_done", "in": ["none"]}]}), "not an earlier"),
        (_bad({"age_female": [{"question": "age_female", "in": ["na"]}]}), "not an earlier"),
        (_bad({"age_female": [{"question": "partner", "in": ["x"]}]}), "unknown question"),
        (_bad({"age_female": [{"question": "planning", "in": ["alien"]}]}), "no option"),
        (_bad({"age_female": [{"question": "planning", "in": []}]}), "at least 1 item"),
        (_bad({"age_female": [{"question": "planning", "in": ["male"], "x": 1}]}), "Extra inputs"),
        (_bad({"age_female": [{"question": "planning"}]}), "Field required"),
    ],
    ids=["forward", "self", "unknown-question", "unknown-option", "empty-in", "extra", "no-in"],
)
def test_show_if_validation(text, message):
    with pytest.raises(DefinitionError, match=message):
        parse_definition(text)


def with_wording(key: str, variants: dict) -> str:
    """The repo definition with `text_by_planning` on one question (test-only wording)."""
    data = yaml.safe_load(_text(DEFINITION_PATH))
    next(q for q in data["questions"] if q["key"] == key)["text_by_planning"] = variants
    return yaml.safe_dump(data, allow_unicode=True, sort_keys=False)


WORDING = {"uz": "Sherigingiz yoshi? (test)", "ru": "Возраст партнёрши? (тест)"}


@pytest.mark.parametrize(
    ("text", "message"),
    [
        (with_wording("age_female", {"alien": WORDING}), "no planning option"),
        (with_wording("age_female", {"male": {"uz": "x", "ru": " "}}), "needs uz and ru"),
        (with_wording("age_female", {"male": {"uz": "x"}}), "Field required"),
        (with_wording("planning", {"male": WORDING}), "needs an earlier"),
    ],
    ids=["unknown-key", "blank-ru", "missing-ru", "no-earlier-planning"],
)
def test_text_by_planning_validation(text, message):
    with pytest.raises(DefinitionError, match=message):
        parse_definition(text)


def test_text_by_planning_is_served_per_language():
    definition = parse_definition(with_wording("age_female", {"male": WORDING}))
    for lang in ("uz", "ru"):
        questions = {q["key"]: q for q in public_questions(definition, lang)}
        assert questions["age_female"]["text_by_planning"] == {"male": WORDING[lang]}
        assert questions["planning"]["text_by_planning"] == {}
    # wording never changes what is asked or scored
    answers = random_paths(V1, 200, SEED)
    assert all(evaluate(definition, a) == evaluate(LIVE, a) for a in answers)


def test_duplicate_keys_are_rejected():
    data = yaml.safe_load(_text(DEFINITION_PATH))
    data["questions"].append(data["questions"][0])
    with pytest.raises(DefinitionError, match="duplicate question key planning"):
        parse_definition(yaml.safe_dump(data, allow_unicode=True))
    data = yaml.safe_load(_text(DEFINITION_PATH))
    options = data["questions"][0]["options"]
    options.append(options[0])
    with pytest.raises(DefinitionError, match="duplicate option key"):
        parse_definition(yaml.safe_dump(data, allow_unicode=True))


def test_hidden_answers_never_reach_the_facts():
    answers = {"planning": "both", "age_female": "a30_34", "amh": "very_low"}
    facts, _, _ = facts_from_answers(PROPOSAL, answers)
    assert facts.age_female == 32 and facts.amh == 0.1
    facts, _, unknown = facts_from_answers(PROPOSAL, {**answers, "planning": "male"})
    assert facts.planning == "male" and facts.age_female is None and facts.amh is None
    assert unknown == []  # hidden is not unknown
    # the same answers on the repo YAML (no show_if) keep everything
    assert facts_from_answers(LIVE, {**answers, "planning": "male"})[0].amh == 0.1


# ------------------------------------------------------------------ verdict invariance


def _neutralised(answers: dict[str, str]) -> dict[str, str]:
    """v1 input: every question the proposal would hide answered with its neutral option."""
    shown = set(keys(visible_questions(PROPOSAL, answers)))
    return {k: (v if k in shown else NEUTRAL[k]) for k, v in answers.items()}


# Everything else stays at answers that stop nothing. No tests done keeps row 4 (tests
# needed, which reads age_female) reachable, so hiding the female age is exercised there.
BASELINE = {
    "planning": "both",
    "age_female": "a30_34",
    "age_male": "a25_34",
    "months_trying": "m6_12",
    "previous_pregnancies": "none",
    "diagnoses": "none",
    "serious_disease": "no",
    "pregnant": "no",
    "tests_done": "none",
    "sperm_quality": "unknown",
    "amh": "unknown",
    "under_care": "no",
    "ivf_planned": "no",
    "stress": "low",
    "sleep": "gt7",
}
AUDIENCE = ("planning", "age_female", "age_male", "previous_pregnancies", "pregnant", "amh")
# sperm_quality is gated on tests_done, and a diagnosis can set the same fact
SPERM_GATE = ("planning", "diagnoses", "tests_done", "sperm_quality")


def _product(varied: tuple[str, ...]) -> list[dict[str, str]]:
    options = [[o.key for o in PROPOSAL.question(key).options] for key in varied]
    return [
        {**BASELINE, **dict(zip(varied, combo, strict=True))}
        for combo in itertools.product(*options)
    ]


def _exhaustive_paths() -> list[dict[str, str]]:
    """planning x every audience-conditional question, and planning x the sperm-quality
    gate (with the diagnosis that can set the same fact), all option combinations."""
    return _product(AUDIENCE) + _product(SPERM_GATE)


def test_proposal_neutral_options_cover_every_conditional_question():
    conditional = {q.key for q in PROPOSAL.questions if q.show_if}
    assert set(NEUTRAL) == conditional
    for key, neutral in NEUTRAL.items():
        assert neutral in {o.key for o in PROPOSAL.question(key).options}


def test_verdict_invariance(record_property):
    """For every path: v1 with the hidden questions answered neutrally == the proposal
    with only the visible answers, on verdict, rule, KB entries and hard-stop (rule 1:
    hiding a question can only ever mean "treated as the neutral option")."""
    exhaustive = _exhaustive_paths()
    rng_paths = random_paths(PROPOSAL, RANDOM_PATHS, SEED)
    v1_cache: dict[tuple, tuple] = {}
    stops: set[str] = set()
    for answers in itertools.chain(exhaustive, rng_paths):
        v1_input = _neutralised(answers)
        key = tuple(sorted(v1_input.items()))
        if key not in v1_cache:
            v1_cache[key] = decision(evaluate(V1, v1_input))
        branched = decision(evaluate(PROPOSAL, answers))
        assert branched == v1_cache[key], answers
        if branched[3]:
            stops.add(branched[3])
    compared = len(exhaustive) + len(rng_paths)
    record_property("paths_compared", compared)
    print(f"verdict invariance: {compared} paths compared ({len(exhaustive)} exhaustive)")
    assert len(exhaustive) == 3 * 7 * 6 * 6 * 3 * 5 + 3 * 11 * 6 * 4 == 12_132
    assert compared == 17_132
    # the random paths reach every option of every question at least once ...
    for question in PROPOSAL.questions:
        chosen = {a[question.key] for a in rng_paths}
        assert chosen == {o.key for o in question.options}, question.key
    assert set(NEUTRAL) <= set(AUDIENCE + SPERM_GATE)
    # ... and every hard-stop the test can express (acute pain has no question)
    table = testing.routing_table()
    expressible = {s.id for s in table.hard_stops if s.enabled} - {"acute_pain"}
    assert stops == expressible


def test_routing_untouched():
    for path, expected in ROUTING_CHECKSUMS.items():
        data = (REPO / path).read_bytes().replace(b"\r\n", b"\n")
        assert hashlib.sha256(data).hexdigest() == expected, path
    assert hard_stops.triggered is testing.hard_stops.triggered  # the one engine


# ------------------------------------------------------------------ what the site serves


@pytest.fixture(autouse=True)
def _cache():
    cache.clear()
    yield
    cache.clear()


def _row(text: str, version: int, approver=None) -> TestDefinition:
    row = TestDefinition.objects.create(version=version, yaml_text=text)
    if approver is not None:
        row.approve(approver)
    return row


def post(client: Client, path: str, body: dict):
    return client.post(f"{BASE}{path}", json.dumps(body), content_type="application/json")


def put(client: Client, path: str, body: dict):
    return client.put(f"{BASE}{path}", json.dumps(body), content_type="application/json")


@pytest.mark.django_db
def test_current_picks_the_newest_approved_row(admin_user):
    assert TestDefinition.current() is None
    v1 = _row(_text(V1_PATH), 1)
    assert TestDefinition.current(approved_only=True) is None
    v1.approve(admin_user)
    v2 = _row(_text(DEFINITION_PATH), 2)
    assert TestDefinition.current() == v2  # newest of any state
    assert TestDefinition.current(approved_only=True) == v1


@pytest.mark.django_db
def test_a_draft_v2_never_replaces_the_approved_v1(admin_user, settings):
    v1 = _row(_text(V1_PATH), 1, admin_user)
    v2 = _row(named_text("proposal"), 2)
    client = Client()
    settings.WEBSITE_TEST_PREVIEW = False
    body = client.get(f"{BASE}/test/definition?lang=ru").json()
    assert body["available"] and not body["draft"] and body["version"] == 1
    assert all(q["show_if"] == [] for q in body["questions"])
    sid = post(client, "/test/sessions", {**ATTR, "lang": "ru"}).json()["id"]
    assert TestSubmission.objects.get(pk=sid).definition_checksum == v1.checksum
    settings.WEBSITE_TEST_PREVIEW = True
    body = client.get(f"{BASE}/test/definition?lang=ru").json()
    assert body["available"] and body["draft"] and body["version"] == 2
    shown = {q["key"]: q["show_if"] for q in body["questions"]}
    assert shown["amh"] == [{"question": "planning", "in": ["female", "both"]}]
    sid = post(client, "/test/sessions", {**ATTR, "lang": "ru"}).json()["id"]
    assert TestSubmission.objects.get(pk=sid).definition_checksum == v2.checksum


@pytest.mark.django_db
def test_nothing_approved_and_no_preview_means_no_test(settings):
    _row(_text(V1_PATH), 1)
    _row(_text(DEFINITION_PATH), 2)
    settings.WEBSITE_TEST_PREVIEW = False
    body = Client().get(f"{BASE}/test/definition?lang=uz").json()
    assert body == {
        "available": False,
        "draft": True,
        "name": LIVE.name.uz,
        "version": 2,
        "questions": [],
    }
    assert post(Client(), "/test/sessions", {**ATTR, "lang": "uz"}).status_code == 409


@pytest.mark.django_db
def test_seeding_an_empty_table_uses_the_file_version():
    row = testing.seed_definition()
    assert row.version == LIVE.version and row.approved is False
    assert testing.seed_definition() == row and TestDefinition.objects.count() == 1


# A man whose (stale) answers still say AMH < 0.2: v1 asks the AMH question and stops
# on it; the proposal hides it. Which one applies shows which definition finished it.
STALE_MALE = {
    "planning": "male",
    "age_female": "a30_34",
    "age_male": "a25_34",
    "months_trying": "m6_12",
    "previous_pregnancies": "none",
    "diagnoses": "none",
    "serious_disease": "no",
    "pregnant": "no",
    "tests_done": "none",
    "sperm_quality": "unknown",
    "amh": "very_low",
    "under_care": "no",
    "ivf_planned": "no",
    "stress": "low",
    "sleep": "gt7",
}


@pytest.mark.django_db
def test_hidden_answers_are_autosaved_but_ignored_at_finish(admin_user, kb_entries, settings):
    settings.WEBSITE_TEST_PREVIEW = False
    _row(named_text("proposal"), 2, admin_user)
    client = Client()
    sid = post(client, "/test/sessions", {**ATTR, "lang": "ru"}).json()["id"]
    first = {"planning": "both", "age_female": "a30_34", "amh": "very_low"}
    assert put(client, f"/test/sessions/{sid}/answers", {"answers": first}).status_code == 200
    r = put(client, f"/test/sessions/{sid}/answers", {"answers": STALE_MALE})
    assert r.status_code == 200 and len(r.json()["answered"]) == 15  # accepted, kept
    result = post(client, f"/test/sessions/{sid}/finish", {"lang": "ru"}).json()
    submission = TestSubmission.objects.get(pk=sid)
    assert "age_female" not in submission.facts and "amh" not in submission.facts
    assert submission.answers["amh"] == "very_low"  # stored, never scored
    assert submission.verdict == "RECOMMEND_PRODUCT" and result["result_key"] == "product"


@pytest.mark.django_db
def test_a_session_finishes_on_the_definition_it_started_on(admin_user, kb_entries, settings):
    settings.WEBSITE_TEST_PREVIEW = False
    v1 = _row(_text(V1_PATH), 1, admin_user)
    client = Client()
    started_on_v1 = post(client, "/test/sessions", {**ATTR, "lang": "ru"}).json()["id"]
    second_on_v1 = post(client, "/test/sessions", {**ATTR, "lang": "ru"}).json()["id"]
    # the client approves a branched v2 while both visitors are mid-test
    _row(named_text("proposal"), 2, admin_user)
    for sid in (started_on_v1, second_on_v1):
        put(client, f"/test/sessions/{sid}/answers", {"answers": STALE_MALE})
    post(client, f"/test/sessions/{started_on_v1}/finish", {"lang": "ru"})
    first = TestSubmission.objects.get(pk=started_on_v1)
    assert first.verdict == "ESCALATE_HUMAN" and first.facts["amh"] == 0.1  # v1 scored it
    # once the started row is gone (edited in place, or deleted) the served one applies
    v1.yaml_text = v1.yaml_text + "\n# edited\n"
    v1.save()
    post(client, f"/test/sessions/{second_on_v1}/finish", {"lang": "ru"})
    second = TestSubmission.objects.get(pk=second_on_v1)
    assert second.verdict == "RECOMMEND_PRODUCT" and "amh" not in second.facts


@pytest.mark.django_db
def test_autosave_validates_against_the_started_definition(admin_user, settings):
    settings.WEBSITE_TEST_PREVIEW = False
    _row(_text(V1_PATH), 1, admin_user)
    client = Client()
    sid = post(client, "/test/sessions", {**ATTR, "lang": "uz"}).json()["id"]
    data = yaml.safe_load(_text(DEFINITION_PATH))
    data["questions"][0]["options"].append(
        {"key": "other", "label": {"uz": "Boshqa", "ru": "Другое"}, "facts": {}}
    )
    _row(yaml.safe_dump(data, allow_unicode=True, sort_keys=False), 2, admin_user)
    answer = {"answers": {"planning": "other"}}
    assert put(client, f"/test/sessions/{sid}/answers", answer).status_code == 422
    fresh = post(client, "/test/sessions", {**ATTR, "lang": "uz"}).json()["id"]
    assert put(client, f"/test/sessions/{fresh}/answers", answer).status_code == 200


# ------------------------------------------------------------------ load_test_definition


def _load(*args: str) -> str:
    out = StringIO()
    call_command("load_test_definition", *args, stdout=out)
    return out.getvalue()


@pytest.mark.django_db
def test_load_test_definition_adds_one_draft_and_keeps_v1(admin_user, settings):
    v1 = _row(_text(V1_PATH), 1, admin_user)
    assert "created v2" in _load()
    assert "unchanged" in _load()  # idempotent
    rows = list(TestDefinition.objects.order_by("version"))
    assert [(r.version, r.approved) for r in rows] == [(1, True), (2, False)]
    assert rows[0] == v1 and rows[1].checksum == testing.checksum(_text(DEFINITION_PATH))
    settings.WEBSITE_TEST_PREVIEW = False
    assert testing.current_definition().row == v1  # the site keeps the approved v1


@pytest.mark.django_db
def test_load_test_definition_refuses_a_stale_version_or_a_broken_file(tmp_path):
    _row(_text(DEFINITION_PATH), 2)
    stale = tmp_path / "stale.yaml"
    stale.write_text(_text(DEFINITION_PATH) + "\n# edited\n", encoding="utf-8")
    with pytest.raises(CommandError, match="bump"):
        _load("--path", str(stale))
    broken = tmp_path / "broken.yaml"
    broken.write_text(_bad({"age_female": [{"question": "sleep", "in": ["lt6"]}]}), "utf-8")
    with pytest.raises(CommandError, match="invalid"):
        _load("--path", str(broken))
    assert TestDefinition.objects.count() == 1
