/**
 * Tests for SessionManager token hardening (issue #56):
 *  - no localStorage usage at all
 *  - expired tokens refresh automatically
 *  - concurrent refreshes are coalesced into one request
 *  - refresh rotates both access and refresh tokens
 *
 * The SDK is authored in TypeScript without its own build step, so these tests
 * transpile the sources on the fly through a `require` hook (dev-only).
 */
const fs = require("fs");
const { expect } = require("chai");
const ts = require("typescript");

require.extensions[".ts"] = function (mod, filename) {
  const output = ts.transpileModule(fs.readFileSync(filename, "utf8"), {
    compilerOptions: { module: ts.ModuleKind.CommonJS, target: ts.ScriptTarget.ES2022 },
    fileName: filename,
  }).outputText;
  mod._compile(output, filename);
};

const { SessionManager } = require("../sdk/src/auth/session.ts");

const BASE_URL = "https://api.example.test";
const WALLET_ADDRESS = "0xabc0000000000000000000000000000000000001";
const NOW_MS = 1_800_000_000_000;
const NOW_S = Math.floor(NOW_MS / 1000);

const realDateNow = Date.now;

function makeToken(seq, ttlSeconds = 3600) {
  return {
    token: `access-${seq}`,
    expiresAt: NOW_S + ttlSeconds,
    refreshToken: `refresh-${seq}`,
    walletAddress: WALLET_ADDRESS,
  };
}

/** Fake wallet whose `sendTransaction` is a no-op. */
function makeWallet() {
  return {
    address: WALLET_ADDRESS,
    sendTransaction: async () => "0xsigned",
  };
}

/**
 * Installs a fetch stub. `/auth/login` and `/auth/refresh` both mint
 * incrementing tokens; every call is recorded for assertions.
 */
function installFetch({ refreshStatus = 200 } = {}) {
  const calls = { login: 0, refresh: 0, refreshBodies: [] };
  let seq = 0;

  globalThis.fetch = async (url, init = {}) => {
    if (url.endsWith("/auth/login")) {
      calls.login += 1;
      seq += 1;
      return { ok: true, status: 200, json: async () => makeToken(seq) };
    }
    if (url.endsWith("/auth/refresh")) {
      calls.refresh += 1;
      calls.refreshBodies.push(JSON.parse(init.body));
      if (refreshStatus !== 200) {
        return { ok: false, status: refreshStatus, json: async () => ({}) };
      }
      seq += 1;
      return { ok: true, status: 200, json: async () => makeToken(seq) };
    }
    throw new Error(`Unexpected fetch: ${url}`);
  };

  return calls;
}

let localStorageHits;

beforeEach(function () {
  Date.now = () => NOW_MS;
  localStorageHits = { get: 0, set: 0, remove: 0, clear: 0 };
  globalThis.window = {
    localStorage: {
      getItem: () => { localStorageHits.get += 1; return null; },
      setItem: () => { localStorageHits.set += 1; },
      removeItem: () => { localStorageHits.remove += 1; },
      clear: () => { localStorageHits.clear += 1; },
    },
  };
});

afterEach(function () {
  Date.now = realDateNow;
  delete globalThis.fetch;
  delete globalThis.window;
});

function manager(options = {}) {
  return new SessionManager({ wallet: makeWallet(), apiBaseUrl: BASE_URL, ...options });
}

describe("SessionManager token hardening", function () {
  it("authenticates on first use and never touches localStorage", async function () {
    const calls = installFetch();
    const managerInstance = manager();

    expect(await managerInstance.getToken()).to.equal("access-1");

    expect(calls.login).to.equal(1);
    expect(calls.refresh).to.equal(0);
    expect(localStorageHits).to.deep.equal({ get: 0, set: 0, remove: 0, clear: 0 });
    expect(managerInstance.isAuthenticated()).to.equal(true);
  });

  it("returns the cached token while it is still valid", async function () {
    const calls = installFetch();
    const managerInstance = manager();

    await managerInstance.authenticate();
    expect(await managerInstance.getToken()).to.equal("access-1");
    expect(await managerInstance.getToken()).to.equal("access-1");

    expect(calls.login).to.equal(1);
    expect(calls.refresh).to.equal(0);
  });

  it("refreshes automatically once the token has expired", async function () {
    const calls = installFetch();
    const managerInstance = manager();

    await managerInstance.getToken();
    Date.now = () => NOW_MS + 2 * 3600 * 1000; // two hours later

    expect(await managerInstance.getToken()).to.equal("access-2");
    expect(calls.refresh).to.equal(1);
    expect(calls.login).to.equal(1);
  });

  it("refreshes slightly before expiry (skew window)", async function () {
    const calls = installFetch();
    const managerInstance = manager();

    await managerInstance.getToken();
    Date.now = () => NOW_MS + 3600 * 1000 - 5_000; // 5s before expiry, inside the 30s skew

    expect(await managerInstance.getToken()).to.equal("access-2");
    expect(calls.refresh).to.equal(1);
  });

  it("coalesces concurrent refreshes into a single request", async function () {
    const calls = installFetch();
    const managerInstance = manager();

    await managerInstance.getToken();
    Date.now = () => NOW_MS + 2 * 3600 * 1000;

    const tokens = await Promise.all(
      Array.from({ length: 5 }, () => managerInstance.getToken())
    );

    expect(calls.refresh).to.equal(1);
    expect(tokens).to.deep.equal(Array(5).fill("access-2"));
  });

  it("rotates the refresh token after a refresh", async function () {
    const calls = installFetch();
    const managerInstance = manager();

    await managerInstance.getToken();
    Date.now = () => NOW_MS + 2 * 3600 * 1000;

    await managerInstance.getToken(); // refresh #1 -> refresh-2
    Date.now = () => NOW_MS + 4 * 3600 * 1000;
    await managerInstance.getToken(); // refresh #2 must use refresh-2

    expect(calls.refresh).to.equal(2);
    expect(calls.refreshBodies).to.deep.equal([
      { refreshToken: "refresh-1" },
      { refreshToken: "refresh-2" },
    ]);
  });

  it("falls back to a fresh login when the refresh token is rejected", async function () {
    const calls = installFetch({ refreshStatus: 401 });
    const managerInstance = manager();

    await managerInstance.getToken();
    Date.now = () => NOW_MS + 2 * 3600 * 1000;

    expect(await managerInstance.getToken()).to.equal("access-2");
    expect(calls.refresh).to.equal(1);
    expect(calls.login).to.equal(2);
  });

  it("throws on an expired token when autoRefresh is disabled", async function () {
    installFetch();
    const managerInstance = manager({ autoRefresh: false });

    await managerInstance.getToken();
    Date.now = () => NOW_MS + 2 * 3600 * 1000;

    let error;
    try {
      await managerInstance.getToken();
    } catch (err) {
      error = err;
    }
    expect(error).to.be.an("error");
    expect(error.message).to.match(/expired/i);
  });

  it("re-authenticates after logout", async function () {
    const calls = installFetch();
    const managerInstance = manager();

    await managerInstance.getToken();
    managerInstance.logout();
    expect(managerInstance.isAuthenticated()).to.equal(false);

    expect(await managerInstance.getToken()).to.equal("access-2");
    expect(calls.login).to.equal(2);
  });
});
