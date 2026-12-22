import { type FormEvent, useState } from "react";
import { changePassword } from "@/api/auth";
import { errorText } from "@/api/errors";
import { Button } from "@/components/ui/Button";
import { Dialog } from "@/components/ui/Dialog";
import { PasswordField } from "@/components/ui/fields";
import { t } from "@/i18n";
import { showToast } from "@/lib/toast";

type FieldName = "current" | "next" | "repeat";

/** Only what the browser can know is checked here; the rules for a good password live on the server. */
function findMistakes(values: Record<FieldName, string>): Partial<Record<FieldName, string>> {
  return {
    ...(!values.current && { current: t("password.current_required") }),
    ...(!values.next && { next: t("password.new_required") }),
    ...(values.next !== values.repeat && { repeat: t("password.mismatch") }),
  };
}

const FORM_ID = "change-password";

export function ChangePasswordDialog({ open, onClose }: { open: boolean; onClose: () => void }) {
  const [isBusy, setBusy] = useState(false);
  return (
    <Dialog
      open={open}
      onClose={onClose}
      title={t("profile.change_password")}
      footer={
        <>
          <Button className="flex-1" onClick={onClose}>
            {t("action.cancel")}
          </Button>
          <Button type="submit" form={FORM_ID} variant="primary" className="flex-1" busy={isBusy}>
            {t("password.save")}
          </Button>
        </>
      }
    >
      <PasswordForm onBusy={setBusy} onDone={onClose} />
    </Dialog>
  );
}

function PasswordForm({ onBusy, onDone }: { onBusy: (busy: boolean) => void; onDone: () => void }) {
  const [mistakes, setMistakes] = useState<Partial<Record<FieldName, string>>>({});
  const [failure, setFailure] = useState<unknown>(null);

  const submit = async (form: HTMLFormElement) => {
    const data = new FormData(form);
    const text = (name: FieldName) => (data.get(name) as string | null) ?? "";
    const values = { current: text("current"), next: text("next"), repeat: text("repeat") };
    const found = findMistakes(values);
    setMistakes(found);
    setFailure(null);
    if (Object.keys(found).length > 0) return;

    onBusy(true);
    try {
      await changePassword(values.current, values.next);
      showToast(t("password.saved"));
      onDone();
    } catch (error) {
      setFailure(error);
    } finally {
      onBusy(false);
    }
  };

  return (
    <form
      id={FORM_ID}
      noValidate
      className="space-y-4 px-4 py-4 sm:px-5"
      onSubmit={(event: FormEvent<HTMLFormElement>) => {
        event.preventDefault();
        void submit(event.currentTarget);
      }}
    >
      {failure !== null && (
        <p role="alert" className="rounded-control bg-danger-soft px-3 py-2.5 text-danger">
          {errorText(failure)}
        </p>
      )}
      <PasswordField
        label={t("password.current")}
        name="current"
        autoComplete="current-password"
        error={mistakes.current}
        data-autofocus
      />
      <PasswordField label={t("password.new")} name="next" autoComplete="new-password" error={mistakes.next} />
      <PasswordField label={t("password.repeat")} name="repeat" autoComplete="new-password" error={mistakes.repeat} />
    </form>
  );
}
