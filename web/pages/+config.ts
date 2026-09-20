import vikeReact from "vike-react/config";
import type { Config } from "vike/types";

// Every content page renders on the Hono server at request time (SSR): the admin can
// change prices, FAQ and articles without a rebuild, and crawlers/link previews get the
// real HTML. Only content-free shells opt into build-time pre-rendering per page.
export default {
  extends: vikeReact,
  prerender: false,
  ssr: true,
  title: "MegaFertil",
  viewport: "responsive",
  passToClient: ["locale", "settings"],
} satisfies Config;
