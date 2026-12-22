/**
 * Every component on one page (/dev/ui, development builds only): to compare them side by side in both themes and
 * to see how they are meant to be used. Section names are in English, everything else is sample data.
 */
import { QueryClient, QueryClientProvider, useQuery } from "@tanstack/react-query";
import { type ReactNode, useState } from "react";
import { ApiError } from "@/api/errors";
import { FunnelChart } from "@/components/charts/FunnelChart";
import { HorizontalBars } from "@/components/charts/HorizontalBars";
import { LineTrend } from "@/components/charts/LineTrend";
import { CONTEXT_COLOUR } from "@/components/charts/model";
import { StackedBars } from "@/components/charts/StackedBars";
import { FilterBar } from "@/components/filters/FilterBar";
import { BottomNav } from "@/components/layout/BottomNav";
import { Page } from "@/components/layout/Page";
import { Badge, StatusBadge } from "@/components/ui/Badge";
import { Button } from "@/components/ui/Button";
import { Card } from "@/components/ui/Card";
import { type Column, DataTable } from "@/components/ui/DataTable";
import { Dialog } from "@/components/ui/Dialog";
import { PasswordField, Select, TextField } from "@/components/ui/fields";
import { IconButton } from "@/components/ui/IconButton";
import { Pagination } from "@/components/ui/Pagination";
import { SearchInput } from "@/components/ui/SearchInput";
import { Segmented } from "@/components/ui/Segmented";
import { LoadingRows } from "@/components/ui/Skeleton";
import { StaleBanner } from "@/components/ui/StaleBanner";
import { StatTile, TileGrid } from "@/components/ui/StatTile";
import { ErrorState, NoData, NothingFound, QueryView } from "@/components/ui/states";
import { StatusStrip } from "@/components/ui/StatusStrip";
import { Toaster } from "@/components/ui/Toaster";
import { ToggleChips } from "@/components/ui/ToggleChips";
import { AuthContext } from "@/hooks/useAuth";
import { t } from "@/i18n";
import { formatDateTime, formatDuration, formatMoney, formatPhone, moneyParts } from "@/lib/format";
import { LEAD_STATUSES, STATUS_MARK } from "@/lib/statuses";
import { showToast } from "@/lib/toast";
import { FormSamples } from "./FormSamples";
import { ListSamples } from "./ListSamples";
import { ReportSamples } from "./ReportSamples";
import { type SampleLead, sampleCounts, sampleLeads, sampleMeta, samplePoints, sampleUser } from "./sample-data";

const queryClient = new QueryClient({ defaultOptions: { queries: { staleTime: Infinity, retry: false } } });
queryClient.setQueryData(["/api/meta"], sampleMeta);

const noop = () => Promise.resolve();
const auth = {
  state: { status: "signed-in", user: sampleUser },
  signIn: noop,
  signOut: noop,
  retry: () => undefined,
} as const;

export default function GalleryPage() {
  return (
    <QueryClientProvider client={queryClient}>
      <AuthContext.Provider value={auth}>
        <Page title="Komponentlar" backTo="/" actions={<IconButton icon="download" label="Yuklab olish" />}>
          <FilterBar />
          <StaleBanner />
          <Tiles />
          <div className="grid gap-3 lg:grid-cols-2 lg:gap-5">
            <Charts />
          </div>
          <Table />
          <ListSamples />
          <ReportSamples />
          <Controls />
          <FormSamples />
          <States />
          <Colours />
          <Type />
        </Page>
        <BottomNav />
        <Toaster />
      </AuthContext.Provider>
    </QueryClientProvider>
  );
}

const leadsOfDay = samplePoints.map((point) => point.values.leads ?? null);

function Tiles() {
  const price = moneyParts(12_400, "UZS");
  return (
    <>
      <TileGrid>
        <StatTile
          size="lead"
          label="Bugungi lidlar"
          value="148"
          delta={{ value: 0.12, goodWhen: "up", comparedTo: "kechagidan" }}
          trend={leadsOfDay.slice(-14)}
          to="/lidlar"
        />
        <StatTile
          label="Ishlov berilgan"
          value="82,5%"
          delta={{ value: -0.032, kind: "points", goodWhen: "up" }}
          trend={leadsOfDay.slice(-27, -13)}
          to="/operatorlar"
        />
        <StatTile
          label="Qarovsiz lidlar"
          value="17"
          tone="warning"
          delta={{ value: 0.21, goodWhen: "down" }}
          to="/lidlar"
        />
        <StatTile label="Shu hafta «keladi»" value="96" delta={{ value: 0, goodWhen: "up" }} />
        <StatTile label="Vaucher qamrovi" value="31,4%" delta={{ value: 0.018, kind: "points", goodWhen: "up" }} />
        <StatTile label="Imtihonga qo'yilmaydi" value="9" tone="attention" note="4 ta guruhda" to="/guruhlar" />
        <StatTile label="Bitta lid narxi" {...price} delta={{ value: -0.08, goodWhen: "down" }} />
      </TileGrid>
      <Card title="Qo'ng'iroqlar natijasi" note="Oxirgi 7 kun, 1 395 ta lid">
        <StatusStrip counts={sampleCounts} legend linkTo={(status) => `/lidlar?status=${status}`} />
      </Card>
    </>
  );
}

