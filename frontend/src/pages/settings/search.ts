/** Letters that people write in several ways: "o'" and "o", "x" and "h" would otherwise hide what they look for. */
export const simplify = (text: string): string =>
  text
    .toLowerCase()
    .replace(/[ʻʼ‘’`´']/g, "")
    .replace(/x/g, "h")
    .replace(/\s+/g, " ")
    .trim();

interface Named {
  name: string;
  name_cyr?: string;
  aliases: readonly string[];
}

/** Is the text a part of the name or of one of the spellings? */
export function matchesSearch({ name, name_cyr = "", aliases }: Named, text: string): boolean {
  const wanted = simplify(text);
  return !wanted || [name, name_cyr, ...aliases].some((spelling) => simplify(spelling).includes(wanted));
}
