import { Link } from "react-router-dom";
import { useMeta } from "@/api/meta";
import { Button } from "@/components/ui/Button";
import { buttonClass } from "@/components/ui/button-class";
import { Card } from "@/components/ui/Card";
import { EmptyState, NoData } from "@/components/ui/states";
import { useCan } from "@/hooks/useAuth";
import { t } from "@/i18n";

interface NoAttendanceProps {
  /** "Dekabr" */
  month: string;
  /** Given when the sheet is limited to some districts: shows all of them. */
  onAnyDistrict?: () => void;
}

/** Nobody has attendance: it was never imported, not for this month, or not in the chosen districts. */
export function NoAttendance({ month, onAnyDistrict }: NoAttendanceProps) {
  const { data: meta } = useMeta();
  const canImport = useCan()("import");
  if (meta?.freshness.some(({ kind, last_import_at }) => kind === "attendance" && last_import_at === null)) {
    return (
      <Card>
        <NoData source="attendance" />
      </Card>
    );
  }
  return (
    <Card>
      {onAnyDistrict ? (
        <EmptyState
          icon="search"
          title={t("tabel.empty_district.title", { month })}
          text={t("tabel.empty_district.text")}
          action={<Button onClick={onAnyDistrict}>{t("tabel.any_district")}</Button>}
        />
      ) : (
        <EmptyState
          icon="tabel"
          title={t("tabel.empty.title", { month })}
          text={t(canImport ? "tabel.empty.text_import" : "tabel.empty.text")}
          action={
            canImport && (
              <Link to="/import" className={buttonClass("secondary")}>
                {t("empty.open_import")}
              </Link>
            )
          }
        />
      )}
    </Card>
  );
}
