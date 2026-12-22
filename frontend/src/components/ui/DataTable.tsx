import { type MouseEvent, type ReactNode, useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import { useIsWide } from "@/hooks/useMediaQuery";
import { t } from "@/i18n";
import { cx } from "@/lib/cx";
import { type Sort, sortRows, type SortValue } from "@/lib/sorting";
import { Select } from "./fields";
import { Icon } from "./icons";
import { IconButton } from "./IconButton";

export interface Column<Row> {
  key: string;
  header: string;
  cell: (row: Row) => ReactNode;
  /** "end" for figures, so that their digits line up. */
  align?: "start" | "end";
  /** Makes the column sortable; the table uses the value when it sorts by itself. */
  sortValue?: (row: Row) => SortValue;
  /**
   * Place in the stacked row of a phone: `title` is the main line, `aside` stands at its right end. Below come
   * `line` (value only, for things that need no explanation: a course, a district, a time) and then `detail`, the
   * default, with the header as a label. `hidden` is left out.
   */
  phone?: "title" | "aside" | "line" | "detail" | "hidden";
}

interface DataTableProps<Row> {
  /** Says what the table lists; read out, not shown. */
  caption: string;
  columns: readonly Column<Row>[];
  rows: readonly Row[];
  rowKey: (row: Row) => string | number;
  /** Page that a row opens. */
  rowLink?: (row: Row) => string;
  /** Order at first. Clicking a header changes it. */
  initialSort?: Sort;
  /** Give both when the server sorts, for example a paged list; otherwise the table sorts the given rows. */
  sort?: Sort;
  onSortChange?: (sort: Sort) => void;
}

/** A real table on the wide layout, one stacked block per row on a phone. */
export function DataTable<Row>(props: DataTableProps<Row>) {
  const { columns, rows, initialSort, sort: givenSort, onSortChange } = props;
  const [ownSort, setOwnSort] = useState(initialSort);
  const isWide = useIsWide();

  const sort = givenSort ?? ownSort;
  const sortValue = givenSort ? undefined : columns.find((column) => column.key === sort?.key)?.sortValue;
  const view: ViewProps<Row> = {
    ...props,
    rows: sort && sortValue ? sortRows(rows, sortValue, sort.descending) : rows,
    sort,
    changeSort: onSortChange ?? setOwnSort,
  };
  return isWide ? <WideTable {...view} /> : <StackedRows {...view} />;
}

interface ViewProps<Row> extends Omit<DataTableProps<Row>, "onSortChange" | "initialSort"> {
  sort: Sort | undefined;
  changeSort: (sort: Sort) => void;
}

/** The first column stays in place; while others slide under it, a hairline marks its edge. */
const FROZEN = "sticky left-0 z-10 min-w-40 group-data-[scrolled]/table:shadow-[1px_0_0_var(--rule-strong)]";

function WideTable<Row>({ caption, columns, rows, rowKey, rowLink, sort, changeSort }: ViewProps<Row>) {
  const navigate = useNavigate();

  const openRow = (event: MouseEvent, address: string) => {
    // A click on a link or button inside the row, or the end of a text selection, is not meant for the row.
    if ((event.target as Element).closest("a, button") || window.getSelection()?.toString()) return;
    void navigate(address);
  };

  return (
    <div
      role="region"
      aria-label={t("table.scroll", { name: caption })}
      tabIndex={0}
      onScroll={({ currentTarget }) => currentTarget.toggleAttribute("data-scrolled", currentTarget.scrollLeft > 0)}
      className="group/table overflow-x-auto focus-visible:-outline-offset-2"
    >
      <table className="w-full border-separate border-spacing-0">
        <caption className="sr-only">{caption}</caption>
        <thead>
          <tr>
            {columns.map((column, index) => (
              <th
                key={column.key}
                scope="col"
                aria-sort={ariaSort(column.key, sort)}
                className={cx(
                  "whitespace-nowrap border-b border-rule bg-sheet px-3 py-1 text-small font-medium text-ink-3 first:pl-5 last:pr-5",
                  column.align === "end" ? "text-right" : "text-left",
                  index === 0 && FROZEN,
                )}
              >
                {column.sortValue ? <SortHeader column={column} sort={sort} changeSort={changeSort} /> : column.header}
              </th>
            ))}
          </tr>
        </thead>
        <tbody>
          {rows.map((row) => {
            const address = rowLink?.(row);
            return (
              <tr
                key={rowKey(row)}
                className={cx("group", address && "cursor-pointer")}
                onClick={address ? (event) => openRow(event, address) : undefined}
              >
                {columns.map((column, index) => (
                  <td
                    key={column.key}
                    className={cx(
                      "h-11 border-b border-rule bg-sheet px-3 py-2 first:pl-5 last:pr-5 group-last:border-b-0",
                      address && "group-hover:bg-sunken",
                      column.align === "end" && "whitespace-nowrap text-right",
                      index === 0 && `${FROZEN} font-medium`,
                    )}
                  >
                    {index === 0 && address ? <Link to={address}>{column.cell(row)}</Link> : column.cell(row)}
                  </td>
                ))}
              </tr>
            );
          })}
        </tbody>
      </table>
    </div>
  );
}

function ariaSort(key: string, sort: Sort | undefined): "ascending" | "descending" | undefined {
  if (sort?.key !== key) return undefined;
  return sort.descending ? "descending" : "ascending";
}

interface SortHeaderProps<Row> {
  column: Column<Row>;
  sort: Sort | undefined;
  changeSort: (sort: Sort) => void;
}

function SortHeader<Row>({ column, sort, changeSort }: SortHeaderProps<Row>) {
  const isActive = sort?.key === column.key;
  // Figures are first wanted from the largest, names from A.
  const descending = isActive ? !sort.descending : column.align === "end";
  return (
    <button
      type="button"
      onClick={() => changeSort({ key: column.key, descending })}
      className={cx("inline-flex min-h-9 items-center gap-1 rounded-badge hover:text-ink", isActive && "font-semibold text-ink")}
    >
      {column.header}
      <Icon
        name={isActive && !sort.descending ? "arrow-up" : "arrow-down"}
        className={cx("size-3.5", !isActive && "opacity-0")}
        strokeWidth={2.25}
      />
    </button>
  );
}

function StackedRows<Row>({ caption, columns, rows, rowKey, rowLink, sort, changeSort }: ViewProps<Row>) {
  const place = (column: Column<Row>, index: number) => column.phone ?? (index === 0 ? "title" : "detail");
  const at = (wanted: Column<Row>["phone"]) => columns.filter((column, index) => place(column, index) === wanted);
  const [titles, asides, lines, details] = [at("title"), at("aside"), at("line"), at("detail")];

  return (
    <>
      <PhoneSort columns={columns} sort={sort} changeSort={changeSort} />
      <ul aria-label={caption} className="border-t border-rule">
        {rows.map((row) => {
          const address = rowLink?.(row);
          const body = (
            <>
              <div className="flex items-baseline justify-between gap-3">
                <div className="min-w-0 font-semibold">{titles.map((column) => renderCell(column, row))}</div>
                <div className="flex shrink-0 items-baseline gap-2 font-semibold">
                  {asides.map((column) => renderCell(column, row))}
                </div>
              </div>
              {lines.length > 0 && (
                // Thin rules between the values; the one at the start of a line is cut off by the container.
                <div className="mt-1 overflow-hidden text-small text-ink-2">
                  <div className="-ml-[11px] flex flex-wrap gap-y-1 *:border-l *:border-rule *:px-2.5 *:leading-4">
                    {lines.map((column) => renderCell(column, row))}
                  </div>
                </div>
              )}
              {details.length > 0 && (
                <dl className="mt-1.5 grid grid-cols-2 gap-x-4 gap-y-1 text-small">
                  {details.map((column) => (
                    <div key={column.key} className="flex min-w-0 flex-wrap gap-x-1.5">
                      <dt className="text-ink-3">{column.header}</dt>
                      <dd className="min-w-0 text-ink">{column.cell(row)}</dd>
                    </div>
                  ))}
                </dl>
              )}
            </>
          );
          return (
            <li key={rowKey(row)} className="border-b border-rule last:border-b-0">
              {address ? (
                <Link to={address} className="block px-4 py-3 focus-visible:-outline-offset-2 active:bg-sunken">
                  {body}
                </Link>
              ) : (
                <div className="px-4 py-3">{body}</div>
              )}
            </li>
          );
        })}
      </ul>
    </>
  );
}

const renderCell = <Row,>(column: Column<Row>, row: Row) => <div key={column.key}>{column.cell(row)}</div>;

/** A phone has no headers to tap, so sorting gets a line of its own. */
function PhoneSort<Row>({ columns, sort, changeSort }: Pick<ViewProps<Row>, "columns" | "sort" | "changeSort">) {
  const sortable = columns.filter((column) => column.sortValue);
  if (sortable.length === 0) return null;
  const current = sort ?? { key: "", descending: false };
  return (
    <div className="-mt-1 flex items-center gap-1 pl-4 pr-1.5">
      <Select
        plain
        label={t("table.sort")}
        className="min-w-0 flex-1"
        value={current.key}
        onChange={(event) => {
          const column = sortable.find(({ key }) => key === event.target.value);
          if (column) changeSort({ key: column.key, descending: column.align === "end" });
        }}
        options={[
          ...(sort ? [] : [{ value: "", label: t("table.sort") }]),
          ...sortable.map(({ key, header }) => ({ value: key, label: `${t("table.sort")}: ${header}` })),
        ]}
      />
      {sort && (
        <IconButton
          icon={sort.descending ? "arrow-down" : "arrow-up"}
          label={t(sort.descending ? "table.sort_ascending" : "table.sort_descending")}
          onClick={() => changeSort({ ...sort, descending: !sort.descending })}
        />
      )}
    </div>
  );
}