function Charts() {
  const [days, setDays] = useState<"1" | "7" | "30" | "731">("30");
  const points = samplePoints.slice(-Number(days));
  return (
    <>
      <Card
        title="Lidlar soni"
        actions={
          <Segmented
            label="Kunlar"
            value={days}
            onChange={setDays}
            options={[
              { value: "1", label: "1 kun" },
              { value: "7", label: "7 kun" },
              { value: "30", label: "30 kun" },
              { value: "731", label: "2 yil" },
            ]}
          />
        }
      >
        <LineTrend label="Kunlik lidlar soni" series={[{ key: "leads", name: "Lidlar" }]} points={points} />
      </Card>
      <Card title="Oldingi davr bilan">
        <LineTrend
          label="Lidlar soni, oldingi davr bilan"
          series={[
            { key: "leads", name: "Shu davr", colour: "var(--accent)" },
            { key: "previous", name: "Oldingi davr", colour: CONTEXT_COLOUR },
          ]}
          points={points}
        />
      </Card>
      <Card title="Kunlik natijalar">
        <StackedBars
          label="Holatlar kunlar bo'yicha"
          series={LEAD_STATUSES.map((status) => ({
            key: status,
            name: t(`status.${status}`),
            colour: STATUS_MARK[status],
          }))}
          points={points}
        />
      </Card>
      <Card title="Manbalar bo'yicha">
        <StackedBars
          label="Lidlar manbalar bo'yicha"
          series={["keladi", "oylayapti", "kotarmadi", "rad_etdi", "raqam_yoq", "none"].map((key, index) => ({
            key,
            name: ["Meta forma", "Instagram bot", "Sayt", "Qo'lda", "Telegram", "Boshqa"][index] ?? key,
          }))}
          points={points.slice(-14)}
        />
      </Card>
      <Card title="Uzun davr" note="90 kun">
        <StackedBars
          label="Natijalar, 90 kun"
          series={[
            { key: "keladi", name: t("status.keladi"), colour: STATUS_MARK.keladi },
            { key: "kotarmadi", name: t("status.kotarmadi"), colour: STATUS_MARK.kotarmadi },
          ]}
          points={samplePoints.slice(-90)}
        />
      </Card>
      <Card title="Ikki kun">
        <LineTrend
          label="Lidlar, oldingi davr bilan"
          series={[
            { key: "leads", name: "Shu davr", colour: "var(--accent)" },
            { key: "previous", name: "Oldingi davr", colour: CONTEXT_COLOUR },
          ]}
          points={samplePoints.slice(-2)}
        />
      </Card>
      <Card title="Kurslar" note="Lidlar soni va ulushi">
        <HorizontalBars
          label="Kurslar bo'yicha lidlar"
          showShare
          items={[
            { key: 1, name: "Buxgalteriya", value: 412, to: "/lidlar?course_id=1" },
            { key: 2, name: "Kompyuter savodxonligi", value: 361, to: "/lidlar?course_id=2" },
            { key: 3, name: "Ayollar sartaroshligi va vizajistlik", value: 240, to: "/lidlar?course_id=3" },
            { key: 4, name: "Mobilografiya", value: 133, to: "/lidlar?course_id=4" },
            { key: 5, name: "Massaj", value: 58, to: "/lidlar?course_id=5" },
            { key: 0, name: "Tanilmagan kurs", value: 191, to: "/lidlar?course_id=0", isRest: true },
            { key: "tail", name: "Boshqa 6 ta kurs", value: 486, isTail: true },
          ]}
        />
      </Card>
      <Card title="Voronka">
        <FunnelChart
          label="Voronka bosqichlari"
          stages={[
            { key: "leads", name: "Lid", value: 1_395 },
            { key: "handled", name: "Ishlov berildi", value: 1_298 },
            { key: "coming", name: "Keladi", value: 512, note: "«Keladi» belgisi bor: 412" },
            { key: "voucher", name: "Vaucher tizimida bor", value: 438 },
            { key: "studying", name: "O'qiyapti", value: 297, isWeakest: true },
            { key: "finished", name: "Tugatgan", value: 121, step: "176 tasi hozir o'qiyapti" },
          ]}
        />
      </Card>
    </>
  );
}

