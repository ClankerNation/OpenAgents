// @contributor SecureAgent
// @platform # Instructions
// @runtime Linux x86_64 /workspace/bounty-clankernation-openagents-56-157
// @date 2026-12-13T12:00:00Z

import { SessionManager, TokenResponse } from '../src/auth/session';

// Mock fetch globally
global.fetch = jest.fn();

function mockRefreshResponse(newTokens: TokenResponse) {
  (global.fetch as jest.Mock).mockResolvedValueOnce({
    ok: true,
    json: async () => newTokens,
  });
}

describe('SessionManager', () => {
  const refreshEndpoint = 'https://api.example.com/refresh';
  const initialTokens: TokenResponse = {
    accessToken: 'access-1',
    refreshToken: 'refresh-1',
    expiresIn: 1, // 1 second for quick expiry
  };

  it('returns access token when not expired', async () => {
    const sm = new SessionManager(refreshEndpoint);
    sm.initialise(initialTokens);
    const token = await sm.getAccessToken();
    expect(token).toBe('access-1');
  });

  it('auto‑refreshes when token is expired and coalesces concurrent calls', async () => {
    const sm = new SessionManager(refreshEndpoint);
    sm.initialise(initialTokens);
    // Wait for token to expire
    await new Promise((r) => setTimeout(r, 1100));

    const refreshedTokens: TokenResponse = {
      accessToken: 'access-2',
      refreshToken: 'refresh-2',
      expiresIn: 60,
    };
    mockRefreshResponse(refreshedTokens);

    // Trigger two concurrent getAccessToken calls
    const [t1, t2] = await Promise.all([sm.getAccessToken(), sm.getAccessToken()]);
    expect(t1).toBe('access-2');
    expect(t2).toBe('access-2');
    // Ensure fetch was called only once
    expect((global.fetch as jest.Mock).mock.calls.length).toBe(1);
  });

  it('throws if refresh fails', async () => {
    const sm = new SessionManager(refreshEndpoint);
    sm.initialise(initialTokens);
    await new Promise((r) => setTimeout(r, 1100));
    (global.fetch as jest.Mock).mockResolvedValueOnce({ ok: false, status: 401 });
    await expect(sm.getAccessToken()).rejects.toThrow('Refresh failed');
  });
});
