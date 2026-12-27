/**
 * Every request of the app goes through this one function.
 * The online demo replaces this file with src/demo/backend.demo.ts.
 */
export const isDemo = false;

export function send(path: string, init?: RequestInit): Promise<Response> {
  return fetch(path, init);
}
