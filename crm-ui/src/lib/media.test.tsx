import { act, render, screen } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import { NARROW, PHONE, useMediaQuery } from "./media";

function Probe({ query }: { query: string }) {
  return <span data-testid="probe">{useMediaQuery(query) ? "match" : "no"}</span>;
}

/** A matchMedia whose width can change later, like a phone turned sideways. */
function resizableScreen(initial: number) {
  let width = initial;
  const listeners = new Set<() => void>();
  vi.stubGlobal("matchMedia", (query: string) => {
    const max = Number(/max-width:\s*([\d.]+)px/.exec(query)?.[1] ?? Infinity);
    return {
      get matches() {
        return width <= max;
      },
      media: query,
      addEventListener: (_: string, fn: () => void) => listeners.add(fn),
      removeEventListener: (_: string, fn: () => void) => listeners.delete(fn),
    } as unknown as MediaQueryList;
  });
  return {
    resize(next: number) {
      width = next;
      listeners.forEach((fn) => fn());
    },
    listeners,
  };
}

describe("useMediaQuery", () => {
  afterEach(() => vi.unstubAllGlobals());

  it("renders the desktop markup when the browser has no matchMedia", () => {
    vi.stubGlobal("matchMedia", undefined);
    render(<Probe query={PHONE} />);
    expect(screen.getByTestId("probe")).toHaveTextContent("no");
  });

  it("follows the breakpoints: 639px is a phone, 640px is not; 767px is narrow", () => {
    const screenSize = resizableScreen(639);
    render(
      <>
        <Probe query={PHONE} />
        <Probe query={NARROW} />
      </>,
    );
    const [phone, narrow] = screen.getAllByTestId("probe");
    expect(phone).toHaveTextContent("match");
    act(() => screenSize.resize(640));
    expect(phone).toHaveTextContent("no");
    expect(narrow).toHaveTextContent("match");
    act(() => screenSize.resize(768));
    expect(narrow).toHaveTextContent("no");
  });

  it("stops listening once the component is gone", () => {
    const screenSize = resizableScreen(390);
    const { unmount } = render(<Probe query={PHONE} />);
    expect(screenSize.listeners.size).toBe(1);
    unmount();
    expect(screenSize.listeners.size).toBe(0);
  });
});
