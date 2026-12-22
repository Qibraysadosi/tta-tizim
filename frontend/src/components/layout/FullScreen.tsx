import type { ReactNode } from "react";

/** A message on an otherwise empty screen, outside the frame of the panel. */
export function FullScreen({ children }: { children: ReactNode }) {
  return <main className="flex min-h-viewport items-center justify-center px-5">{children}</main>;
}
