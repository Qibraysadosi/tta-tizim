import { useState } from "react";
import { t } from "@/i18n";
import { Button } from "./Button";

interface CopyButtonProps {
  text: string;
  label: string;
  onCopied?: () => void;
}

/** Copies a text that is shown only once, such as a new password; says when it worked. */
export function CopyButton({ text, label, onCopied }: CopyButtonProps) {
  const [isCopied, setCopied] = useState(false);
  const copy = () => {
    // Without https, or when the browser refuses, there is no clipboard: the text beside the button can be selected.
    const clipboard = navigator.clipboard as Clipboard | undefined;
    clipboard?.writeText(text).then(
      () => {
        setCopied(true);
        onCopied?.();
      },
      () => setCopied(false),
    );
  };
  return (
    <Button icon={isCopied ? "check" : undefined} onClick={copy} aria-live="polite">
      {isCopied ? t("action.copied") : label}
    </Button>
  );
}
