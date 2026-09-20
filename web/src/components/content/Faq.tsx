// FAQ accordion on native <details>: keyboard and screen-reader behaviour for free,
// works before hydration. Items come from the admin (published per language).
import type { FaqItem } from "#src/lib/api";

interface FaqProps {
  items: FaqItem[];
  emptyText: string;
}

export function Faq({ items, emptyText }: FaqProps) {
  if (items.length === 0) return <p className="text-muted">{emptyText}</p>;
  return (
    <div className="divide-y divide-line rounded-[var(--radius-card)] border border-line bg-surface" data-testid="faq">
      {items.map((item) => (
        <details key={item.id} className="group px-5 py-4 open:bg-brand-50/40">
          <summary className="flex min-h-11 cursor-pointer list-none items-center justify-between gap-4 text-base font-semibold [&::-webkit-details-marker]:hidden">
            <span>{item.question}</span>
            <span aria-hidden="true" className="shrink-0 text-brand-600 transition-transform group-open:rotate-45">+</span>
          </summary>
          <p className="mt-3 text-ink-soft">{item.answer}</p>
        </details>
      ))}
    </div>
  );
}
