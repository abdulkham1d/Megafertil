// Renders an admin-approved product section (plain text, paragraphs separated by blank
// lines). Optional "Label: text" paragraphs get a bold lead-in. Never HTML.
interface SectionTextProps {
  text: string;
  labelled?: boolean;
  className?: string;
}

export function SectionText({ text, labelled = false, className = "" }: SectionTextProps) {
  const paragraphs = text
    .split(/\n\s*\n/)
    .map((p) => p.trim())
    .filter(Boolean);
  return (
    <div className={"prose-site " + className}>
      {paragraphs.map((p, i) => {
        const match = labelled ? /^([^:]{2,40}):\s+(.+)$/s.exec(p) : null;
        return match ? (
          <p key={i}>
            <strong className="text-ink">{match[1]}.</strong> {match[2]}
          </p>
        ) : (
          <p key={i}>{p}</p>
        );
      })}
    </div>
  );
}
