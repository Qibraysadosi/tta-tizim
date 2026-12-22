/** Lists of the voucher and group pages: figures that switch them, headings between rows, bars against a limit. */
import { useState } from "react";
import { MarkBadges } from "@/components/match/MatchBadges";
import { Card } from "@/components/ui/Card";
import { CounterTabs } from "@/components/ui/CounterTabs";
import { type Column, DataTable } from "@/components/ui/DataTable";
import { Meter, type MeterTone } from "@/components/ui/Meter";
import { PhoneLink } from "@/components/ui/PhoneLink";

interface CourseShare {
  course: string;
  leads: number;
  coming: number;
  voucher: number;
}

const COURSES: CourseShare[] = [
  { course: "Kompyuter savodxonligi", leads: 361, coming: 52, voucher: 41 },
  { course: "Ayollar sartaroshligi va vizajistlik", leads: 240, coming: 47, voucher: 18 },
  { course: "Massaj", leads: 58, coming: 71, voucher: 63 },
];

const shareColumn = (key: "coming" | "voucher", header: string): Column<CourseShare> => ({
  key,
  header,
  align: "end",
  cell: (row) => `${row[key]}%`,
  sortValue: (row) => row[key],
});

const COURSE_COLUMNS: Column<CourseShare>[] = [
  { key: "course", header: "Kurs", cell: ({ course }) => course },
  { key: "leads", header: "Lid", align: "end", cell: ({ leads }) => leads, sortValue: ({ leads }) => leads },
  shareColumn("coming", "Keladi"),
  shareColumn("voucher", "Vaucher"),
];

interface StudentHours {
  name: string;
  group: string;
  hours: number;
  reach: number;
  tone: MeterTone;
}

const STUDENTS: StudentHours[] = [
  { name: "Karimova Nilufar", group: "MAS-08", hours: 98, reach: 110, tone: "accent" },
  { name: "Raximov Otabek", group: "MAS-08", hours: 38, reach: 50, tone: "danger" },
  { name: "Tursunov Aziz Baxtiyor o'g'li", group: "SMM-04", hours: 12, reach: 104, tone: "warn" },
];

const STUDENT_COLUMNS: Column<StudentHours>[] = [
  { key: "name", header: "O'quvchi", cell: ({ name }) => name },
  { key: "hours", header: "Soati", align: "end", cell: ({ hours }) => `${hours} soat`, phone: "aside" },
  {
    key: "scale",
    header: "Chiziqcha: 60 soat",
    cell: ({ hours, reach, tone }) => (
      <Meter value={hours} max={120} reach={reach} needed={60} tone={tone} className="my-1 lg:min-w-40" />
    ),
    phone: "full",
  },
];

export function ListSamples() {
  const [answer, setAnswer] = useState<"all" | "found" | "not_found" | "check">("all");
  return (
    <div className="grid grid-cols-[minmax(0,1fr)] items-start gap-3 lg:grid-cols-2 lg:gap-5">
      <Card flush>
        <CounterTabs
          label="Natija"
          value={answer}
          onChange={setAnswer}
          tabs={[
            { value: "all", label: "Jami", count: 1_284 },
            { value: "found", label: "Bor", count: 912, mark: "success" },
            { value: "not_found", label: "Yo'q", count: 372, mark: "danger" },
            { value: "check", label: "Tekshirib ko'ring", count: null, mark: "warn" },
          ]}
        />
        <DataTable
          isCompact
          caption="Kurslar, ixcham jadval"
          columns={COURSE_COLUMNS}
          rows={COURSES}
          rowKey={({ course }) => course}
          initialSort={{ key: "voucher", descending: true }}
        />
      </Card>
      <Card flush title="Guruhlar bo'yicha qatorlar">
        <DataTable
          caption="O'quvchilar"
          columns={STUDENT_COLUMNS}
          rows={STUDENTS}
          rowKey={({ name }) => name}
          section={{ keyOf: ({ group }) => group, heading: ({ group }) => <span className="font-semibold">{group}</span> }}
        />
        <div className="space-y-3 border-t border-rule px-4 py-4 lg:px-5">
          <Meter value={104} max={120} />
          <MarkBadges marks={["check", "several", "no_name"]} />
          <p>
            <PhoneLink number="+998001234567" />, <PhoneLink number="+998 00 *** ** 67" />
          </p>
        </div>
      </Card>
    </div>
  );
}
