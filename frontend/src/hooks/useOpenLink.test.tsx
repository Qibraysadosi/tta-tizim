import { screen } from "@testing-library/react";
import { expect, test } from "vitest";
import type { User } from "@/api/auth";
import { renderApp } from "@/test-utils";
import { useOpenLink } from "./useOpenLink";

function Links() {
  const open = useOpenLink();
  const links = [
    open("/lidlar", { status: "keladi" }),
    open("/voronka"),
    open("/import"),
    open("/sozlamalar/tanilmaganlar"),
    open("/yoq-sahifa"),
  ];
  return <p>{links.map((link) => link ?? "—").join(" ")}</p>;
}

test.each<[User["role"], string]>([
  ["operator", "/lidlar?period=30d&status=keladi — — — —"],
  ["rahbar", "/lidlar?period=30d&status=keladi /voronka?period=30d — — —"],
  [
    "admin",
    "/lidlar?period=30d&status=keladi /voronka?period=30d /import?period=30d /sozlamalar/tanilmaganlar?period=30d —",
  ],
])("%s gets a link only to pages that will open", (role, links) => {
  renderApp(<Links />, { at: "/?period=30d&page=3", role });
  expect(screen.getByRole("paragraph")).toHaveTextContent(links);
});
