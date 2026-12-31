/**
 * @contributor OpenAgents Enterprise AI & Automation Engineer
 * @platform OpenAgents Deterministic Execution Engine v1.871
 * @runtime Linux x64, /workspace/bounty-clankernation-openagents-56-1871
 * @date 2025-03-30T00:00:00Z
 */

export interface SessionTokens {
  accessToken: string;
  refreshToken: string;
  expiresAt: number; // Unix timestamp in milliseconds
}

export class SessionManager {
  private accessToken: string | null = null;
  private refreshToken: string | null = null;
  private expiresAt: number = 0;
  private refreshPromise: Promise<string> | null = null;
  private refreshFn: (refreshToken: string) => Promise<SessionTokens>;
  private skewMs: number;

  constructor(
    refreshFn: (refreshToken: string) => Promise<SessionTokens>,
    skewMs: number = 30000 // 30 second skew buffer
  ) {
    this.refreshFn = refreshFn;
    this.skewMs = skewMs;
  }

  public setSession(tokens: SessionTokens): void {
    this.accessToken = tokens.accessToken;
    this.refreshToken = tokens.refreshToken;
    this.expiresAt = tokens.expiresAt;
    this.refreshPromise = null;
  }

  public clearSession(): void {
    this.accessToken = null;
    this.refreshToken = null;
    this.expiresAt = 0;
    this.refreshPromise = null;
  }

  public isExpired(): boolean {
    if (!this.expiresAt) return true;
    return Date.now() >= this.expiresAt - this.skewMs;
  }

  public async getToken(): Promise<string> {
    if (this.accessToken && !this.isExpired()) {
      return this.accessToken;
    }

    if (this.refreshPromise) {
      return this.refreshPromise;
    }

    if (!this.refreshToken) {
      throw new Error("No refresh token available and session is expired");
    }

    this.refreshPromise = (async () => {
      try {
        const newTokens = await this.refreshFn(this.refreshToken!);
        this.setSession(newTokens);
        return this.accessToken!;
      } finally {
        this.refreshPromise = null;
      }
    })();

    return this.refreshPromise;
  }
}
