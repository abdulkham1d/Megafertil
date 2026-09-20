import type { AnchorHTMLAttributes } from "react";
import { usePageContext } from "vike-react/usePageContext";
import { localizedPath, type Locale } from "#src/lib/locale";

interface LinkProps extends AnchorHTMLAttributes<HTMLAnchorElement> {
  href: string;
  locale?: Locale;
}

/** Internal link that keeps the current language prefix ("/test" -> "/ru/test"). */
export function Link({ href, locale, className, ...props }: LinkProps) {
  const pageContext = usePageContext();
  const target = locale ?? (pageContext.locale as Locale);
  const isActive = pageContext.urlPathname === href || (href !== "/" && pageContext.urlPathname.startsWith(`${href}/`));
  return (
    <a
      href={localizedPath(href, target)}
      className={className}
      aria-current={isActive ? "page" : undefined}
      {...props}
    />
  );
}
