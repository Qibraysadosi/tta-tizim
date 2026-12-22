import { Link } from "react-router-dom";
import type { Schema } from "@/api/types";
import { Icon } from "@/components/ui/icons";
import { useOpenLink } from "@/hooks/useOpenLink";
import { t } from "@/i18n";
import { cx } from "@/lib/cx";
import { type Alert, alertLink, describeAlert } from "./describe";

const TONES: Record<Schema<"Severity">, string> = {
  critical: "text-danger",
  warning: "text-warn",
  info: "text-ink-3",
};

/**
 * What needs attention, the most urgent first. The numbers stand in a column, as in a ledger: how many and how bad
 * is seen before a word is read.
 */
export function Alerts({ alerts }: { alerts: readonly Alert[] }) {
  const link = useOpenLink();
  if (alerts.length === 0) {
    return (
      <p className="flex items-center gap-2 px-4 pb-4 pt-1 text-ink-2 lg:px-5">
        <Icon name="check" className="size-5 text-success" />
        {t("home.alerts.none")}
      </p>
    );
  }
  const rows = alerts.map((alert) => ({ alert, ...describeAlert(alert), to: alertLink(alert, link) }));
  const widest = Math.max(...rows.map(({ number }) => number?.length ?? 1));

  return (
    <ul className="border-t border-rule">
      {rows.map(({ alert, number, text, to }, index) => {
        const body = (
          <>
            <span
              className={cx("flex shrink-0 justify-end text-figure-sm font-semibold", TONES[alert.severity])}
              style={{ minWidth: `${widest}ch` }}
            >
              {number ?? <Icon name="info" className="size-5 self-center" />}
            </span>{" "}
            <span className="min-w-0 flex-1">{text}</span>
            {to && <Icon name="chevron-right" className="size-4 self-center text-ink-3" />}
          </>
        );
        const row = "flex min-h-12 items-baseline gap-3 px-4 py-2.5 lg:px-5";
        return (
          <li key={index} className="border-b border-rule last:border-b-0">
            {to ? (
              <Link to={to} className={cx(row, "hover:bg-sunken focus-visible:-outline-offset-2 active:bg-sunken")}>
                {body}
              </Link>
            ) : (
              <div className={row}>{body}</div>
            )}
          </li>
        );
      })}
    </ul>
  );
}
