/** Short messages about a finished action. `showToast` can be called from anywhere, `<Toaster>` draws them. */

export interface Toast {
  id: number;
  tone: "success" | "error";
  text: string;
}

/** An error has to be read and understood, a success only noticed. */
const LIFETIME = { success: 4_000, error: 9_000 };

let toasts: readonly Toast[] = [];
let nextId = 1;
const listeners = new Set<() => void>();

function publish(next: readonly Toast[]): void {
  toasts = next;
  for (const listener of listeners) listener();
}

export function dismissToast(id: number): void {
  publish(toasts.filter((toast) => toast.id !== id));
}

export function showToast(text: string, tone: Toast["tone"] = "success"): void {
  const id = nextId++;
  publish([...toasts, { id, tone, text }]);
  setTimeout(() => dismissToast(id), LIFETIME[tone]);
}

export function getToasts(): readonly Toast[] {
  return toasts;
}

export function subscribeToasts(listener: () => void): () => void {
  listeners.add(listener);
  return () => listeners.delete(listener);
}
