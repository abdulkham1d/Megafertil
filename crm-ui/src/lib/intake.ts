// Call intake facts (Call.intake_json) as Russian label / value rows for the call page.
// The keys and enum values are the agent's IntakeFacts (agent/intake/schema.py); the
// words live in i18n (intake.*). This only names the stored data, it adds no reading of
// it. Anything without a word (a new key, a new enum value) is shown as it came, so
// nothing disappears.
import type { TFunction } from "i18next";

export interface IntakeRow {
  key: string;
  label: string;
  value: string;
}

/**
 * Known keys in the order the agent asks for them (agent/rules/routing.yaml
 * required_facts), the facts it only listens for after them. The older `simulate_call`
 * keys (crm/calls/simulation.py) sit next to their IntakeFacts counterparts.
 */
const KEY_ORDER = [
  "planning",
  "age_female",
  "age_male",
  "months_trying",
  "previous_pregnancies",
  "diagnoses",
  "diagnosis",
  "amh",
  "sperm_quality",
  "tests_done",
  "tests",
  "under_care",
  "ivf_planned",
  "acute_pain",
  "pregnant",
  "serious_disease",
  "hard_stop",
  "unanswered_question",
];

/** Keys whose values use another key's words (the older simulated-call shape). */
const VALUE_WORDS = new Map([
  ["diagnosis", "diagnoses"],
  ["hard_stop", "diagnoses"],
  ["tests", "tests_done"],
]);

/** One level of the i18n catalogue: token -> word. */
type Words = Readonly<Record<string, unknown>>;

const NO_WORDS: Words = {};

/** The i18n object at `path`, or no words when there is none. */
function table(t: TFunction, path: string): Words {
  const found: unknown = t(path, { returnObjects: true });
  return found !== null && typeof found === "object" ? (found as Words) : NO_WORDS;
}

/**
 * The word for `token`, or the token itself. Own properties only: stored data is never
 * read as an i18n path, so free text ("a.b") and object members (`constructor`,
 * `__proto__`) stay as they came.
 */
function word(words: Words, token: string): string {
  const found = Object.hasOwn(words, token) ? words[token] : undefined;
  return typeof found === "string" ? found : token;
}

/** `words`: the words for this fact's string values. */
function scalar(t: TFunction, value: unknown, words: Words): string {
  if (value === null || value === undefined) return t("common.dash");
  if (typeof value === "boolean") return t(value ? "intake.yes" : "intake.no");
  if (typeof value === "string") return word(words, value);
  if (typeof value === "number") return String(value);
  return JSON.stringify(value);
}

function formatValue(t: TFunction, key: string, value: unknown, words: Words): string {
  if (Array.isArray(value)) {
    return value.length === 0 ? t("common.dash") : value.map((item) => scalar(t, item, words)).join(", ");
  }
  if (value !== null && typeof value === "object") {
    const entries = Object.entries(value);
    if (entries.length === 0) return t("common.dash");
    // e.g. {spermogram: "normal"}: the keys are this fact's values, the values results
    const results = table(t, "intake.results");
    return entries.map(([k, v]) => `${scalar(t, k, words)}: ${scalar(t, v, results)}`).join(", ");
  }
  if (key === "months_trying" && typeof value === "number") return t("intake.months", { n: value });
  return scalar(t, value, words);
}

function rank(key: string): number {
  const at = KEY_ORDER.indexOf(key);
  return at === -1 ? KEY_ORDER.length : at;
}

export function formatIntake(intake: Record<string, unknown>, t: TFunction): IntakeRow[] {
  const labels = table(t, "intake.labels");
  const values = table(t, "intake.values");
  const valueWords = (key: string): Words => {
    const name = VALUE_WORDS.get(key) ?? key;
    return Object.hasOwn(values, name) ? table(t, `intake.values.${name}`) : NO_WORDS;
  };
  return Object.entries(intake)
    .map(([key, value], received) => ({ key, value, received }))
    .sort((a, b) => rank(a.key) - rank(b.key) || a.received - b.received)
    .map(({ key, value }) => ({
      key,
      label: word(labels, key),
      value: formatValue(t, key, value, valueWords(key)),
    }));
}
