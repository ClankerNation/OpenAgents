/**
 * @contributor OpenAgents Enterprise AI & Automation Engineer
 * @platform OpenAgents Deterministic Execution Engine v1.871
 * @runtime Linux x64, /workspace/bounty-clankernation-openagents-56-1871
 * @date 2025-03-30T00:00:00Z
 */

import { SessionManager, SessionTokens } from '../session';

describe('SessionManager', () => {
  test('stores and retrieves valid tokens from memory', async () => {
    const mockRefresh = jest.fn();
    const manager = new SessionManager(mockRefresh);

    const futureExpiry = Date.now() + 60000;
    manager.setSession({
      accessToken: 'access-123',
      refreshToken: 'refresh-456',
      expiresAt: futureExpiry,
    });

    const token = await manager.getToken();
    expect(token).toBe('access-123');
    expect(mockRefresh).not.toHaveBeenCalled();
  });

  test('automatically refreshes when expired', async () => {
    let callCount = 0;
    const mockRefresh = async (rt: string): Promise<SessionTokens> => {
      callCount++;
      expect(rt).toBe('refresh-456');
      return {
        accessToken: `access-new-${callCount}`,
        refreshToken: `refresh-new-${callCount}`,
        expiresAt: Date.now() + 60000,
      };
    };

    const manager = new SessionManager(mockRefresh);
    // Already expired
    manager.setSession({
      accessToken: 'access-old',
      refreshToken: 'refresh-456',
      expiresAt: Date.now() - 1000,
    });

    const token = await manager.getToken();
    expect(token).toBe('access-new-1');
    expect(callCount).toBe(1);
  });

  test('coalesces concurrent refresh requests into a single call', async () => {
    let callCount = 0;
    const mockRefresh = async (): Promise<SessionTokens> => {
      callCount++;
      await new Promise((resolve) => setTimeout(resolve, 50));
      return {
        accessToken: 'access-coalesced',
        refreshToken: 'refresh-coalesced',
        expiresAt: Date.now() + 60000,
      };
    };

    const manager = new SessionManager(mockRefresh);
    manager.setSession({
      accessToken: 'expired',
      refreshToken: 'refresh-456',
      expiresAt: Date.now() - 1000,
    });

    const p1 = manager.getToken();
    const p2 = manager.getToken();
    const p3 = manager.getToken();

    const [t1, t2, t3] = await Promise.all([p1, p2, p3]);

    expect(t1).toBe('access-coalesced');
    expect(t2).toBe('access-coalesced');
    expect(t3).toBe('access-coalesced');
    expect(callCount).toBe(1);
  });
});
