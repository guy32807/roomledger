import { go, refresh } from "../router";

export class Redirect extends Error {
  constructor(readonly to: string) {
    super(`Redirect to ${to}`);
  }
}

export function redirect(to: string): never {
  throw new Redirect(to);
}

const router = { refresh, push: go };
export const useRouter = () => router;
