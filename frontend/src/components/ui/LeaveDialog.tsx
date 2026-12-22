import type { Blocker } from "react-router-dom";
import { Button } from "./Button";
import { Dialog } from "./Dialog";

interface LeaveDialogProps {
  blocker: Blocker;
  title: string;
  text: string;
  /** What staying means: "Sahifada qolish". */
  stay: string;
  /** What leaving means: "Saqlamasdan chiqish". */
  leave: string;
}

/** The question of `useLeaveGuard`. Closing the window in any other way means staying. */
export function LeaveDialog({ blocker, title, text, stay, leave }: LeaveDialogProps) {
  const isBlocked = blocker.state === "blocked";
  return (
    <Dialog
      open={isBlocked}
      onClose={() => blocker.reset?.()}
      title={title}
      footer={
        <>
          <Button className="flex-1" onClick={() => blocker.proceed?.()}>
            {leave}
          </Button>
          <Button variant="primary" className="flex-1" data-autofocus onClick={() => blocker.reset?.()}>
            {stay}
          </Button>
        </>
      }
    >
      <p className="px-4 py-4 text-ink-2 sm:px-5">{text}</p>
    </Dialog>
  );
}
