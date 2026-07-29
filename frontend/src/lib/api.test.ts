import { beforeEach, describe, expect, it, vi } from "vitest";
import { clearSession, endpoints } from "./api";

const sessionPayload = {
  access_token: "test-access-token",
  expires_in: 3600,
  user: {
    id: "test-user",
    name: "유진",
    scenario_code: "young_professional",
  },
};

describe("API session bootstrap", () => {
  beforeEach(() => {
    clearSession();
    vi.restoreAllMocks();
  });

  it("shares one session request across concurrent workspace reads", async () => {
    const fetchMock = vi.fn(
      async (input: RequestInfo | URL, _init?: RequestInit) => {
        const path = String(input);
        if (path === "/api/v1/demo/session") {
          return new Response(JSON.stringify(sessionPayload), {
            status: 200,
            headers: { "Content-Type": "application/json" },
          });
        }
        return new Response(JSON.stringify({ items: [] }), {
          status: 200,
          headers: { "Content-Type": "application/json" },
        });
      },
    );
    vi.stubGlobal("fetch", fetchMock);

    await Promise.all([endpoints.replays(), endpoints.cards()]);

    const sessionCalls = fetchMock.mock.calls.filter(
      ([input]) => String(input) === "/api/v1/demo/session",
    );
    expect(sessionCalls).toHaveLength(1);

    const workspaceCalls = fetchMock.mock.calls.filter(
      ([input]) => String(input) !== "/api/v1/demo/session",
    );
    expect(workspaceCalls).toHaveLength(2);
    for (const [, options] of workspaceCalls) {
      expect(new Headers(options?.headers).get("Authorization")).toBe(
        "Bearer test-access-token",
      );
    }
  });
});
