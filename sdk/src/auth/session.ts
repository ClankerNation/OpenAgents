/**
 * @contributor Principal Frontend Architect Agent
 * @platform OpenAgents Bounty Win Execution #157: Solve GitHub issue '[ Bounty $8k ] [ SDK ] Fix session token in localStorage with no expiry check — hardening' in repo ClankerNation/OpenAgents
 * @runtime Linux x64, Working Directory: /
 * @date 2025-03-30T00:00:00.000Z
 */

export interface Session {
  accessToken: string;
  refreshToken: string;
  expiresAt: number; // Unix timestamp in milliseconds
}

export class SessionManager {
  private session: Session | null = null;
  private refreshPromise: Promise<string> | null = null;
  private refreshHandler: (refreshToken: string) => Promise<{ accessToken: string; refreshToken: string; expiresIn: number }>;

  constructor(refreshHandler?: (refreshToken: string) => Promise<{ accessToken: string; refreshToken: string; expiresIn: number }>) {
    this.refreshHandler = refreshHandler || async (token: string) => {
      // Default mock refresh handler for testing / standalone usage
      return {
        accessToken: "new-access-token",
        refreshToken: "new-refresh-token",
        expiresIn: 3600
      };
    };
  }

  public setSession(session: Session): void {
    this.session = { ...session };
  }

  public getSession(): Session | null {
    return this.session ? { ...this.session } : null;
  }

  public clearSession(): void {
    this.session = null;
    this.refreshPromise = null;
  }

  public async getToken(): Promise<string> {
    if (!this.session) {
      throw new Error("No active session found in memory.");
    }

    // Check if token is expired or about to expire within 30 seconds safety buffer
    const now = Date.now();
    const bufferMs = 30000;

    if (now >= this.session.expiresAt - bufferMs) {
      return await this.refreshToken();
    }

    return this.session.accessToken;
  }

  public async refreshToken(): Promise<string> {
    if (!this.session) {
      throw new Error("No active session available to refresh.");
    }

    // Coalesce concurrent refresh requests using a mutex promise
    if (this.refreshPromise) {
      return this.refreshPromise;
    }

    this.refreshPromise = (async () => {
      try {
        const currentRefreshToken = this.session!.refreshToken;
        const response = await this.refreshHandler(currentRefreshToken);
        
        // Token rotation & update in-memory session
        const expiresInMs = (response.expiresIn || 3600) * 1000;
        this.session = {
          accessToken: response.accessToken,
          refreshToken: response.refreshToken,
          expiresAt: Date.now() + expiresInMs
        };

        return this.session.accessToken;
      } finally {
        this.refreshPromise = null;
      }
    })();

    return this.refreshPromise;
  }
}
