import { API_BASE, api, query } from "./client";
import type { CallDetail, CallFilters, CallListItem, Page } from "./types";

export const fetchCalls = (filters: CallFilters, page: number, pageSize: number) =>
  api<Page<CallListItem>>("GET", `/calls${query({ ...filters, page, page_size: pageSize })}`);

export const fetchCall = (id: number) => api<CallDetail>("GET", `/calls/${id}`);

/** The <audio> element streams straight from the API (session cookie, HTTP ranges). */
export const recordingUrl = (id: number) => `${API_BASE}/calls/${id}/recording`;
