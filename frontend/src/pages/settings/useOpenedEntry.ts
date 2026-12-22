import { NavigationType, useNavigate, useNavigationType } from "react-router-dom";
import { usePageParams } from "@/hooks/usePageParams";

/** `?id=new` opens the form of a new entry. */
export const NEW = "new";

/**
 * The entry that is open in a window over its list: `?id=12` or `?id=new`. It stands in the address, so "back" of the
 * phone closes the window instead of leaving the page.
 */
export function useOpenedEntry() {
  const [params, change] = usePageParams();
  const navigate = useNavigate();
  const wasOpenedHere = useNavigationType() === NavigationType.Push;
  const id = params.get("id");
  const search = (next: string) => {
    const copy = new URLSearchParams(params);
    copy.set("id", next);
    return `?${copy.toString()}`;
  };
  return {
    id,
    linkTo: search,
    open: (next: string) => void navigate(search(next), { preventScrollReset: true }),
    close: () => {
      if (!id) return;
      if (wasOpenedHere) void navigate(-1);
      else change({ id: null });
    },
  };
}
