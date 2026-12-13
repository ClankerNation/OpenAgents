import { SessionManager } from "../sdk/src/auth/session";
import axios from "axios";
import MockAdapter from "axios-mock-adapter";

const mock = new MockAdapter(axios);

describe("SessionManager", () => {
  const baseURL = "http://localhost";
  const manager = new SessionManager(baseURL);

  const loginResponse = {
    accessToken: "access-1",
    refreshToken: "refresh-1",
    expiresIn: 1, // 1 second for fast expiry
  };

  const refreshResponse = {
    accessToken: "access-2",
    refreshToken: "refresh-2",
    expiresIn: 10,
  };

  beforeAll(() => {
    mock.onPost("/auth/login").reply(200, loginResponse);
    mock.onPost("/auth/refresh").reply(200, refreshResponse);
  });

  test("initialise stores tokens", async () => {
    await manager.initialise("user", "pass");
    const token = await manager.getAccessToken();
    expect(token).toBe("access-1");
  });

  test("auto refreshes on expiry", async () => {
    // wait for token to expire (1s + safety window)
    await new Promise((r) => setTimeout(r, 1500));
    const token = await manager.getAccessToken();
    expect(token).toBe("access-2");
  });

  test("concurrent refreshes coalesce", async () => {
    // Force expiry again
    (manager as any).expiry = Date.now() - 1000;
    const promises = [manager.getAccessToken(), manager.getAccessToken(), manager.getAccessToken()];
    const results = await Promise.all(promises);
    // All should receive the same refreshed token and only one HTTP call should have been made.
    expect(results.every((t) => t === "access-2")).toBeTruthy();
    expect(mock.history.post.filter((p) => p.url === "/auth/refresh").length).toBe(1);
  });
});
