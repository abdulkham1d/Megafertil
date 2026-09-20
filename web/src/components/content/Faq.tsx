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
    <div className="border-b border-line" data-testid="faq">
      {items.map((item) => (
        <details key={item.id} className="group rule py-1">
          <summary className="flex min-h-14 cursor-pointer list-none items-center justify-between gap-6 py-3 text-lg font-semibold text-ink [&::-webkit-details-marker]:hidden">
            <span>{item.question}</span>
            <span aria-hidden="true" className="shrink-0 font-display text-[1.75rem] font-medium leading-none text-accent transition-transform duration-200 ease-out group-open:rotate-45">
              +
            </span>
          </summary>
          <p className="max-w-[62ch] pb-5 text-base text-ink-soft">{item.answer}</p>
        </details>
      ))}
    </div>
  );
}
