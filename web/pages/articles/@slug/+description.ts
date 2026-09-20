import type { PageContext } from "vike/types";
import type { Data } from "./+data";

export default (pageContext: PageContext) => {
  const article = (pageContext.data as Data | undefined)?.article;
  return article?.meta_description || article?.lead || "";
};
