import { api } from "./client";
import type { Me } from "./types";

export const fetchMe = () => api<Me>("GET", "/auth/me");
export const login = (username: string, password: string) =>
  api<Me>("POST", "/auth/login", { username, password });
export const logout = () => api<void>("POST", "/auth/logout");
