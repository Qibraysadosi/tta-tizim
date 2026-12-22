import type { ReactNode } from "react";
import { Page } from "@/components/layout/Page";
import { RecalculationNotice } from "./RecalculationNotice";

interface SettingsFrameProps {
  title: string;
  /** One or two sentences: what is set here and what happens then. */
  intro?: string;
  children: ReactNode;
}

/** Frame of a sub-page of «Sozlamalar»: the way back, whether the figures follow already, and what the page is about. */
export function SettingsFrame({ title, intro, children }: SettingsFrameProps) {
  return (
    <Page title={title} backTo="/sozlamalar">
      <RecalculationNotice />
      {intro && <p className="max-w-prose px-4 pt-1 text-ink-2 lg:px-0 lg:pt-0">{intro}</p>}
      {children}
    </Page>
  );
}
