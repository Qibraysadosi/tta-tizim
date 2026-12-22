/** Parts of the report, advertising and attendance pages: choosing a period, prices, rows that unfold or have buttons. */
import { useState } from "react";
import { Card } from "@/components/ui/Card";
import { ConfirmDialog } from "@/components/ui/ConfirmDialog";
import { type Column, DataTable } from "@/components/ui/DataTable";
import { IconButton } from "@/components/ui/IconButton";
import { StatTile, TileGrid } from "@/components/ui/StatTile";
import { Stepper } from "@/components/ui/Stepper";
import { formatMoney, formatNumber } from "@/lib/format";

const WEEKS = [
  { value: "3", label: "Shu hafta", note: "21–22-dekabr" },
  { value: "2", label: "O'tgan hafta", note: "14–20-dekabr" },
  { value: "1", label: "7–13-dekabr" },
];

interface Advert {
  name: string;
  spend: number;
  shown: number;
  clicks: number;
}

const ADVERTS: Advert[] = [
  { name: "Lid | Massaj", spend: 173.25, shown: 104_546, clicks: 1_635 },
  { name: "Lid | Kompyuter savodxonligi", spend: 138.87, shown: 80_777, clicks: 1_417 },
];

const ADVERT_COLUMNS: Column<Advert>[] = [
  { key: "name", header: "Kampaniya", cell: ({ name }) => name },
  { key: "spend", header: "Sarf", align: "end", cell: ({ spend }) => formatMoney(spend, "USD"), phone: "aside" },
  { key: "shown", header: "Ko'rsatishlar", align: "end", cell: ({ shown }) => formatNumber(shown), phone: "more" },
  { key: "clicks", header: "Bosishlar", align: "end", cell: ({ clicks }) => formatNumber(clicks), phone: "more" },
];

interface Document {
  name: string;
  size: string;
}

const DOCUMENTS: Document[] = [
  { name: "Kunlik xulosa", size: "21 KB" },
  { name: "Davomat tabeli", size: "69 KB" },
];

export function ReportSamples() {
  const [week, setWeek] = useState("2");
  const [doomed, setDoomed] = useState<Document | null>(null);
  const close = () => setDoomed(null);

  const documentColumns: Column<Document>[] = [
    { key: "name", header: "Hisobot", cell: ({ name }) => name },
    { key: "size", header: "Hajmi", align: "end", cell: ({ size }) => size, phone: "line" },
    {
      key: "actions",
      header: "Amallar",
      align: "end",
      cell: (row) => (
        <div className="flex justify-end lg:-my-2 lg:-mr-2.5">
          <IconButton icon="download" label={`Yuklab olish: ${row.name}`} />
          <IconButton icon="trash" label={`O'chirish: ${row.name}`} onClick={() => setDoomed(row)} />
        </div>
      ),
      phone: "actions",
    },
  ];

  return (
    <>
      <TileGrid>
        <StatTile
          size="lead"
          label="Bitta «keladi» narxi"
          value="2,43"
          unit="$"
          note="500 ta lid"
          delta={{ value: 0.02, kind: "price", goodWhen: "down" }}
        />
        <StatTile
          label="Bitta lid narxi"
          value="0,76"
          unit="$"
          note="1 607 ta lid"
          delta={{ value: -0.05, kind: "price", goodWhen: "down" }}
        />
        <StatTile label="Bitta vaucher narxi, nomi ikki qatorga tushadi" value="0,91" unit="$" note="1 329 ta lid" />
      </TileGrid>
      <div className="grid grid-cols-[minmax(0,1fr)] items-start gap-3 lg:grid-cols-2 lg:gap-5">
        <Card flush title="Bosilganda ochiladigan qatorlar">
          <DataTable caption="Reklamalar" columns={ADVERT_COLUMNS} rows={ADVERTS} rowKey={({ name }) => name} />
        </Card>
        <Card flush title="Tugmali qatorlar">
          <div className="px-4 pb-4 pt-1 lg:px-5">
            <Stepper label="Hafta" options={WEEKS} value={week} onChange={setWeek} className="lg:w-72" />
          </div>
          <DataTable caption="Hujjatlar" columns={documentColumns} rows={DOCUMENTS} rowKey={({ name }) => name} />
        </Card>
      </div>
      <ConfirmDialog
        open={doomed !== null}
        onClose={close}
        title="Hisobot o'chirilsinmi?"
        confirm="O'chirish"
        onConfirm={close}
      >
        «{doomed?.name}» fayli serverdan butunlay o'chadi.
      </ConfirmDialog>
    </>
  );
}
