import { beforeEach, describe, expect, it, vi } from "vitest";
import { clearSession, endpoints } from "./api";

const sessionPayload = {
  access_token: "test-access-token",
  token_type: "bearer",
  expires_at: "2026-07-31T12:00:00Z",
  dataset_version: "2026-07-31.3",
  user: {
    id: "test-user",
    name: "유진",
    scenario_code: "young_professional",
    synthetic_dataset_version: "2026-07-31.3",
    synthetic_bootstrap_complete: true,
  },
  first_replay_id: "test-replay",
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

  it("replaces an older synthetic dataset session before loading workspace data", async () => {
    window.localStorage.setItem("kbreturn.demo.token", "stale-token");
    window.localStorage.setItem("kbreturn.demo.dataset-version", "2026-07-29.1");
    const fetchMock = vi.fn(
      async (input: RequestInfo | URL, _init?: RequestInit) => {
        if (String(input) === "/api/v1/demo/session") {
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

    await endpoints.cards();

    expect(
      fetchMock.mock.calls.filter(
        ([input]) => String(input) === "/api/v1/demo/session",
      ),
    ).toHaveLength(1);
    expect(window.localStorage.getItem("kbreturn.demo.token")).toBe(
      "test-access-token",
    );
  });
});
