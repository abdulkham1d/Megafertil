// <html data-theme="…"> when the visitor picked a theme (cookie, read in
// +onCreatePageContext.server.ts). Absent means "follow the OS" — styles.css decides.
// Server-side only (vike-react renders html attributes in onRenderHtml), so client-side
// navigation leaves the attribute alone and the toggle stays in charge of it.
import type { PageContextServer } from "vike/types";

export default (pageContext: PageContextServer) => (pageContext.theme ? { "data-theme": pageContext.theme } : {});
