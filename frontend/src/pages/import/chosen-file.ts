/**
 * The file of the latest upload, for "baribir qayta yuklash". It stays in the memory of the tab only: it holds names
 * and phones of people, so it is never written anywhere. After a reload the user chooses the file again.
 */
let latest: { batchId: number; file: File } | null = null;

export function rememberFile(batchId: number, file: File): void {
  latest = { batchId, file };
}

export function fileOf(batchId: number): File | null {
  return latest?.batchId === batchId ? latest.file : null;
}