const LEAD_COLUMNS: Column<SampleLead>[] = [
  { key: "name", header: "Ism", cell: (row) => row.name, sortValue: (row) => row.name },
  { key: "status", header: "Holat", cell: (row) => <StatusBadge status={row.status} />, phone: "aside" },
  { key: "course", header: "Kurs", cell: (row) => row.course, sortValue: (row) => row.course, phone: "line" },
  { key: "district", header: "Tuman", cell: (row) => row.district ?? "Tanilmagan", phone: "line" },
  {
    key: "phone",
    header: "Telefon",
    cell: (row) => <span className="whitespace-nowrap">{formatPhone(row.phone)}</span>,
    phone: "hidden",
  },
  { key: "operator", header: "Operator", cell: (row) => row.operator ?? "—" },
  {
    key: "answer",
    header: "Javob vaqti",
    align: "end",
    cell: (row) => formatDuration(row.answerSeconds),
    sortValue: (row) => row.answerSeconds,
  },
  {
    key: "received",
    header: "Kelgan vaqti",
    align: "end",
    cell: (row) => formatDateTime(row.receivedAt),
    sortValue: (row) => row.receivedAt,
    phone: "corner",
  },
];

const CHIPS = [
  { value: "neglected", label: "Qarovsiz" },
  { value: "keladi", label: t("status.keladi"), icon: "status-keladi", iconClass: "text-keladi-text" },
  { value: "kotarmadi", label: t("status.kotarmadi"), icon: "status-kotarmadi", iconClass: "text-kotarmadi-text" },
  { value: "duplicates", label: "Takroriy" },
] as const;

function Table() {
  const [page, setPage] = useState(3);
  const [chips, setChips] = useState<(typeof CHIPS)[number]["value"][]>(["keladi"]);
  return (
    <Card title="Oxirgi lidlar" flush>
      <div className="pb-3">
        <ToggleChips label="Tezkor filtrlar" chips={CHIPS} selected={chips} onChange={setChips} />
      </div>
      <DataTable
        caption="Oxirgi lidlar"
        columns={LEAD_COLUMNS}
        rows={sampleLeads}
        rowKey={(row) => row.id}
        rowLink={(row) => `/lidlar/${row.id}`}
        initialSort={{ key: "received", descending: true }}
      />
      <Pagination page={page} pageSize={50} total={1_395} onPageChange={setPage} />
    </Card>
  );
}

function Controls() {
  const [isOpen, setOpen] = useState(false);
  return (
    <Card title="Controls">
      <div className="grid gap-6 lg:grid-cols-2">
        <div className="space-y-4">
          <Row>
            <Button variant="primary" icon="download">
              Excel
            </Button>
            <Button onClick={() => setOpen(true)}>Oyna ochish</Button>
            <Button variant="ghost">Tozalash</Button>
            <Button variant="danger">O'chirish</Button>
          </Row>
          <Row>
            <Button variant="primary" busy>
              Tayyorlanmoqda
            </Button>
            <Button disabled>Bosib bo'lmaydi</Button>
            <Button onClick={() => showToast("Hisobot tayyor.")}>Xabar</Button>
            <Button onClick={() => showToast("Fayl ochilmadi: format noto'g'ri.", "error")}>Xato xabari</Button>
          </Row>
          <Row>
            {LEAD_STATUSES.map((status) => (
              <StatusBadge key={status} status={status} />
            ))}
          </Row>
          <Row>
            <Badge>2 ta kurs</Badge>
            <Badge tone="accent">Yangi</Badge>
            <Badge tone="success">Bor</Badge>
            <Badge tone="warn">Tekshirib ko'ring</Badge>
            <Badge tone="danger">Yo'q</Badge>
          </Row>
          {/* As in a table: the longer strip stands for more work */}
          <div className="w-40 space-y-1.5">
            <StatusStrip counts={{ keladi: 14, kotarmadi: 9, none: 2 }} outOf={25} />
            <StatusStrip counts={{ keladi: 6, kotarmadi: 3, none: 1 }} outOf={25} />
          </div>
        </div>
        <div className="space-y-4">
          <SearchInput label="Ism yoki telefon" onSearch={() => undefined} />
          <TextField label="Login" defaultValue="botir" />
          <PasswordField label="Parol" error="Login yoki parol noto'g'ri." defaultValue="namuna" />
          <Select
            label="Tuman"
            options={sampleMeta.districts.map(({ id, name }) => ({ value: String(id), label: name }))}
          />
        </div>
      </div>
      <Dialog
        open={isOpen}
        onClose={() => setOpen(false)}
        title="Hisobotni yuklab olish"
        footer={
          <Button variant="primary" className="flex-1" onClick={() => setOpen(false)}>
            Yuklab olish
          </Button>
        }
      >
        <p className="px-4 py-4 text-ink-2 sm:px-5">Haftalik hisobot Excel faylda tayyorlanadi.</p>
      </Dialog>
    </Card>
  );
}

