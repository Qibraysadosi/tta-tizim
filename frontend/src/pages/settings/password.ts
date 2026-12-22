/** Without letters and digits that are easily mistaken when a password is read out: 0 and o, 1, l and i. */
const ALPHABET = "abcdefghjkmnpqrstuvwxyz23456789";
const GROUPS = 3;
const GROUP_LENGTH = 4;

/** Every sign is equally likely: numbers beyond the last whole multiple of the alphabet are drawn again. */
function randomSign(): string {
  const limit = 256 - (256 % ALPHABET.length);
  const [byte = 255] = crypto.getRandomValues(new Uint8Array(1));
  return byte < limit ? ALPHABET.charAt(byte % ALPHABET.length) : randomSign();
}

/** "kd7m-xq4p-w9te": long enough for nobody to guess and short enough to type on a phone (59 bits). */
export const makePassword = (): string =>
  Array.from({ length: GROUPS }, () => Array.from({ length: GROUP_LENGTH }, randomSign).join("")).join("-");
