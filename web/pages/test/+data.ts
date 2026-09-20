import type { PageContextServer } from "vike/types";
import type { TestDefinition } from "#src/lib/api";
import { serverFetchOr } from "#src/lib/server";

export type Data = { definition: TestDefinition };

const UNAVAILABLE: TestDefinition = { version: 0, draft: true, questions: [], available: false, name: "" };

export async function data(pageContext: PageContextServer): Promise<Data> {
  const lang = pageContext.locale ?? "uz";
  const definition = await serverFetchOr<TestDefinition>(`/test/definition?lang=${lang}`, UNAVAILABLE, { cacheMs: 10_000 });
  return { definition };
}
