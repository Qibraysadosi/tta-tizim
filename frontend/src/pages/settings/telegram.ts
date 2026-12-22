/** How people write a Telegram account, and what the server takes (backend/app/schemas/dictionaries.py, users.py). */

/** "@Aziza_call" and "https://t.me/aziza_call" are the account aziza_call. */
export const cleanUsername = (text: string): string =>
  text
    .trim()
    .replace(/^(?:https?:\/\/)?(?:www\.)?t(?:elegram)?\.me\//i, "")
    .replace(/^@/, "")
    .toLowerCase();

export const isUsername = (username: string): boolean => /^[a-z0-9_]{3,32}$/.test(username);

/** Empty means "none"; the Bot API gives an id at most 52 significant bits. */
export const isTelegramId = (text: string): boolean => {
  const digits = text.trim();
  return digits === "" || (/^[1-9]\d{0,15}$/.test(digits) && Number(digits) < 2 ** 52);
};
