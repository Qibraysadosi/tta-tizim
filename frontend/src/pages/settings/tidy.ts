/**
 * A name as it should be stored. Copied from two cells of a table it brings a tab along, which the server refuses, or
 * double spaces, which make it another name.
 */
export const tidy = (text: string): string => text.replace(/\s+/g, " ").trim();
