import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { captureAttribution, flushOnPageHide, sessionId, track, trackBeacon } from "./attribution";

function location(search: string, pathname = "/test"): Location {
  return { search, pathname } as Location;
}

describe("attribution", () => {
  beforeEach(() => {
    window.localStorage.clear();
    window.sessionStorage.clear();
    vi.useFakeTimers();
  });
  afterEach(() => {
    vi.useRealTimers();
    vi.restoreAllMocks();
  });

  it("keeps one session id per browser", () => {
    const first = sessionId();
    expect(first).not.toBe("");
    expect(sessionId()).toBe(first);
  });

  it("captures utm + landing path once and reuses the first touch", () => {
    const a = captureAttribution(location("?utm_source=tg&utm_campaign=sept&ref=blog"), "https://t.me/x");
    expect(a).toMatchObject({ utm_source: "tg", utm_campaign: "sept", landing_path: "/test", referrer: "https://t.me/x" });
    const b = captureAttribution(location("?utm_source=other", "/megafertil"), "");
    expect(b.utm_source).toBe("tg");
    expect(b.landing_path).toBe("/test");
    expect(b.session_id).toBe(a.session_id);
  });

  it("uses ref= as the source when no utm_source is given", () => {
    expect(captureAttribution(location("?ref=partner"), "").utm_source).toBe("partner");
  });

  it("batches events and posts them after a short delay", async () => {
    const fetchMock = vi.spyOn(globalThis, "fetch").mockResolvedValue(new Response(null, { status: 204 }));
    track("page_view", "uz", "/");
    track("test_started", "uz", "/test");
    expect(fetchMock).not.toHaveBeenCalled();
    await vi.advanceTimersByTimeAsync(900);
    expect(fetchMock).toHaveBeenCalledTimes(1);
    const [url, init] = fetchMock.mock.calls[0] as [string, RequestInit];
    expect(url).toBe("/api/public/events");
    const body = JSON.parse(String(init.body)) as { events: { event: string }[]; session_id: string };
    expect(body.events.map((e) => e.event)).toEqual(["page_view", "test_started"]);
    expect(body.session_id).toBe(sessionId());
  });

  it("strips the language prefix from the default path", async () => {
    const fetchMock = vi.spyOn(globalThis, "fetch").mockResolvedValue(new Response(null, { status: 204 }));
    window.history.pushState({}, "", "/ru/megafertil");
    track("viewed_product", "ru");
    await vi.advanceTimersByTimeAsync(900);
    const [, init] = fetchMock.mock.calls[0] as [string, RequestInit];
    const body = JSON.parse(String(init.body)) as { events: { path: string }[] };
    expect(body.events[0]?.path).toBe("/megafertil");
    window.history.pushState({}, "", "/");
  });

  it("beacons the queue on pagehide and on trackBeacon", () => {
    const sendBeacon = vi.fn(() => true);
    Object.defineProperty(navigator, "sendBeacon", { value: sendBeacon, configurable: true });
    const stop = flushOnPageHide();
    track("viewed_product", "ru", "/ru/megafertil");
    window.dispatchEvent(new Event("pagehide"));
    expect(sendBeacon).toHaveBeenCalledTimes(1);
    trackBeacon("test_abandoned", "ru");
    expect(sendBeacon).toHaveBeenCalledTimes(2);
    stop();
    window.dispatchEvent(new Event("pagehide"));
    expect(sendBeacon).toHaveBeenCalledTimes(2); // nothing queued, listener removed
  });
});
