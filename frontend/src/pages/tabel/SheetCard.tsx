import { useCreateReport } from "@/api/reports";
import type { Schema } from "@/api/types";
import { Button } from "@/components/ui/Button";
import { Card } from "@/components/ui/Card";
import { useCan } from "@/hooks/useAuth";
import { useToday } from "@/hooks/useToday";
import { t } from "@/i18n";
import { formatDay } from "@/lib/format";
import { type Month, monthIn, monthOf, nameOf, partsOf } from "./months";
import { Sheet } from "./Sheet";
import { Signers } from "./Signers";

interface SheetCardProps {
  tabel: Schema<"Tabel">;
  /** The choice on the page, for the Word file. */
  month: Month;
  districts: readonly number[];
}

/** The last day that anybody has attendance for. */
const lastFilledDay = ({ days, rows }: Schema<"Tabel">) =>
  days.filter((_, index) => rows.some(({ hours }) => typeof hours[index] === "number")).at(-1)?.day;

/** How many students, the sheet itself, who signs it, and the button that gives it as a Word file. */
export function SheetCard({ tabel, month, districts }: SheetCardProps) {
  const now = useToday();
  const shown = monthIn(tabel);
  const canExport = useCan()("export");
  const word = useCreateReport();
  return (
    <Card
      title={t("tabel.students", { count: tabel.rows.length })}
      note={shown === monthOf(now) && t("tabel.as_of", { day: formatDay(lastFilledDay(tabel)) })}
      actions={
        canExport && (
          <Button
            variant="primary"
            icon="download"
            busy={word.isPending}
            onClick={() => word.mutate({ kind: "tabel_docx", ...partsOf(month), district_id: [...districts] })}
          >
            {t("tabel.download")}
          </Button>
        )
      }
      flush
    >
      <Sheet label={t("tabel.sheet", { month: nameOf(shown, now) })} days={tabel.days} rows={tabel.rows} />
      <div className="space-y-2.5 px-4 pb-3.5 pt-3 text-small lg:flex lg:flex-wrap lg:items-baseline lg:justify-between lg:gap-x-10 lg:gap-y-2 lg:space-y-0 lg:px-5">
        <p className="text-ink-3">{t("tabel.legend")}</p>
        <Signers signers={tabel.signers} />
      </div>
    </Card>
  );
}
