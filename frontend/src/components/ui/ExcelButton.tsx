import { type ReportOrder, useCreateReport } from "@/api/reports";
import { useCan } from "@/hooks/useAuth";
import { t } from "@/i18n";
import { Button } from "./Button";

interface ExcelButtonProps {
  /** What the list on the screen was asked for: its filters and its search. */
  order: ReportOrder;
  /** There is nothing to save. */
  isEmpty: boolean;
}

/** The whole list as it is on the screen, not only this page of it. Nothing for whoever may not take it along. */
export function ExcelButton({ order, isEmpty }: ExcelButtonProps) {
  const can = useCan();
  const report = useCreateReport();
  // A document covers the work of everybody, so the server asks for both
  if (!can("export") || !can("all:view")) return null;
  return (
    <Button
      icon="download"
      busy={report.isPending}
      disabled={isEmpty}
      title={t("reports.excel_label")}
      onClick={() => report.mutate(order)}
    >
      {t("reports.excel")}
    </Button>
  );
}
