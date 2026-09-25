import { screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { renderWithLocale } from "#src/test/render";
import { CallbackBlock } from "./CallbackBlock";

const api = vi.hoisted(() => ({ requestCallback: vi.fn() }));
vi.mock("#src/lib/api", async (importOriginal) => ({ ...(await importOriginal<typeof import("#src/lib/api")>()), ...api }));
const attribution = vi.hoisted(() => ({ track: vi.fn(), trackBeacon: vi.fn() }));
vi.mock("#src/lib/attribution", async (importOriginal) => ({ ...(await importOriginal<typeof import("#src/lib/attribution")>()), ...attribution }));

describe("CallbackBlock", () => {
  beforeEach(() => {
    api.requestCallback.mockReset().mockResolvedValue({ ok: true });
    attribution.track.mockReset();
    window.localStorage.clear();
    window.sessionStorage.clear();
  });

  async function fillAndSend() {
    const user = userEvent.setup();
    renderWithLocale(<CallbackBlock locale="ru" />, "ru");
    await user.type(screen.getByLabelText("Ваше имя"), "Malika");
    await user.type(screen.getByLabelText("Ваш телефон"), "901234567");
    await user.click(screen.getByRole("checkbox"));
    await user.click(screen.getByRole("button", { name: "Перезвоните мне" }));
  }

  it("sends the request with the session attribution and thanks the visitor", async () => {
    await fillAndSend();
    await screen.findByTestId("callback-thanks");
    expect(api.requestCallback).toHaveBeenCalledTimes(1);
    const body = api.requestCallback.mock.calls[0]?.[0] as Record<string, string>;
    expect(body).toMatchObject({ name: "Malika", phone: "+998901234567", website: "", lang: "ru" });
    // the session id links the request to a test finished in the same visit (server side)
    expect(body.session_id).toBeTruthy();
  });

  it("leaves callback_requested to the server, which records it with the lead", async () => {
    await fillAndSend();
    await screen.findByTestId("callback-thanks");
    expect(attribution.track).not.toHaveBeenCalled();
  });

  it("shows the error and keeps the form when the request fails", async () => {
    api.requestCallback.mockRejectedValueOnce(new Error("down"));
    await fillAndSend();
    expect(await screen.findByText("Не удалось отправить. Проверьте связь и попробуйте ещё раз.")).toBeInTheDocument();
    expect(screen.queryByTestId("callback-thanks")).toBeNull();
  });
});
