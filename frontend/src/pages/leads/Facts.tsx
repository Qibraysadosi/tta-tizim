import { Fragment, type ReactNode } from "react";

/** Names and values one under another, like the lines of a form. */
export function Facts({ items }: { items: readonly (readonly [name: string, value: ReactNode])[] }) {
  return (
    <dl className="grid grid-cols-[auto_minmax(0,1fr)] items-baseline gap-x-5 gap-y-2.5">
      {items.map(([name, value]) => (
        <Fragment key={name}>
          <dt className="text-small text-ink-3">{name}</dt>
          <dd className="min-w-0">{value}</dd>
        </Fragment>
      ))}
    </dl>
  );
}
