import { useData } from "vike-react/useData";
import { JsonLd } from "#src/components/JsonLd";
import { faqLd } from "#src/lib/seo";
import type { Data } from "./+data";

export default function Head() {
  const { faq } = useData<Data>();
  if (faq.length === 0) return null;
  return <JsonLd data={faqLd(faq)} />;
}
