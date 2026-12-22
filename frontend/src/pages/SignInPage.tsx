import { type FormEvent, useEffect, useState } from "react";
import { Navigate, useLocation } from "react-router-dom";
import { ApiError, errorText } from "@/api/errors";
import type { SignInState } from "@/components/auth/RequireAuth";
import { BrandMark } from "@/components/layout/BrandMark";
import { Button } from "@/components/ui/Button";
import { PasswordField, TextField } from "@/components/ui/fields";
import { useAuth } from "@/hooks/useAuth";
import { useCountdown } from "@/hooks/useCountdown";
import { t } from "@/i18n";

const QUESTIONS = [
  t("auth.question_1"),
  t("auth.question_2"),
  t("auth.question_3"),
  t("auth.question_4"),
  t("auth.question_5"),
];

export default function SignInPage() {
  const { state } = useAuth();
  const { from, isExpired = false } = (useLocation().state ?? {}) as SignInState;

  useEffect(() => {
    document.title = `${t("auth.title")} | ${t("app.title")}`;
  }, []);

  if (state.status === "signed-in") return <Navigate to={from ?? "/"} replace />;

  return (
    <div className="min-h-viewport bg-sheet lg:grid lg:grid-cols-[minmax(0,1fr)_32rem] lg:bg-ground">
      <section className="hidden flex-col justify-between px-16 py-14 lg:flex">
        <Brand />
        <div className="max-w-xl">
          <h2 className="mb-6 text-heading font-semibold">{t("auth.questions_title")}</h2>
          <ul className="border-t border-rule">
            {QUESTIONS.map((question, index) => (
              <li key={question} className="flex items-center gap-5 border-b border-rule py-4 text-lead">
                <BrandMark count={index + 1} className="size-6 text-accent" />
                {question}
              </li>
            ))}
          </ul>
        </div>
        <p className="text-small text-ink-3">{t("app.organization")}</p>
      </section>

      <main className="px-5 pb-10 pt-[calc(var(--safe-top)+1.25rem)] lg:my-5 lg:mr-5 lg:flex lg:items-center lg:rounded-sheet lg:border lg:border-rule lg:bg-sheet lg:px-16 lg:py-10">
        <div className="mx-auto w-full max-w-sm">
          <div className="lg:hidden">
            <Brand />
          </div>
          <h1 className="mb-7 mt-[9vh] text-heading font-semibold lg:mt-0">{t("auth.title")}</h1>
          <SignInForm isExpired={isExpired} />
        </div>
      </main>
    </div>
  );
}

function Brand() {
  return (
    <div className="flex items-center gap-3">
      <BrandMark className="size-8 text-accent" />
      <p className="text-lead font-semibold">{t("app.title")}</p>
    </div>
  );
}

/** In words: "14:05 dan keyin" would read as a time of day. */
const waitText = (total: number) =>
  total < 60
    ? t("auth.wait_seconds", { seconds: total })
    : t("auth.wait_minutes", { minutes: Math.floor(total / 60), seconds: total % 60 });

function SignInForm({ isExpired }: { isExpired: boolean }) {
  const { signIn } = useAuth();
  const [missing, setMissing] = useState({ login: false, password: false });
  const [failure, setFailure] = useState<string | null>(null);
  const [isBusy, setBusy] = useState(false);
  const [secondsLeft, startCountdown] = useCountdown();
  const isBlocked = secondsLeft > 0;

  const submit = async (form: HTMLFormElement) => {
    const data = new FormData(form);
    const login = ((data.get("login") as string | null) ?? "").trim();
    const password = (data.get("password") as string | null) ?? "";
    setMissing({ login: !login, password: !password });
    setFailure(null);
    if (!login || !password) return;

    setBusy(true);
    try {
      await signIn(login, password);
    } catch (error) {
      setBusy(false);
      setFailure(errorText(error));
      const wait = error instanceof ApiError ? error.params.retry_after_seconds : undefined;
      if (typeof wait === "number") startCountdown(wait);
    }
  };

  return (
    <form
      noValidate
      className="space-y-4"
      onSubmit={(event: FormEvent<HTMLFormElement>) => {
        event.preventDefault();
        void submit(event.currentTarget);
      }}
    >
      {isExpired && !failure && (
        <p role="status" className="rounded-control bg-warn-soft px-3 py-2.5 text-warn">
          {t("auth.session_expired")}
        </p>
      )}
      {failure && (
        <p role="alert" className="rounded-control bg-danger-soft px-3 py-2.5 text-danger">
          {failure}
        </p>
      )}
      <TextField
        label={t("auth.login")}
        name="login"
        autoComplete="username"
        autoCapitalize="none"
        autoCorrect="off"
        spellCheck={false}
        enterKeyHint="next"
        error={missing.login ? t("auth.login_required") : null}
      />
      <PasswordField
        label={t("auth.password")}
        name="password"
        autoComplete="current-password"
        enterKeyHint="go"
        error={missing.password ? t("auth.password_required") : null}
      />
      <div className="pt-2">
        <Button type="submit" variant="primary" className="min-h-12 w-full" busy={isBusy} disabled={isBlocked}>
          {isBlocked ? waitText(secondsLeft) : t("auth.submit")}
        </Button>
      </div>
      <p className="text-small text-ink-3">{t("auth.forgot")}</p>
    </form>
  );
}
