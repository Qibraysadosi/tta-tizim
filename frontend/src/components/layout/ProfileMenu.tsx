import { useState } from "react";
import { Dialog } from "@/components/ui/Dialog";
import { Icon, type IconName } from "@/components/ui/icons";
import { Popover } from "@/components/ui/Popover";
import { Segmented } from "@/components/ui/Segmented";
import { useAuth, useUser } from "@/hooks/useAuth";
import { useTheme } from "@/hooks/useTheme";
import { t } from "@/i18n";
import { cx } from "@/lib/cx";
import { ChangePasswordDialog } from "./ChangePasswordDialog";

/** "Karimova Nilufar Anvar qizi" -> "KN" */
const initials = (name: string) =>
  name
    .split(/\s+/)
    .slice(0, 2)
    .map((word) => word.charAt(0).toUpperCase())
    .join("");

function Avatar({ name }: { name: string }) {
  return (
    <span
      aria-hidden="true"
      className="flex size-8 shrink-0 items-center justify-center rounded-full bg-accent-soft text-small font-semibold text-accent"
    >
      {initials(name)}
    </span>
  );
}

/** Who is signed in, the theme, the password and the way out. A row in the sidebar, a round button on a phone. */
export function ProfileMenu({ variant }: { variant: "sidebar" | "topbar" }) {
  const user = useUser();
  const [isSheetOpen, setSheetOpen] = useState(false);
  const [isPasswordOpen, setPasswordOpen] = useState(false);
  const label = t("profile.open", { name: user.full_name });

  return (
    <>
      {variant === "sidebar" ? (
        <Popover
          label={t("profile.title")}
          side="above"
          className="w-[19rem]"
          trigger={(props, open) => (
            <button
              type="button"
              aria-label={label}
              className={cx("flex w-full items-center gap-2.5 rounded-control p-1.5 text-left hover:bg-ground", open && "bg-ground")}
              {...props}
            >
              <Avatar name={user.full_name} />
              <span className="min-w-0 flex-1">
                <span className="block truncate font-medium leading-5">{user.full_name}</span>
                <span className="block text-small text-ink-3">{t(`role.${user.role}`)}</span>
              </span>
            </button>
          )}
        >
          {(close) => (
            <ProfileActions
              onChangePassword={() => {
                close();
                setPasswordOpen(true);
              }}
            />
          )}
        </Popover>
      ) : (
        <>
          <button
            type="button"
            aria-label={label}
            aria-haspopup="dialog"
            className="flex size-11 items-center justify-center rounded-full"
            onClick={() => setSheetOpen(true)}
          >
            <Avatar name={user.full_name} />
          </button>
          <Dialog open={isSheetOpen} onClose={() => setSheetOpen(false)} title={t("profile.title")}>
            <div className="flex items-center gap-3 border-b border-rule px-4 py-4">
              <Avatar name={user.full_name} />
              <div className="min-w-0">
                <p className="font-semibold">{user.full_name}</p>
                <p className="text-small text-ink-3">{t(`role.${user.role}`)}</p>
              </div>
            </div>
            <ProfileActions
              onChangePassword={() => {
                setSheetOpen(false);
                setPasswordOpen(true);
              }}
            />
          </Dialog>
        </>
      )}
      <ChangePasswordDialog open={isPasswordOpen} onClose={() => setPasswordOpen(false)} />
    </>
  );
}

function ProfileActions({ onChangePassword }: { onChangePassword: () => void }) {
  const { signOut } = useAuth();
  const [theme, setTheme] = useTheme();
  const [isLeaving, setLeaving] = useState(false);
  const [hasFailed, setFailed] = useState(false);

  const leave = () => {
    setLeaving(true);
    signOut().catch(() => {
      setLeaving(false);
      setFailed(true);
    });
  };

  return (
    <div className="overflow-y-auto">
      <div className="px-4 py-3.5">
        <p className="mb-2 text-small font-medium text-ink-2">{t("theme.label")}</p>
        <Segmented
          wide
          label={t("theme.label")}
          value={theme}
          onChange={setTheme}
          options={[
            { value: "auto", label: t("theme.auto") },
            { value: "light", label: t("theme.light"), icon: "sun" },
            { value: "dark", label: t("theme.dark"), icon: "moon" },
          ]}
        />
      </div>
      <div className="border-t border-rule py-1.5">
        <MenuRow icon="key" label={t("profile.change_password")} onClick={onChangePassword} />
        <MenuRow icon="sign-out" label={t("profile.sign_out")} onClick={leave} disabled={isLeaving} />
        {hasFailed && (
          <p role="alert" className="px-4 pb-2 text-small text-danger">
            {t("error.sign_out")}
          </p>
        )}
      </div>
    </div>
  );
}

interface MenuRowProps {
  icon: IconName;
  label: string;
  onClick: () => void;
  disabled?: boolean;
}

function MenuRow({ icon, label, onClick, disabled }: MenuRowProps) {
  return (
    <button
      type="button"
      onClick={onClick}
      disabled={disabled}
      className="flex min-h-12 w-full items-center gap-3 px-4 text-left font-medium hover:bg-sunken focus-visible:-outline-offset-2 active:bg-sunken disabled:opacity-55 lg:min-h-11"
    >
      <Icon name={icon} className="size-5 text-ink-2" />
      {label}
    </button>
  );
}
