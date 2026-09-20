import { api, query } from "./client";
import type { KbEntry, KbFilters, KbListItem, KbMeta, Page, UzDraft } from "./types";

export const fetchKbMeta = () => api<KbMeta>("GET", "/kb/meta");

export const fetchKbEntries = (filters: KbFilters, page: number, pageSize: number) =>
  api<Page<KbListItem>>("GET", `/kb/entries${query({ ...filters, page, page_size: pageSize })}`);

export const fetchKbNumbers = (filters: KbFilters) =>
  api<number[]>("GET", `/kb/entries/numbers${query({ ...filters })}`);

export const fetchKbEntry = (number: number) => api<KbEntry>("GET", `/kb/entries/${number}`);

export const saveUzDraft = (number: number, draft: UzDraft) =>
  api<KbEntry>("PUT", `/kb/entries/${number}/uz`, draft);

export const approveUz = (number: number) =>
  api<KbEntry>("POST", `/kb/entries/${number}/approve-uz`);

export const approveRu = (number: number) => api<KbEntry>("POST", `/kb/entries/${number}/approve`);

export const clearReview = (number: number) =>
  api<KbEntry>("POST", `/kb/entries/${number}/clear-review`);
