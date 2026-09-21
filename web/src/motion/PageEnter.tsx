// Page body fade on client-side navigation only. The first (server) render must carry
// no `initial` styles: the page is the LCP and must paint complete. `hydrated` flips
// after the first mount, so every later route change animates 8 px up.
import { m } from "motion/react";
import { useEffect, type ReactNode } from "react";
import { enter } from "#src/motion/tokens";

let hydrated = false;

export function PageEnter({ pathname, children }: { pathname: string; children: ReactNode }) {
  useEffect(() => {
    hydrated = true;
  }, []);
  return (
    <m.div key={pathname} initial={hydrated ? { opacity: 0, y: 8 } : false} animate={{ opacity: 1, y: 0 }} transition={enter}>
      {children}
    </m.div>
  );
}
