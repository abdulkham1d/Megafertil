// Renders an admin-approved product text (plain text, paragraphs separated by blank
// lines). Optional "Label: text" paragraphs get a bold lead-in; `columns` lays the
// paragraphs out side by side on desktop (one column per paragraph). Never HTML.
interface SectionTextProps {
  text: string;
  labelled?: boolean;
  columns?: boolean;
  className?: string;
}

export function splitParagraphs(text: string): string[] {
  return text
    .split(/\n\s*\n/)
    .map((p) => p.trim())
    .filter(Boolean);
}

export function SectionText({ text, labelled = false, columns = false, className = "" }: SectionTextProps) {
  const paragraphs = splitParagraphs(text);
  const render = (p: string, i: number) => {
    const match = labelled ? /^([^:]{2,40}):\s+(.+)$/s.exec(p) : null;
    return match ? (
      <p key={i}>
        <strong className="text-ink">{match[1]}.</strong> {match[2]}
      </p>
    ) : (
      <p key={i}>{p}</p>
    );
  };
  if (columns && paragraphs.length > 1) {
    return (
      <div className={"grid gap-6 md:gap-10 " + (paragraphs.length >= 3 ? "md:grid-cols-3" : "md:grid-cols-2") + " " + className}>
        {paragraphs.map((p, i) => (
          <div key={i} className="prose-site border-t border-line pt-4">
            {render(p, i)}
          </div>
        ))}
      </div>
    );
  }
  return <div className={"prose-site " + className}>{paragraphs.map(render)}</div>;
}
