// The free test (TZ §4): intro → 15 screens → result → Ha / Yo'q → contact → thanks.
// Answers are autosaved after every screen; the session id lives in localStorage so
// an interrupted test resumes. The verdict is computed by the CRM (routing engine).
// After «Ha» the contact form replaces the question and receives focus.
// Question texts, help lines and option labels are the client-approved definition from the
// API, shown as they are: they carry data-verbatim (the own-copy guards skip them).
import { useEffect, useReducer, useRef, useState } from "react";
import { useTranslation } from "react-i18next";
import { m } from "motion/react";
import { ArrowLeft, ArrowRight } from "@phosphor-icons/react";
import {
  finishTestSession,
  saveTestAnswers,
  sendTestContact,
  startTestSession,
  type TestDefinition,
  type TestResult,
} from "#src/lib/api";
import { captureAttribution, trackBeacon } from "#src/lib/attribution";
import type { Locale } from "#src/lib/locale";
import { Link } from "#src/components/Link";
import { RadioCards } from "#src/components/RadioCards";
import { ContactForm, type ContactValues } from "./ContactForm";
import { ResultView, offersOrder, offersProductPage } from "./ResultView";
import { CheckDraw } from "#src/motion/CheckDraw";
import { EASE_OUT, spring } from "#src/motion/tokens";
import {
  allAnswered,
  clearStored,
  firstUnanswered,
  initialState,
  isAnswered,
  loadStored,
  reduce,
  saveStored,
} from "./wizard";

interface TestWizardProps {
  definition: TestDefinition;
  locale: Locale;
}

