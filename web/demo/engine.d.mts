export type Answer = { status: number; text: string; cookie: string | null };
export function createEngine(parts: { python: unknown; files: Record<string, string>; packages?: string[] }): Promise<{
  demo: { begin(): Promise<void> };
  ask(method: string, address: string, body?: string, session?: string, tell?: (piece: string) => void, number?: number): Promise<Answer>;
  leave(number: number): void;
}>;
