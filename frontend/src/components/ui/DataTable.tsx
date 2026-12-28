import { Fragment, type MouseEvent, type ReactNode, useState } from "react";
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
   * `line` (value only, for things that need no explanation: a course, a district, a time) with `corner` at its right
   * end, `full` (over the whole width: a bar, a sentence) and then `detail`, the default, with the header as a label.
   * A `line` or `full` cell that is null takes no room. `more` stays folded until the row is tapped, so such a row
   * cannot also be a link. `actions` are buttons beside the whole row, not part of its link. `hidden` is left out.
   */
  phone?: "title" | "aside" | "line" | "corner" | "full" | "detail" | "more" | "actions" | "hidden";
}

interface DataTableProps<Row> {
  /** Says what the table lists; read out, not shown. */
  caption: string;
  columns: readonly Column<Row>[];
  rows: readonly Row[];
  rowKey: (row: Row) => string | number;
  /** Page that a row opens. */
  rowLink?: (row: Row) => string;
  /** The address of a row opens a window over this page, so the list behind it must not jump to its start. */
  opensDialog?: boolean;
  /** Puts rows under headings, such as students under their group. The rows have to come in that order. */
  section?: Section<Row>;
  /** Narrow columns, and a table on a phone too: to compare figures down a column. Only for a few short ones. */
  isCompact?: boolean;
  /** Order at first. Clicking a header changes it. */
  initialSort?: Sort;
  /** Give both when the server sorts, for example a paged list; otherwise the table sorts the given rows. */
  sort?: Sort;
  onSortChange?: (sort: Sort) => void;
}

interface Section<Row> {
  /** Rows with the same key belong together. */
  keyOf: (row: Row) => string | number;
  heading: (row: Row) => ReactNode;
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
  if (isWide) return <WideTable {...view} />;
  if (!props.isCompact) return <StackedRows {...view} />;
  return <WideTable {...view} columns={columns.filter((column) => column.phone !== "hidden")} />;
}

/** The heading that stands above this row, if a new section starts with it. */
function headingAt<Row>(section: Section<Row> | undefined, rows: readonly Row[], index: number): ReactNode {
  const [row, previous] = [rows[index], rows[index - 1]];
  if (!section || row === undefined) return null;
  const isSame = previous !== undefined && section.keyOf(previous) === section.keyOf(row);
  return isSame ? null : section.heading(row);
}

interface ViewProps<Row> extends Omit<DataTableProps<Row>, "onSortChange" | "initialSort"> {
  sort: Sort | undefined;
  changeSort: (sort: Sort) => void;
}

/** The first column stays in place; while others slide under it, a hairline marks its edge. */
const FROZEN = "sticky left-0 z-10 group-data-[scrolled]/table:shadow-[1px_0_0_var(--rule-strong)]";

const PADDING = "px-3 first:pl-5 last:pr-5";
const COMPACT_PADDING = "px-1.5 first:pl-4 last:pr-4 lg:px-2 lg:first:pl-5 lg:last:pr-5";