const Row = ({ children }: { children: ReactNode }) => <div className="flex flex-wrap items-center gap-2">{children}</div>;

function States() {
  return (
    <div className="grid gap-3 lg:grid-cols-2 lg:gap-5">
      <Card>
        <NoData source="telegram" />
      </Card>
      <Card>
        <NothingFound onClear={() => undefined} />
      </Card>
      <Card>
        <ErrorState error={new ApiError(0, "network")} onRetry={() => undefined} />
      </Card>
      <Card flush>
        <LoadingRows />
      </Card>
      <Card title="Yangilanmagan raqam">
        <OldFigure />
      </Card>
    </div>
  );
}

const HOURS_AGO = Date.now() - 3 * 3_600_000;

/** The server could not refresh the figure: it stays, with a note about its age. */
function OldFigure() {
  const query = useQuery({
    queryKey: ["old-figure"],
    queryFn: () => Promise.reject<string>(new ApiError(503, "server")),
    initialData: "1 395",
    initialDataUpdatedAt: HOURS_AGO,
    staleTime: 0,
  });
  return <QueryView query={query}>{(text) => <p className="text-figure font-semibold">{text}</p>}</QueryView>;
}

const SURFACES = ["bg-ground", "bg-sheet", "bg-sunken", "bg-raised", "bg-tabs", "bg-rule", "bg-rule-strong"];
const TONES = ["bg-accent", "bg-accent-soft", "bg-success", "bg-success-soft", "bg-warn", "bg-warn-soft", "bg-danger", "bg-danger-soft"];
const SERIES = ["bg-series-1", "bg-series-2", "bg-series-3", "bg-series-4", "bg-series-5", "bg-series-6", "bg-series-other"];

function Colours() {
  return (
    <Card title="Colours">
      <div className="space-y-3">
        {[SURFACES, TONES, SERIES].map((names) => (
          <Row key={names[0]}>
            {names.map((name) => (
              <span key={name} className="flex items-center gap-1.5 text-caption text-ink-2">
                <span className={`size-8 rounded-mark ring-1 ring-inset ring-rule ${name}`} />
                {name.slice(3)}
              </span>
            ))}
          </Row>
        ))}
        <Row>
          {LEAD_STATUSES.map((status) => (
            <span key={status} className="flex items-center gap-1.5 text-caption text-ink-2">
              <span className="size-8 rounded-mark" style={{ backgroundColor: STATUS_MARK[status] }} />
              {t(`status.${status}`)}
            </span>
          ))}
        </Row>
      </div>
    </Card>
  );
}

function Type() {
  return (
    <Card title="Type">
      <div className="space-y-2">
        <p className="text-figure-lg font-semibold tracking-tight">1 395</p>
        <p className="text-figure font-semibold tracking-tight">{formatMoney(48_250_000, "UZS")}</p>
        <p className="text-figure-sm font-semibold">2 soat 15 daqiqa</p>
        <p className="text-heading font-semibold">Vaucher solishtirish</p>
        <p className="text-title font-semibold">Guruhlar va davomat</p>
        <p className="text-lead font-semibold">Qo'ng'iroqlar natijasi</p>
        <p>Ko'rsatkichlar bo'yicha ma'lumot o'zgarmadi. Рўйхат: Ўқишни тугатган, ғолиб, ҳамшира, қўшимча.</p>
        <p className="text-small text-ink-2">Oxirgi import: {formatDateTime(new Date().toISOString())}, 1 284 qator</p>
        <p className="text-small text-ink-3">oldingi davrdan 12% ko'p</p>
        <p className="text-caption text-ink-3">22-dek</p>
      </div>
    </Card>
  );
}
