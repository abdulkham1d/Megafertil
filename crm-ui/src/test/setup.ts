import "@testing-library/jest-dom/vitest";
import { cleanup } from "@testing-library/react";
import { afterEach } from "vitest";
import "../i18n";

// vitest runs without globals, so Testing Library cannot register its own cleanup
afterEach(() => cleanup());
