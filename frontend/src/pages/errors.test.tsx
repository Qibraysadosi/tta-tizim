/** What pages 2-7 say when the server cannot answer: what is wrong and a way to ask again, never "nothing here". */
import { screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import type { ReactElement } from "react";
import { Route, Routes } from "react-router-dom";
import { afterEach, beforeEach, expect, test, vi } from "vitest";
import { renderApp } from "@/test-utils";
import FunnelPage from "./FunnelPage";
import GroupPage from "./groups/GroupPage";
import GroupsPage from "./GroupsPage";
import HomePage from "./HomePage";
import LeadPage from "./leads/LeadPage";
import LeadsPage from "./LeadsPage";
import OperatorPage from "./operators/OperatorPage";
import { meta, NOW } from "./operators/sample";
import OperatorsPage from "./OperatorsPage";
import VouchersPage from "./VouchersPage";

beforeEach(() => vi.setSystemTime(NOW));
afterEach(() => {
  vi.useRealTimers();
  vi.unstubAllGlobals();
});

/** Pages whose address says what they are about. */
const byId = (path: string, page: ReactElement) => (
  <Routes>
    <Route path={path} element={page} />
  </Routes>
);

test.each<[address: string, question: string, page: ReactElement]>([
  ["/", "/api/overview?", <HomePage />],
  ["/lidlar", "/api/leads?", <LeadsPage />],
  ["/lidlar/7", "/api/leads/7", byId("/lidlar/:id", <LeadPage />)],
  ["/operatorlar", "/api/operators?", <OperatorsPage />],
  ["/operatorlar/1", "/api/operators?", byId("/operatorlar/:id", <OperatorPage />)],
  ["/voronka", "/api/funnel?", <FunnelPage />],
  ["/vaucher", "/api/matching?", <VouchersPage />],
  ["/guruhlar", "/api/groups?", <GroupsPage />],
  ["/guruhlar/25", "/api/groups/25", byId("/guruhlar/:id", <GroupPage />)],
])("%s", async (address, question, page) => {
  const asked: string[] = [];
  vi.stubGlobal("fetch", (path: string) => {
    asked.push(path);
    return Promise.resolve(path === "/api/meta" ? Response.json(meta) : new Response("", { status: 500 }));
  });
  const timesAsked = () => asked.filter((path) => path.startsWith(question)).length;

  renderApp(page, { at: address });
  const [error] = await screen.findAllByRole("alert");
  if (!error) throw new Error("no error on the page");
  expect(error).toHaveTextContent(/^Ma'lumotni yuklab bo'lmadiServerda xatolik yuz berdi\./);
  // Neither an empty list nor the advice to change the filters
  expect(screen.queryByRole("heading", { name: /yo'q|topilmadi|yuklanmagan/ })).not.toBeInTheDocument();

  const before = timesAsked();
  await userEvent.click(within(error).getByRole("button", { name: "Qayta urinish" }));
  expect(timesAsked()).toBe(before + 1);
});
