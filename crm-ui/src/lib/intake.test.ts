import { describe, expect, it } from "vitest";
import i18n from "../i18n";
import { formatIntake } from "./intake";

const t = i18n.t.bind(i18n);

/** [label, value] pairs, the shape the call page renders. */
function rows(intake: Record<string, unknown>): [string, string][] {
  return formatIntake(intake, t).map((row) => [row.label, row.value]);
}

describe("formatIntake", () => {
  it("labels every intake fact and puts them in the intake order, whatever order they come in", () => {
    // every IntakeFacts field (agent/intake/schema.py), deliberately shuffled
    const intake = {
      serious_disease: false,
      tests_done: ["spermogram", "ultrasound", "hormones", "genetics"],
      planning: "both",
      pregnant: false,
      diagnoses: ["varicocele_grade_2_3", "pcos"],
      age_male: 35,
      under_care: true,
      amh: 0.15,
      months_trying: 8,
      acute_pain: false,
      ivf_planned: false,
      sperm_quality: "reduced",
      previous_pregnancies: ["birth", "miscarriage"],
      age_female: 32,
    };
    expect(rows(intake)).toEqual([
      ["Кто планирует", "оба"],
      ["Возраст женщины", "32"],
      ["Возраст мужчины", "35"],
      ["Пытаются забеременеть", "8 мес."],
      ["Прошлые беременности", "роды, выкидыш"],
      ["Диагнозы", "варикоцеле 2–3 степени, СПКЯ"],
      ["АМГ", "0.15"],
      ["Качество спермы", "снижено"],
      ["Сделанные анализы", "спермограмма, УЗИ, гормоны, генетика"],
      ["Наблюдаются у врача", "да"],
      ["Планируют ЭКО / ИКСИ", "нет"],
      ["Острая боль", "нет"],
      ["Беременна сейчас", "нет"],
      ["Серьёзное заболевание", "нет"],
    ]);
  });

  it("keeps the raw key next to its label", () => {
    expect(formatIntake({ months_trying: 8 }, t)).toEqual([
      { key: "months_trying", label: "Пытаются забеременеть", value: "8 мес." },
    ]);
  });

  it.each([
    ["female", "женщина"],
    ["male", "мужчина"],
    ["both", "оба"],
  ])("names who is planning: %s", (value, word) => {
    expect(rows({ planning: value })).toEqual([["Кто планирует", word]]);
  });

  it.each([
    ["normal", "в норме"],
    ["reduced", "снижено"],
    ["azoospermia", "азооспермия"],
  ])("names the sperm quality: %s", (value, word) => {
    expect(rows({ sperm_quality: value })).toEqual([["Качество спермы", word]]);
  });

  it("names every previous pregnancy outcome", () => {
    expect(rows({ previous_pregnancies: ["birth", "miscarriage", "missed", "abortion"] })).toEqual([
      ["Прошлые беременности", "роды, выкидыш, замершая беременность, аборт"],
    ]);
  });

  it("names every diagnosis of the schema", () => {
    const diagnoses = [
      "azoospermia",
      "varicocele_grade_1",
      "varicocele_grade_2_3",
      "tubal_blockage",
      "adhesions",
      "endometriosis_mild",
      "endometriosis_severe",
      "low_amh",
      "pcos",
      "other_female",
      "other_male",
    ];
    expect(rows({ diagnoses })).toEqual([
      [
        "Диагнозы",
        "азооспермия, варикоцеле 1 степени, варикоцеле 2–3 степени, непроходимость труб, спайки, " +
          "эндометриоз лёгкой степени, эндометриоз тяжёлой степени, низкий АМГ, СПКЯ, " +
          "другой женский диагноз, другой мужской диагноз",
      ],
    ]);
  });

  it("shows a dash for an empty list, a missing value and an empty object", () => {
    expect(rows({ previous_pregnancies: [], diagnoses: null, tests: {} })).toEqual([
      ["Прошлые беременности", "—"],
      ["Диагнозы", "—"],
      ["Анализы", "—"],
    ]);
  });

  it("says yes and no for booleans, on unknown keys as well", () => {
    expect(rows({ under_care: true, ivf_planned: false, callback_ok: true })).toEqual([
      ["Наблюдаются у врача", "да"],
      ["Планируют ЭКО / ИКСИ", "нет"],
      ["callback_ok", "да"],
    ]);
  });

  it("keeps numbers as numbers and counts months", () => {
    expect(rows({ months_trying: 0, age_female: 41, amh: 1 })).toEqual([
      ["Возраст женщины", "41"],
      ["Пытаются забеременеть", "0 мес."],
      ["АМГ", "1"],
    ]);
  });

  it("falls back to the raw key and value, unknown keys last in the order they came", () => {
    expect(rows({ zeta: "abc", planning: "both", alpha: ["x", "y"], beta: 3 })).toEqual([
      ["Кто планирует", "оба"],
      ["zeta", "abc"],
      ["alpha", "x, y"],
      ["beta", "3"],
    ]);
  });

  it("falls back to the raw value when a known key carries an unknown one", () => {
    expect(rows({ planning: "grandparents", tests_done: ["ultrasound", "mri"] })).toEqual([
      ["Кто планирует", "grandparents"],
      ["Сделанные анализы", "УЗИ, mri"],
    ]);
  });

  it("never looks up free text as a translation key", () => {
    expect(rows({ note: "common.yes", other: "a.b: {{x}}", planning: "both.x" })).toEqual([
      ["Кто планирует", "both.x"],
      ["note", "common.yes"],
      ["other", "a.b: {{x}}"],
    ]);
  });

  it("reads keys named like object members as plain keys", () => {
    expect(rows({ constructor: "toString", toString: ["valueOf"], hasOwnProperty: true })).toEqual([
      ["constructor", "toString"],
      ["toString", "valueOf"],
      ["hasOwnProperty", "да"],
    ]);
  });

  it("reads a __proto__ key from the API's JSON as a plain key", () => {
    // JSON.parse keeps `__proto__` as an own key; a path lookup would reach Object.prototype
    const intake = JSON.parse('{"__proto__": "__proto__", "planning": "__proto__", "labels": "values"}');
    expect(rows(intake)).toEqual([
      ["Кто планирует", "__proto__"],
      ["__proto__", "__proto__"],
      ["labels", "values"],
    ]);
  });

  it("labels the older simulated-call facts and names the tests in their object", () => {
    // crm/calls/simulation.py writes this shape (calls made by `simulate_call`)
    const intake = {
      tests: { hormones: null, spermogram: "low_motility", ultrasound: "done", genetics: "normal" },
      diagnosis: "varicocele_grade_2",
      hard_stop: "tubal_blockage",
      unanswered_question: "metformin interaction",
    };
    expect(rows(intake)).toEqual([
      ["Диагноз", "варикоцеле 2 степени"],
      ["Анализы", "гормоны: —, спермограмма: снижена подвижность, УЗИ: сделано, генетика: в норме"],
      ["Стоп-условие", "непроходимость труб"],
      ["Вопрос без ответа", "metformin interaction"],
    ]);
  });

  it("keeps a test result it has no word for as stored", () => {
    expect(rows({ tests: { spermogram: "12 млн/мл", mri: "done" } })).toEqual([
      ["Анализы", "спермограмма: 12 млн/мл, mri: сделано"],
    ]);
  });

  it("shows a nested value it cannot name as JSON rather than dropping it", () => {
    expect(rows({ extra: [{ a: 1 }], planning: { who: "both" } })).toEqual([
      ["Кто планирует", "who: both"],
      ["extra", '{"a":1}'],
    ]);
  });
});
