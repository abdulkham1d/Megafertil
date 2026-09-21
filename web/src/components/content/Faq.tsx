// FAQ accordion: a button per question (aria-expanded / aria-controls) and an answer
// region that opens with an animated height (Motion measures `auto`). Items come from
// the admin (published per language). Keyboard: Tab to a question, Enter or Space toggles.
import { AnimatePresence, m } from "motion/react";
import { useState } from "react";
import type { FaqItem } from "#src/lib/api";
import { EASE_IN, EASE_OUT } from "#src/motion/tokens";

interface FaqProps {
  items: FaqItem[];
  emptyText: string;
}

interface ItemProps {
  item: FaqItem;
  open: boolean;
  onToggle: () => void;
}

function Item({ item, open, onToggle }: ItemProps) {
  const panelId = `faq-${item.id}`;
  const buttonId = `faq-${item.id}-button`;
  return (
    <div className="rule" data-testid="faq-item">
      <h3 className="m-0">
        <button
          type="button"
          id={buttonId}
          aria-expanded={open}
          aria-controls={panelId}
          onClick={onToggle}
          className="flex min-h-14 w-full cursor-pointer items-center justify-between gap-6 py-4 text-left text-lg font-semibold text-ink"
        >
          <span>{item.question}</span>
          <m.span
            aria-hidden="true"
            className="shrink-0 font-display text-[1.75rem] font-medium leading-none text-accent"
            animate={{ rotate: open ? 45 : 0 }}
            transition={{ duration: 0.2, ease: EASE_OUT }}
          >
            +
          </m.span>
        </button>
      </h3>
      <AnimatePresence initial={false}>
        {open && (
          <m.div
            key="panel"
            id={panelId}
            role="region"
            aria-labelledby={buttonId}
            className="overflow-hidden"
            initial={{ height: 0, opacity: 0 }}
            animate={{ height: "auto", opacity: 1, transition: { duration: 0.28, ease: EASE_OUT } }}
            exit={{ height: 0, opacity: 0, transition: { duration: 0.18, ease: EASE_IN } }}
          >
            <p className="max-w-[62ch] pb-5 text-base text-ink-soft">{item.answer}</p>
          </m.div>
        )}
      </AnimatePresence>
    </div>
  );
}

export function Faq({ items, emptyText }: FaqProps) {
  const [openId, setOpenId] = useState<number | null>(null);
  if (items.length === 0) return <p className="text-muted">{emptyText}</p>;
  return (
    <div className="border-b border-line" data-testid="faq">
      {items.map((item) => (
        <Item key={item.id} item={item} open={openId === item.id} onToggle={() => setOpenId((cur) => (cur === item.id ? null : item.id))} />
      ))}
    </div>
  );
}
