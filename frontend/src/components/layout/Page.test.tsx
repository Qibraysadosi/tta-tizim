import { QueryClientProvider } from "@tanstack/react-query";
import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { createBrowserRouter, Link, RouterProvider } from "react-router-dom";
import { afterEach, expect, test } from "vitest";
import { createQueryClient } from "@/api/query";
import { AuthContext } from "@/hooks/useAuth";
import { sampleUser } from "@/test-utils";
import { Page } from "./Page";

const signedIn = {
  state: { status: "signed-in", user: sampleUser("rahbar") },
  signIn: () => Promise.resolve(),
  signOut: () => Promise.resolve(),
  retry: () => undefined,
} as const;

/** The panel with the history of a real browser: whether there is a page to return to is written there. */
function openPanel(address: string) {
  window.history.replaceState(null, "", address);
  const router = createBrowserRouter([
    { path: "/lidlar", element: <Link to="/lidlar/5">Karimova</Link> },
    { path: "/lidlar/:id", element: <Page title="Karimova Nilufar" backTo="/lidlar">{null}</Page> },
  ]);
  render(
    <QueryClientProvider client={createQueryClient()}>
      <AuthContext.Provider value={signedIn}>
        <RouterProvider router={router} />
      </AuthContext.Provider>
    </QueryClientProvider>,
  );
  return () => window.location.pathname + window.location.search;
}

const goBack = () => userEvent.click(screen.getByRole("link", { name: "Orqaga" }));

afterEach(() => window.history.replaceState(null, "", "/"));

test("«Orqaga» returns to the list as it was left", async () => {
  const address = openPanel("/lidlar?q=ali&page=3&course_id=2");
  await userEvent.click(screen.getByRole("link", { name: "Karimova" }));
  expect(address()).toBe("/lidlar/5");
  await goBack();
  expect(await screen.findByRole("link", { name: "Karimova" })).toBeInTheDocument();
  expect(address()).toBe("/lidlar?q=ali&page=3&course_id=2");
});

test("«Orqaga» of a page opened by a link from outside leads to its parent page", async () => {
  const address = openPanel("/lidlar/5");
  await goBack();
  expect(await screen.findByRole("link", { name: "Karimova" })).toBeInTheDocument();
  expect(address()).toBe("/lidlar");
});
