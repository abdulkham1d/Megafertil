// Filters live in the URL so lists are shareable and the entry page can carry the
// reviewer's filter into prev/next navigation.
import { useCallback, useMemo } from "react";
import { useSearchParams } from "react-router";

export function useUrlFilters<K extends string>(keys: readonly K[]) {
  const [params, setParams] = useSearchParams();

  const filters = useMemo(() => {
    const out: Partial<Record<K, string>> = {};
    for (const key of keys) {
      const value = params.get(key);
      if (value) out[key] = value;
    }
    return out;
  }, [params, keys]);

  const page = Math.max(1, Number(params.get("page") ?? "1") || 1);

  const setFilter = useCallback(
    (key: K, value: string) => {
      const next = new URLSearchParams(params);
      if (value) next.set(key, value);
      else next.delete(key);
      next.delete("page"); // a new filter starts on page one
      setParams(next, { replace: true });
    },
    [params, setParams],
  );

  const setPage = useCallback(
    (nextPage: number) => {
      const next = new URLSearchParams(params);
      if (nextPage > 1) next.set("page", String(nextPage));
      else next.delete("page");
      setParams(next);
    },
    [params, setParams],
  );

  const reset = useCallback(() => setParams(new URLSearchParams(), { replace: true }), [setParams]);

  /** The filter part of the query string, for links that must keep it. */
  const filterQuery = useMemo(() => {
    const next = new URLSearchParams();
    for (const key of keys) {
      const value = params.get(key);
      if (value) next.set(key, value);
    }
    const s = next.toString();
    return s ? `?${s}` : "";
  }, [params, keys]);

  return { filters, page, setFilter, setPage, reset, filterQuery };
}
