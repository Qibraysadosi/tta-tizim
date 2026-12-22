import { type ComponentProps, useState } from "react";
import { TextField } from "./fields";

interface NumberFieldProps extends Omit<ComponentProps<typeof TextField>, "value" | "onChange" | "type" | "inputMode"> {
  value: number;
  /** Gets NaN for a text that is no number: the form decides what to say. */
  onChange: (value: number) => void;
}

/** "2,5" and "2.5" are the same; an empty field and a word are no number. */
function parse(text: string): number {
  const plain = text.trim().replace(/\s/g, "").replace(",", ".");
  return /^\d+(\.\d+)?$/.test(plain) ? Number(plain) : NaN;
}

const print = (value: number) => (Number.isNaN(value) ? "" : String(value).replace(".", ","));

/**
 * A number typed with the keyboard of the phone. The field keeps the text as it is typed; a value from outside, such as
 * the stored one after "bekor qilish", replaces it.
 */
export function NumberField({ value, onChange, className = "!w-28", ...rest }: NumberFieldProps) {
  const [text, setText] = useState(() => print(value));
  const [known, setKnown] = useState(value);
  if (!Object.is(known, value)) {
    setKnown(value);
    if (!Object.is(parse(text), value)) setText(print(value));
  }
  return (
    <TextField
      {...rest}
      inputMode="decimal"
      autoComplete="off"
      className={className}
      value={text}
      onChange={(event) => {
        const typed = event.target.value;
        setText(typed);
        const next = parse(typed);
        setKnown(next);
        onChange(next);
      }}
    />
  );
}
