import "@testing-library/jest-dom/vitest";
import { cleanup } from "@testing-library/react";
import { MotionGlobalConfig } from "motion/react";
import { afterEach } from "vitest";

// Motion animations complete instantly in jsdom, so exit/enter transitions never keep a
// test waiting; the components' motion props are still exercised.
MotionGlobalConfig.skipAnimations = true;

afterEach(() => cleanup());
