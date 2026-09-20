// Big tap-target single choice, done as a proper ARIA radiogroup: one tab stop, arrow
// keys move and select (roving tabindex), Space/Enter select. Used by the test
// wizard and the order form's pack picker.
import { useRef } from "react";
import type { KeyboardEvent, ReactNode } from "react";

export interface RadioCardOption {
  key: string;
  label: ReactNode;
  description?: ReactNode;
}

interface RadioCardsProps {
  options: RadioCardOption[];
  value: string | null;
  onChange: (key: string) => void;
  labelledBy: string;
  columns?: 1 | 2;
  size?: "md" | "lg";
}

export function RadioCards({ options, value, onChange, labelledBy, columns = 1, size = "lg" }: RadioCardsProps) {
  const refs = useRef<(HTMLButtonElement | null)[]>([]);
  const selectedIndex = options.findIndex((o) => o.key === value);
  const tabStop = selectedIndex === -1 ? 0 : selectedIndex;

  function move(from: number, delta: number) {
    const to = (from + delta + options.length) % options.length;
    const option = options[to];
    if (!option) return;
    onChange(option.key);
    refs.current[to]?.focus();
  }

  function onKeyDown(event: KeyboardEvent<HTMLButtonElement>, index: number) {
    switch (event.key) {
      case "ArrowDown":
      case "ArrowRight":
        event.preventDefault();
        move(index, 1);
        break;
      case "ArrowUp":
      case "ArrowLeft":
        event.preventDefault();
        move(index, -1);
        break;
      case "Home":
        event.preventDefault();
        move(index, -index);
        break;
      case "End":
        event.preventDefault();
        move(index, options.length - 1 - index);
        break;
      default:
    }
  }

  return (
    <div role="radiogroup" aria-labelledby={labelledBy} className={"grid gap-2 " + (columns === 2 ? "sm:grid-cols-2" : "")}>
      {options.map((option, i) => {
        const active = option.key === value;
        return (
          <button
            key={option.key}
            ref={(el) => {
              refs.current[i] = el;
            }}
            type="button"
            role="radio"
            aria-checked={active}
            tabIndex={i === tabStop ? 0 : -1}
            data-value={option.key}
            onClick={() => onChange(option.key)}
            onKeyDown={(e) => onKeyDown(e, i)}
            className={
              "rounded-[var(--radius-control)] border px-4 text-left transition-colors focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-brand-600 " +
              (size === "lg" ? "min-h-12 py-3 text-base " : "min-h-14 py-3 ") +
              (active ? "border-brand-600 bg-brand-50 text-brand-800" : "border-line-strong bg-surface hover:border-brand-300")
            }
          >
            <span className="block font-medium">{option.label}</span>
            {option.description && <span className="block text-sm text-ink-soft">{option.description}</span>}
          </button>
        );
      })}
    </div>
  );
}
