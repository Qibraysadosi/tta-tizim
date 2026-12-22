import { cx } from "@/lib/cx";
import { formatPhone } from "@/lib/format";

/** Whole numbers only: a masked one ("+998 90 *** ** 67") and a mistyped one cannot be called. */
const CALLABLE = /^\+\d{9,15}$/;

/** Whole or masked. Anything else is what the staff wrote instead of a number: "90 123 (akasi)", "yo'q". */
const NUMBER = /^\+[\d* ]+$/;

/** A number stays in one piece; a text in its place may take several lines like any other text. */
export function PhoneText({ number }: { number: string }) {
  const isNumber = NUMBER.test(number);
  return <span className={cx(isNumber && "whitespace-nowrap")}>{isNumber ? formatPhone(number) : number}</span>;
}

/**
 * A phone number; a tap calls it when the user may see the whole number. The place to tap reaches over the lines above
 * and below. The text itself lies on top of such places: in a list a tap on one number must never call the next.
 */
export function PhoneLink({ number }: { number: string }) {
  if (!CALLABLE.test(number)) return <PhoneText number={number} />;
  return (
    <a
      href={`tel:${number}`}
      className="-my-3 inline-block whitespace-nowrap py-3 font-medium text-accent underline underline-offset-2"
    >
      <span className="relative z-[1]">{formatPhone(number)}</span>
    </a>
  );
}