export function TestWizard({ definition, locale }: TestWizardProps) {
  const { t } = useTranslation();
  const [state, dispatch] = useReducer(reduce, initialState);
  const [result, setResult] = useState<TestResult | null>(null);
  const [busy, setBusy] = useState(false);
  const [stored, setStored] = useState<ReturnType<typeof loadStored>>(null);
  const [decided, setDecided] = useState<"yes" | "no" | null>(null);
  const questions = definition.questions;
  const total = questions.length;
  const question = questions[state.index];
  const stateRef = useRef(state);
  stateRef.current = state;
  const headingRef = useRef<HTMLElement | null>(null);
  const contactRef = useRef<HTMLDivElement | null>(null);
  const declinedRef = useRef<HTMLElement | null>(null);
  // 1 = forward, -1 = back: the next question enters from the side the reader is moving to
  const direction = useRef(1);

  // Each new screen moves focus to its heading, so keyboard and screen-reader users
  // hear where they are (scrolling alone only helps sighted users). After «Ha» the
  // contact form is the next step: it scrolls into view and its first field gets focus.
  // After «Yo'q» the confirmation that replaced the card gets focus, so it is announced.
  useEffect(() => {
    if (state.stage === "intro") return;
    if (state.stage === "contact") {
      revealContactForm(contactRef.current);
      return;
    }
    if (state.stage === "declined" && declinedRef.current) {
      declinedRef.current.focus({ preventScroll: true });
      declinedRef.current.scrollIntoView?.({ block: "nearest" });
      return;
    }
    headingRef.current?.focus({ preventScroll: false });
  }, [state.stage, state.index]);

  useEffect(() => {
    setStored(loadStored(window.localStorage));
  }, []);

  // Leaving mid-test is a funnel event (TZ §9); pagehide is what phones actually fire.
  useEffect(() => {
    function onHide() {
      const s = stateRef.current;
      if (s.stage === "question" || s.stage === "finishing") trackBeacon("test_abandoned", locale);
    }
    window.addEventListener("pagehide", onHide);
    return () => window.removeEventListener("pagehide", onHide);
  }, [locale]);

  async function start(resume: boolean) {
    setBusy(true);
    try {
      if (resume && stored && !stored.finished) {
        dispatch({ type: "start", sessionId: stored.sessionId, answers: stored.answers });
        const idx = firstUnanswered(questions, stored.answers);
        for (let i = 0; i < idx; i += 1) dispatch({ type: "next", total, from: i });
        return;
      }
      const session = await startTestSession(locale, captureAttribution());
      clearStored(window.localStorage);
      dispatch({ type: "start", sessionId: session.id });
      saveStored(window.localStorage, { sessionId: session.id, lang: locale, answers: {}, finished: false });
    } catch {
      dispatch({ type: "error", message: t("test.error") });
    } finally {
      setBusy(false);
    }
  }

  function answer(value: string) {
    if (!question) return;
    dispatch({ type: "answer", key: question.key, value });
  }

  async function next() {
    if (!question || !state.sessionId) return;
    if (!isAnswered(state, question)) {
      dispatch({ type: "error", message: t("test.required") });
      return;
    }
    const answers = state.answers;
    saveStored(window.localStorage, { sessionId: state.sessionId, lang: locale, answers, finished: false });
    void saveTestAnswers(state.sessionId, { [question.key]: answers[question.key] as string }).catch(() => undefined);
    if (state.index + 1 >= total) {
      await finish(answers);
      return;
    }
    direction.current = 1;
    dispatch({ type: "next", total, from: state.index });
  }

  async function finish(answers: Record<string, string>) {
    if (!state.sessionId) return;
    if (!allAnswered(questions, answers)) {
      dispatch({ type: "goto", index: firstUnanswered(questions, answers) });
      dispatch({ type: "error", message: t("test.required") });
      return;
    }
    dispatch({ type: "finish" });
    setBusy(true);
    try {
      await saveTestAnswers(state.sessionId, answers);
      const r = await finishTestSession(state.sessionId, locale);
      setResult(r);
      saveStored(window.localStorage, { sessionId: state.sessionId, lang: locale, answers, finished: true });
      dispatch({ type: "finished" });
      window.scrollTo({ top: 0 });
    } catch {
      dispatch({ type: "error", message: t("test.error") });
    } finally {
      setBusy(false);
    }
  }

  async function wantsContact(yes: boolean) {
    if (!state.sessionId) return;
    setDecided(yes ? "yes" : "no");
    dispatch({ type: "wants_contact", yes });
    if (!yes) {
      void sendTestContact(state.sessionId, { name: "", phone: "", wants_contact: false }).catch(() => undefined);
    }
  }

  async function submitContact(values: ContactValues) {
    if (!state.sessionId) return;
    setBusy(true);
    try {
      await sendTestContact(state.sessionId, { ...values, wants_contact: true });
      dispatch({ type: "thanks" });
    } catch {
      dispatch({ type: "error", message: t("test.error") });
    } finally {
      setBusy(false);
    }
  }

  if (state.stage === "intro") {
    return (
      <div className="card p-6 md:p-8" data-testid="test-intro">
        <h1 className="display-3">{t("test.name")}</h1>
        <p className="mt-3 text-ink-soft">{t("test.intro")}</p>
        {definition.draft && <p className="mt-3 text-sm text-muted">{t("test.draftNote")}</p>}
        {state.error && <p className="field-error mt-3" role="alert">{state.error}</p>}
        <div className="mt-6 flex flex-col gap-3 sm:flex-row">
          {stored && !stored.finished && Object.keys(stored.answers).length > 0 && (
            <button type="button" className="btn-primary" disabled={busy} onClick={() => start(true)}>
              {t("test.resume")}
            </button>
          )}
          <button type="button" className={stored && !stored.finished && Object.keys(stored.answers).length ? "btn-secondary" : "btn-primary"} disabled={busy} onClick={() => start(false)} data-testid="test-start">
            {stored && !stored.finished && Object.keys(stored.answers).length ? t("test.restart") : t("test.start")}
          </button>
        </div>
      </div>
    );
  }

  if (state.stage === "result" || state.stage === "declined") {
    return result ? (
      <ResultView result={result} onWantsContact={wantsContact} decided={decided} headingRef={headingRef} declinedRef={declinedRef} />
    ) : null;
  }

  if (state.stage === "contact" && result) {
    return (
      <ResultView
        result={result}
        onWantsContact={wantsContact}
        decided="yes"
        headingRef={headingRef}
        contact={
          // scroll-mt clears the sticky header when the form scrolls to the top
          <div ref={contactRef} className="mt-8 scroll-mt-24">
            <ContactForm title={t("test.contact.title")} busy={busy} error={state.error} onSubmit={submitContact} />
          </div>
        }
      />
    );
  }

  if (state.stage === "thanks") {
    return (
      <div className="card p-6 text-center" data-testid="test-thanks">
        <CheckDraw />
        <p className="mt-4 text-lg font-semibold" tabIndex={-1} ref={(el) => { headingRef.current = el; }}>
          {t("test.contact.thanks")}
        </p>
        {/* the same rule as the result screen: nothing about the product after a hard-stop */}
        {result && offersProductPage(result.cta) && (
          <div className="mt-6 flex flex-col gap-3 sm:flex-row sm:justify-center">
            <Link href="/megafertil" className="btn-secondary">{t("cta.learnMore")}</Link>
            {offersOrder(result.cta) && <Link href="/order" className="btn-primary">{t("cta.order")}</Link>}
          </div>
        )}
      </div>
    );
  }

  // question screens (and the "finishing" spinner state)
  const current = state.index + 1;
  const selected = question ? state.answers[question.key] : undefined;
  return (
    <div data-testid="test-question" data-question={question?.key}>
      <div className="mb-4 flex items-center justify-between text-sm text-muted">
        <span aria-live="polite">{t("test.progress", { current, total })}</span>
        <span>{t("test.name")}</span>
      </div>
      <div className="h-1 w-full overflow-hidden bg-line" aria-hidden="true">
        <m.div className="h-full origin-left bg-accent" initial={false} animate={{ scaleX: current / total }} transition={spring} />
      </div>
      {/* enter-only: the previous question leaves at once so a tap never lands on an exiting screen */}
      {question && (
        <m.div key={question.key} className="mt-6" initial={{ opacity: 0, x: 24 * direction.current }} animate={{ opacity: 1, x: 0 }} transition={{ duration: 0.28, ease: EASE_OUT }}>
          <h2
            id="test-question-heading"
            className="display-3 outline-none"
            data-verbatim=""
            tabIndex={-1}
            ref={(el) => {
              headingRef.current = el;
            }}
          >
            {question.text}
          </h2>
          {question.help && (
            <p id="test-question-help" className="mt-1 text-sm text-muted" data-verbatim="">
              {question.help}
            </p>
          )}
          <div className="mt-4">
            <RadioCards
              options={question.options.map((o) => ({ key: o.key, label: <span data-verbatim="">{o.label}</span> }))}
              value={selected ?? null}
              onChange={answer}
              labelledBy="test-question-heading"
            />
          </div>
        </m.div>
      )}
      {state.error && (
        <p className="field-error mt-3" role="alert">
          {state.error}
        </p>
      )}
      <div className="mt-6 flex items-center justify-between gap-3">
        <button
          type="button"
          className="btn-ghost"
          onClick={() => {
            direction.current = -1;
            dispatch({ type: "back" });
          }}
          disabled={state.index === 0 || busy}
        >
          <ArrowLeft size={18} aria-hidden="true" /> {t("test.back")}
        </button>
        <button type="button" className="btn-primary" onClick={next} disabled={busy} data-testid="test-next">
          {busy ? t("test.saving") : current === total ? t("test.finish") : t("test.next")}
          {!busy && <ArrowRight size={18} aria-hidden="true" />}
        </button>
      </div>
    </div>
  );
}

function prefersReducedMotion(): boolean {
  return window.matchMedia?.("(prefers-reduced-motion: reduce)").matches ?? false;
}

/** Brings the contact form into view (instantly under reduced motion) and focuses its name field. */
function revealContactForm(box: HTMLElement | null): void {
  if (!box) return;
  box.scrollIntoView({ behavior: prefersReducedMotion() ? "instant" : "smooth", block: "start" });
  box.querySelector<HTMLInputElement>("input[name='name']")?.focus({ preventScroll: true });
}
