# Free test: audience branching table (template for the client to sign)

> **This is a proposal. It has no effect.** The live definition
> (`crm/website/test_definition.yaml`, version 2) ships with every `show_if` empty and
> asks every visitor all fifteen questions, exactly as version 1 does. Nothing below
> reaches the site until the client signs this table and a follow-up commit quotes the
> signed rows in `docs/DECISIONS.md` and fills `show_if` from them, and only them
> (CLAUDE.md section 12: which audience is asked what is routing-adjacent and is never a
> developer's choice).

Mechanism (B2-1, `docs/API.md`, "The free test"): a question with `show_if` is asked only
when every condition holds; a condition names an earlier question and the options that
show this one. An answer to a hidden question is never scored: the visitor's situation is
treated exactly as the **neutral option** in the last column. The routing verdict still
comes only from `agent/rules` (rule 1). `crm/website/tests/test_branching.py`
(`test_verdict_invariance`) proves, on a test-only copy of the definition with these
conditions, that version 1 answered with the neutral option and the branched test give
the same verdict, rule, KB entries and hard-stop on 17,132 answer paths (every
combination of planning with the audience questions, every combination of planning,
diagnosis, tests done and spermogram result, and 5,000 seeded random paths).

## Proposed rows

Question and option texts are quoted verbatim from the definition.

| # | Question | Shown when | Why it is proposed | Neutral option when hidden | Client decision |
|---|---|---|---|---|---|
| 1 | `age_female`: «Возраст женщины» / «Ayolning yoshi» | planning is «Я (женщина)» or «Мы вместе (пара)» | The routing table needs the woman's age only when the woman plans (`required_facts`: `age_female` when planning is female or both). A man planning alone answers «Не относится» in version 1. | `na` «Не относится» / «Tegishli emas» | [ ] as proposed [ ] always ask [ ] other: |
| 2 | `age_male`: «Возраст мужчины» / «Erkakning yoshi» | planning is «Я (мужчина)» or «Мы вместе (пара)» | The mirror of row 1. The routing table requires the man's age only when the man plans alone. | `na` «Не относится» / «Tegishli emas» | [ ] as proposed [ ] always ask [ ] other: |
| 3 | `previous_pregnancies`: «Были ли раньше беременности и чем они закончились?» / «Avval homiladorlik boʻlganmi va qanday yakunlangan?» | planning is «Я (женщина)» or «Мы вместе (пара)» | Required by the routing table only when the woman plans. **Check:** this answer is the only input of the proposed recurrent-miscarriage hard-stop (CLAUDE.md section 7, still disabled). Hiding it for a man planning alone means that hard-stop could never fire for him once enabled. | `na` «Не относится» / «Tegishli emas» | [ ] as proposed [ ] always ask [ ] other: |
| 4 | `pregnant`: «Вы сейчас беременны?» / «Hozir homiladormisiz?» | planning is «Я (женщина)» or «Мы вместе (пара)» | The question is addressed to the person answering. **Check:** it is the only input of the "currently pregnant" hard-stop (Q67, Q526). Hidden, it is scored as «Не относится», which never stops the test. | `na` «Не относится» / «Tegishli emas» | [ ] as proposed [ ] always ask [ ] other: |
| 5 | `sperm_quality`: «Каков результат спермограммы?» / «Spermogramma natijasi qanday?» | tests done is «Спермограмма», «Спермограмма и УЗИ» or «Всё перечисленное» | Without a spermogram there is no result to report. **Check:** the answer «Сперматозоиды не обнаружены» is an input of the azoospermia hard-stop (Q345, Q77); the diagnosis «Азооспермия» still reaches it when this question is hidden. | `unknown` «Не сдавали / не знаю» / «Topshirilmagan / bilmayman» | [ ] as proposed [ ] always ask [ ] other: |
| 6 | `amh`: «Показатель АМГ (антимюллеров гормон)» / «AMG (anti-Myuller gormoni) koʻrsatkichi» | planning is «Я (женщина)» or «Мы вместе (пара)» | Proposed because the options include «Не относится» for people the question does not concern; the client decides whether a man planning alone is one of them. **Check:** «Очень низкий (меньше 0,2)» is an input of the AMH < 0.2 hard-stop (Q78); the diagnosis «Низкий АМГ» still reaches it when this question is hidden. | `na` «Не относится» / «Tegishli emas» | [ ] as proposed [ ] always ask [ ] other: |

All other questions (`planning`, `months_trying`, `diagnoses`, `serious_disease`,
`tests_done`, `under_care`, `ivf_planned`, `stress`, `sleep`) stay asked of everyone.

## What the visitor would see

| Who is planning | Questions asked, as proposed |
|---|---|
| a woman | 14 with a spermogram, 13 without |
| a man | 11 with a spermogram, 10 without |
| a couple | 15 with a spermogram, 14 without |

**Owner question (TZ section 4):** the TZ describes a fifteen-question test. Do these
shorter paths satisfy it? The routing budget is unchanged either way: the test still
counts as the full questionnaire (`QUESTIONS_ASKED = 15`, rule 10).

## Not in this table

- **Reworded questions per audience** (for example a question addressed to the partner
  instead of the person answering). The mechanism for it (`text_by_planning`) exists but
  is empty: it needs the exact Uzbek and Russian wording from the client first (rule 11).
- New questions or new options. Any text change is a new definition version that the
  client approves again in admin.

## Sign-off

Client: ____________________ Date: ____________

After signing: a follow-up commit fills `show_if` from the rows marked "as proposed"
(or the signed "other" wording), sets `version:` above every stored definition
(`manage.py load_test_definition` refuses otherwise), adds a `docs/DECISIONS.md` line
quoting the signed rows, and the client approves that definition in admin (Сайт →
Определения теста → Утвердить). Until the approval the public site keeps the approved
version; `WEBSITE_TEST_PREVIEW=1` shows the draft.
