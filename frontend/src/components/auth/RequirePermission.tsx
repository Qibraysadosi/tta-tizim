import { Outlet } from "react-router-dom";
import type { Permission } from "@/api/auth";
import { useCan } from "@/hooks/useAuth";
import ForbiddenPage from "@/pages/ForbiddenPage";

/** Layout route that explains a closed page instead of showing it. The data itself is protected by the API. */
export function RequirePermission({ anyOf }: { anyOf: readonly Permission[] }) {
  return useCan()(...anyOf) ? <Outlet /> : <ForbiddenPage />;
}