function WideTable<Row>(props: ViewProps<Row>) {
  const { caption, columns, rows, rowKey, rowLink, opensDialog = false, section, isCompact = false } = props;
  const padding = isCompact ? COMPACT_PADDING : PADDING;
  const frozen = `${FROZEN} ${isCompact ? "lg:min-w-32" : "lg:min-w-40"}`;
  const navigate = useNavigate();

  const openRow = (event: MouseEvent, address: string) => {
    // A click on a link or button inside the row, or the end of a text selection, is not meant for the row.
    if ((event.target as Element).closest("a, button") || window.getSelection()?.toString()) return;
    void navigate(address, { preventScrollReset: opensDialog });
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
                aria-sort={ariaSort(column.key, props.sort)}
                className={cx(
                  "whitespace-nowrap border-b border-rule bg-sheet py-1 text-caption font-medium text-ink-3 lg:text-small",
                  padding,
                  column.align === "end" ? "text-right" : "text-left",
                  index === 0 && frozen,
                )}
              >
                {column.sortValue ? <SortHeader column={column} {...props} /> : column.header}
              </th>
            ))}
          </tr>
        </thead>
        <tbody>
          {rows.map((row, position) => {
            const address = rowLink?.(row);
            const heading = headingAt(section, rows, position);
            return (
              <Fragment key={rowKey(row)}>
                {heading && (
                  <tr>
                    <th
                      scope="rowgroup"
                      colSpan={columns.length}
                      className={cx("border-b border-rule bg-sunken py-2 text-left font-normal", padding)}
                    >
                      {heading}
                    </th>
                  </tr>
                )}
                <tr
                  className={cx("group", address && "cursor-pointer")}
                  onClick={address ? (event) => openRow(event, address) : undefined}
                >
                  {columns.map((column, index) => (
                    <td
                      key={column.key}
                      className={cx(
                        "h-11 border-b border-rule bg-sheet py-2 group-last:border-b-0",
                        padding,
                        address && "group-hover:bg-sunken",
                        column.align === "end" && "whitespace-nowrap text-right",
                        index === 0 && `${frozen} font-medium`,
                      )}
                    >
                      {index === 0 && address ? (
                        <Link to={address} preventScrollReset={opensDialog}>
                          {column.cell(row)}
                        </Link>
                      ) : (
                        column.cell(row)
                      )}
                    </td>
                  ))}
                </tr>
              </Fragment>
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

interface SortHeaderProps<Row> extends Pick<ViewProps<Row>, "sort" | "changeSort" | "isCompact"> {
  column: Column<Row>;
}

function SortHeader<Row>({ column, sort, changeSort, isCompact = false }: SortHeaderProps<Row>) {
  const isActive = sort?.key === column.key;
  // Figures are first wanted from the largest, names from A.
  const descending = isActive ? !sort.descending : column.align === "end";
  // The arrow keeps its place while it is not shown, so that nothing jumps; a compact table has no room for that.
  const hiddenArrow = isCompact ? "hidden" : "opacity-0";
  return (
    <button
      type="button"
      onClick={() => changeSort({ key: column.key, descending })}
      className={cx(
        "inline-flex min-h-11 items-center gap-1 rounded-badge hover:text-ink lg:min-h-9",
        // The arrow stands before the name of a figure: the name itself ends where the figures end
        column.align === "end" && "flex-row-reverse",
        isActive && "font-semibold text-ink",
      )}
    >
      {column.header}
      <Icon
        name={isActive && !sort.descending ? "arrow-up" : "arrow-down"}
        className={cx(isCompact ? "size-3" : "size-3.5", !isActive && hiddenArrow)}
        strokeWidth={2.25}
      />
    </button>
  );
}

function StackedRows<Row>(props: ViewProps<Row>) {
  const { caption, columns, rows, rowKey, rowLink, opensDialog = false, section, sort, changeSort } = props;
  const place = (column: Column<Row>, index: number) => column.phone ?? (index === 0 ? "title" : "detail");
  const at = (wanted: Column<Row>["phone"]) => columns.filter((column, index) => place(column, index) === wanted);
  const [titles, asides, lines, corners, details] = [at("title"), at("aside"), at("line"), at("corner"), at("detail")];
  const [more, actions] = [at("more"), at("actions")];

  return (
    <>
      <PhoneSort columns={columns} sort={sort} changeSort={changeSort} />
      <ul aria-label={caption} className="border-t border-rule">
        {rows.map((row, position) => {
          const address = rowLink?.(row);
          const heading = headingAt(section, rows, position);
          const body = (
            <>
              <div className="flex items-baseline justify-between gap-3">
                <div className="min-w-0 font-semibold">{titles.map((column) => renderCell(column, row))}</div>
                <div className="flex shrink-0 items-baseline gap-2 font-semibold">
                  {asides.map((column) => renderCell(column, row))}
                </div>
              </div>
              {lines.length + corners.length > 0 && (
                <div className="mt-1 flex items-baseline gap-3 text-small text-ink-2">
                  {/* Thin rules between the values; the one at the start of a line is cut off by the container. */}
                  <div className="min-w-0 flex-1 overflow-hidden">
                    <div className="-ml-[11px] flex flex-wrap gap-y-1 *:border-l *:border-rule *:px-2.5 *:leading-4">
                      {lines.map((column) => column.cell(row) !== null && renderCell(column, row))}
                    </div>
                  </div>
                  {corners.map((column) => renderCell(column, row))}
                </div>
              )}
              {at("full").map((column) => renderCell(column, row, "mt-1.5"))}
              {details.length > 0 && <Details columns={details} row={row} className="mt-1.5" />}
            </>
          );
          const content = address ? (
            <Link
              to={address}
              preventScrollReset={opensDialog}
              className="block px-4 py-3 focus-visible:-outline-offset-2 active:bg-sunken"
            >
              {body}
            </Link>
          ) : more.length > 0 ? (
            <details className="group/more">
              <summary className="flex cursor-pointer list-none items-center gap-3 px-4 py-3 focus-visible:-outline-offset-2 active:bg-sunken [&::-webkit-details-marker]:hidden">
                <div className="min-w-0 flex-1">{body}</div>
                <Icon name="chevron-down" className="size-4 text-ink-3 transition-transform group-open/more:rotate-180" />
              </summary>
              <Details columns={more} row={row} className="px-4 pb-3.5" />
            </details>
          ) : (
            <div className="px-4 py-3">{body}</div>
          );
          return (
            <li key={rowKey(row)} className="border-b border-rule last:border-b-0">
              {heading && <div className="border-b border-rule bg-sunken px-4 py-2.5">{heading}</div>}
              {actions.length > 0 ? (
                <div className="flex items-center">
                  <div className="min-w-0 flex-1">{content}</div>
                  <div className="flex shrink-0 pr-1">{actions.map((column) => renderCell(column, row))}</div>
                </div>
              ) : (
                content
              )}
            </li>
          );
        })}
      </ul>
    </>
  );
}

/** Values with the headers of their columns, two in a line. */
function Details<Row>({ columns, row, className }: { columns: readonly Column<Row>[]; row: Row; className: string }) {
  return (
    <dl className={cx("grid grid-cols-2 gap-x-4 gap-y-1 text-small", className)}>
      {columns.map((column) => (
        <div key={column.key} className="flex min-w-0 flex-wrap gap-x-1.5">
          <dt className="text-ink-3">{column.header}</dt>
          <dd className="min-w-0 text-ink">{column.cell(row)}</dd>
        </div>
      ))}
    </dl>
  );
}

function renderCell<Row>(column: Column<Row>, row: Row, className?: string): ReactNode {
  const content = column.cell(row);
  return content === null ? null : (
    <div key={column.key} className={className}>
      {content}
    </div>
  );
}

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
