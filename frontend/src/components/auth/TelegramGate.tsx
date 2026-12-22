import { useRef, useState } from "react";
import { Link, useLocation } from "react-router-dom";
import { type ApiError, errorText } from "@/api/errors";
import { BrandMark } from "@/components/layout/BrandMark";
import { FullScreen } from "@/components/layout/FullScreen";
import { Button } from "@/components/ui/Button";
import { buttonClass } from "@/components/ui/button-class";
import { hasMessage, t } from "@/i18n";
import { postEvent } from "@/lib/telegram-bridge";
import type { SignInState } from "./RequireAuth";

interface TelegramGateProps {
  /** Why the user of Telegram has no session: a refusal of the server, or `telegram_left` after "Chiqish". */
  error: ApiError;
  onRetry: () => void;
}

/** Only a new launch brings new data: the old has expired, or did not say who the user is. */
const NEEDS_NEW_LAUNCH = ["telegram_data_expired", "telegram_data_missing"];

/** Asking again does not help, the administrator has to change something on the server first. */
const NEEDS_ADMINISTRATOR = ["telegram_data_invalid", "telegram_not_configured"];

/**
 * Stands before the panel when Telegram has opened it and nobody is signed in: says why, what to do about it, and
 * always offers the ordinary sign-in.
 */
export function TelegramGate({ error, onRetry }: TelegramGateProps) {
  const { pathname, search } = useLocation();
  const { code, params } = error;
  const title = `telegram.title.${code}`;
  const wayBack: SignInState = { from: pathname + search };
  const isPasswordFirst = NEEDS_ADMINISTRATOR.includes(code);

  return (
    <FullScreen>
      <div className="w-full max-w-sm py-8">
        <BrandMark className="mb-6 size-8 text-accent" />
        <h1 className="mb-2 text-title font-semibold">{t(hasMessage(title) ? title : "telegram.title.other")}</h1>
        <p className="text-ink-2">{errorText(error)}</p>
        {typeof params.telegram_id === "number" && <TelegramId id={params.telegram_id} />}
        <div className="mt-7 flex flex-col gap-2.5">
          {NEEDS_NEW_LAUNCH.includes(code) ? (
            <Button variant="primary" onClick={() => postEvent("web_app_close")}>
              {t("telegram.close")}
            </Button>
          ) : (
            !isPasswordFirst && (
              <Button variant="primary" onClick={onRetry}>
                {t(code === "telegram_left" ? "telegram.sign_in" : "telegram.check_again")}
              </Button>
            )
          )}
          <Link to="/kirish" state={wayBack} className={buttonClass(isPasswordFirst ? "primary" : "secondary")}>
            {t("telegram.with_password")}
          </Link>
        </div>
      </div>
    </FullScreen>
  );
}

/** What the administrator types into the account. Written without spaces, unlike all other numbers of the panel. */
function TelegramId({ id }: { id: number }) {
  const number = useRef<HTMLSpanElement>(null);
  const [isCopied, setCopied] = useState(false);
  return (
    <div className="mt-5 flex items-center gap-3 rounded-control border border-rule bg-sheet py-2.5 pl-3.5 pr-2.5">
      <p className="min-w-0 flex-1">
        <span className="block text-small text-ink-3">{t("telegram.id")}</span>
        <span ref={number} className="select-all text-lead font-semibold">
          {String(id)}
        </span>
      </p>
      <Button
        icon={isCopied ? "check" : undefined}
        aria-live="polite"
        onClick={() => {
          if (number.current) void copyFrom(number.current).then(setCopied);
        }}
      >
        {t(isCopied ? "action.copied" : "telegram.copy")}
      </Button>
    </div>
  );
}

/**
 * Copies the text of an element. The frame of Telegram Web may close the clipboard to the page. What is selected can be
 * copied there all the same, and if that fails too, the user sees it selected.
 */
async function copyFrom(element: HTMLElement): Promise<boolean> {
  try {
    await navigator.clipboard.writeText(element.textContent);
    return true;
  } catch {
    window.getSelection()?.selectAllChildren(element);
    // eslint-disable-next-line @typescript-eslint/no-deprecated -- there is no other way without the clipboard
    return document.execCommand("copy");
  }
}
