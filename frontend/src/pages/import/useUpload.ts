import { type Query, useQueryClient } from "@tanstack/react-query";
import { useCallback, useEffect, useRef, useState } from "react";
import { useNavigate } from "react-router-dom";
import { uploadForm } from "@/api/client";
import type { ImportKind } from "@/api/meta";
import type { Schema } from "@/api/types";
import { useLeaveGuard } from "@/hooks/useLeaveGuard";
import { IMPORTS } from "./api";
import { rememberFile } from "./chosen-file";

export type UploadState =
  | { status: "idle" }
  /** `share` is how much of the file has been sent; at 1 the server is still looking into it. */
  | { status: "sending"; file: File; share: number }
  /** With what the file was sent, so that another attempt asks for the same. */
  | { status: "failed"; file: File; options: UploadOptions; error: unknown };

export interface UploadOptions {
  /** Import the file although it is in the database already. */
  force?: boolean;
  /** Ask for the columns again although they are known. */
  remap?: boolean;
  /** Where the wizard opens then: at the columns, or at the question whether the file is the whole list. */
  step?: "columns" | "questions";
  /** What the file is, when an earlier import has told it: nobody should be asked for that once more. */
  kind?: ImportKind;
}

const isAboutImports = { predicate: ({ queryKey }: Query) => String(queryKey[0]).startsWith(IMPORTS) };

/** Sends a file and opens the page of its import, where the questions about it are asked and the result appears. */
export function useUpload() {
  const [state, setState] = useState<UploadState>({ status: "idle" });
  const controller = useRef<AbortController | null>(null);
  const guard = useLeaveGuard(state.status === "sending");
  const { release } = guard;
  const queryClient = useQueryClient();
  const navigate = useNavigate();

  useEffect(() => () => controller.current?.abort(), []);

  const start = useCallback(
    async (file: File, options: UploadOptions = {}) => {
      const { force = false, remap = false, step = "columns", kind } = options;
      controller.current?.abort();
      const upload = new AbortController();
      controller.current = upload;
      setState({ status: "sending", file, share: 0 });

      const form = new FormData();
      form.append("file", file);
      if (force) form.append("force", "true");
      if (remap) form.append("remap", "true");
      if (kind) form.append("kind", kind);
      try {
        const batch = await uploadForm<Schema<"ImportUploadOut">>(IMPORTS, form, {
          signal: upload.signal,
          onProgress: (share) => {
            if (!upload.signal.aborted) setState({ status: "sending", file, share });
          },
        });
        if (upload.signal.aborted) return;
        rememberFile(batch.id, file);
        // A list that is still on its way was read before the file was there, and would pass for a new one.
        await queryClient.cancelQueries(isAboutImports);
        void queryClient.invalidateQueries(isAboutImports);
        release();
        await navigate(`/import/${batch.id}${batch.duplicate ? "?duplicate=1" : remap ? `?step=${step}` : ""}`);
        // The page of this very import may be the one that is open: then nothing takes the place of the progress.
        setState({ status: "idle" });
      } catch (error) {
        if (upload.signal.aborted) return;
        setState({ status: "failed", file, options, error });
      }
    },
    [navigate, queryClient, release],
  );

  const cancel = useCallback(() => {
    controller.current?.abort();
    setState({ status: "idle" });
  }, []);

  return { state, start, cancel, blocker: guard.blocker };
}

export type Uploading = ReturnType<typeof useUpload>;
