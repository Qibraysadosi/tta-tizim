/** Page 7, Guruhlar va davomat: four lists, the reasons in words, and the page of one group. */
import type { Page } from "@playwright/test";
import type { components } from "../../src/api/schema";
import { expect, isPhone, signIn, test } from "../support/demo";
import { cutTables } from "../support/leads";
import { saveScreenshot } from "../support/screenshot";

type Schemas = components["schemas"];
type GroupPage = Schemas["GroupPage"];
type StudentPage = Schemas["StudentPage"];

const RISK = "mark=impossible&mark=pace";

const figures = (page: Page) =>
  page
    .getByRole("group", { name: "Qaysi ro'yxatni ko'rsatish" })
    .locator("label > span:first-of-type")
    .evaluateAll((spans) => spans.map((span) => Number(span.textContent.replace(/\s/g, ""))));

const tab = (page: Page, name: string) => page.getByRole("radio", { name: new RegExp(`${name}$`) });

/** The names in a list of students, in their order. */
const names = (page: Page, list: string) =>
  isPhone()
    ? page.getByRole("list", { name: list }).locator("li > div:last-child > div:first-child > div:first-child").allTextContents()
    : page.getByRole("table", { name: list }).locator("tbody td:first-child").allTextContents();

test("the four figures are those of the API, and a group opens with all its students", async ({ page }) => {
  const api = await signIn(page, "rahbar");
  const active = await api.get<GroupPage>("/api/groups?progress=active");
  const finished = await api.get<GroupPage>("/api/groups?progress=finished");
  const { counts } = await api.get<StudentPage>("/api/groups/exam");
  if (!counts) throw new Error("the demo database has no attendance");
  await page.goto("/guruhlar");
  const expected = [active.total, finished.total, counts.not_admitted, counts.impossible + counts.pace];
  await expect.poll(() => figures(page)).toEqual(expected);

  await tab(page, "Tugagan guruhlar").check();
  await expect(page).toHaveURL(/progress=finished/);
  const [group] = finished.items;
  if (!group) throw new Error("the demo database has no finished group");
  await page.getByRole("link", { name: new RegExp(`^${group.code} `) }).click();

  await expect(page).toHaveURL(`/guruhlar/${group.id}`);
  await expect(page.getByRole("heading", { level: 1 })).toHaveText(`${group.code} ${group.course?.name ?? ""}`.trim());
  const { students } = await api.get<Schemas["GroupDetail"]>(`/api/groups/${group.id}`);
  const shown = await names(page, "O'quvchilar");
  expect([...shown].sort()).toEqual(students.map(({ full_name }) => full_name).sort());
  // The fewest hours stand on top: these are the people the page is opened for
  const fewest = Math.min(...students.map(({ attended_hours }) => attended_hours));
  expect(students.filter((one) => one.attended_hours === fewest).map((one) => one.full_name)).toContain(shown[0]);

  await page.getByRole("link", { name: "Orqaga" }).click();
  await expect(tab(page, "Tugagan guruhlar")).toBeChecked();
});

test("who is not admitted, group by group, with the hours that are missing", async ({ page }) => {
  const api = await signIn(page, "rahbar");
  const { items, limits } = await api.get<StudentPage>("/api/groups/exam?mark=not_admitted&page_size=200");
  const [first] = items;
  if (!first) throw new Error("the demo data has nobody who is not admitted");
  await page.goto("/guruhlar?mark=not_admitted");
  await expect(tab(page, "Imtihonga qo'yilmaydi")).toBeChecked();
  const hours = (value: number) => String(value).replace(".", ",");
  const reasons = page.getByText(new RegExp(`^${hours(limits.min_attendance_hours)} soat kerak edi, `));
  await expect(reasons).toHaveCount(items.length);
  expect(await names(page, "Imtihonga qo'yilmaydi")).toEqual(items.map(({ full_name }) => full_name));

  const missing = hours(limits.min_attendance_hours - first.attended_hours);
  await expect(reasons.first()).toContainText(` ${missing} soat yetmadi.`);
  await expect(page.getByRole("link", { name: new RegExp(`^${first.group.code}`) })).toHaveAttribute(
    "href",
    `/guruhlar/${first.group.id}`,
  );
});

test("those at risk are narrowed by a chip, by course, and widened to old groups", async ({ page }) => {
  const api = await signIn(page, "rahbar");
  await page.goto("/guruhlar");
  await tab(page, "Xavf ostida").check();
  await expect(page).toHaveURL(new RegExp(RISK));
  const { counts, items: all } = await api.get<StudentPage>(`/api/groups/exam?${RISK}&page_size=200`);

  // The groups with the fewest lessons left stand first
  const byLessons = [...all].sort((a, b) => b.held_hours - a.held_hours).map(({ full_name }) => full_name);
  await expect.poll(() => names(page, "Xavf ostida")).toEqual(byLessons);

  await page.getByRole("button", { name: `Imkonsiz: ${counts?.impossible}` }).click();
  await expect(page).toHaveURL(/\?mark=impossible$/);
  await expect(page.getByText(/^Qolgan .+ soatga kelsa ham .+ soat bo'ladi\.$/)).toHaveCount(counts?.impossible ?? 0);
  await expect(page.getByText(/^Shu sur'atda .+ soat bo'ladi/)).toHaveCount(0);

  const old = await api.get<StudentPage>("/api/groups/exam?all_groups=true");
  await tab(page, "Imtihonga qo'yilmaydi").check();
  await page.getByRole("button", { name: "Eski guruhlar ham" }).click();
  await expect(page).toHaveURL(/all_groups=true/);
  await expect.poll(async () => (await figures(page))[2]).toBe(old.counts?.not_admitted);

  const { items } = await api.get<GroupPage>("/api/groups?progress=active");
  const course = items.find((group) => group.course)?.course;
  if (!course) throw new Error("the demo database has no group with a known course");
  await page.goto(`/guruhlar?course_id=${course.id}`);
  const narrowed = await api.get<GroupPage>(`/api/groups?progress=active&course_id=${course.id}`);
  await expect.poll(async () => (await figures(page))[0]).toBe(narrowed.total);
});

test("on a computer no column is cut off: the reason stands in the last one", async ({ page }) => {
  test.skip(isPhone(), "a phone has blocks instead of tables");
  const api = await signIn(page, "rahbar");
  const { items } = await api.get<GroupPage>("/api/groups?progress=active");
  const group = items.find(({ problems }) => problems && problems.impossible + problems.pace > 0) ?? items[0];
  for (const width of [1024, 1152, 1280]) {
    await page.setViewportSize({ width, height: 800 });
    await page.goto(`/guruhlar/${group?.id}`);
    await expect(page.getByRole("main").getByRole("table")).toBeVisible();
    expect(await cutTables(page), `${width} px`).toEqual([]);
  }
});

test("an unknown group leads back to the list", async ({ page }) => {
  await signIn(page, "rahbar");
  await page.goto("/guruhlar/999999");
  await expect(page.getByRole("heading", { name: "Bunday guruh topilmadi" })).toBeVisible();
  await page.getByRole("link", { name: "Guruhlar ro'yxati" }).click();
  await expect(tab(page, "O'qiyotgan guruhlar")).toBeChecked();
});

test("the pages are closed to operators", async ({ page }) => {
  await signIn(page, "operator");
  for (const address of ["/guruhlar", "/guruhlar/1"]) {
    await page.goto(address);
    await expect(page.getByRole("heading", { name: "Bu sahifaga ruxsat yo'q" })).toBeVisible();
  }
});

test.describe("pictures", () => {
  test.skip(!process.env.E2E_SHOTS, "docs/skrinshotlar is only written on request: E2E_SHOTS=1");

  for (const [colorScheme, suffix] of [["light", ""], ["dark", "-qorongi"]] as const) {
    test(`07 guruhlar${suffix}`, async ({ page }) => {
      test.skip(colorScheme === "dark" && !isPhone(), "one dark picture is enough");
      await page.emulateMedia({ colorScheme });
      const api = await signIn(page, "rahbar");
      const shoot = async (address: string, name: string) => {
        await page.goto(address);
        await expect(page.getByText(/soat|kun qoldi/).filter({ visible: true }).first()).toBeVisible();
        await page.waitForLoadState("networkidle");
        await saveScreenshot(page, name);
      };
      if (colorScheme === "dark") {
        await shoot("/guruhlar?mark=not_admitted", "07-guruhlar-qoyilmaydi-qorongi");
        return;
      }
      await shoot("/guruhlar", "07-guruhlar");
      await shoot("/guruhlar?mark=not_admitted", "07-guruhlar-qoyilmaydi");
      await shoot(`/guruhlar?${RISK}`, "07-guruhlar-xavf-ostida");

      // The group with the most trouble shows the most: both ways to be at risk, or a long list
      const { items } = await api.get<GroupPage>("/api/groups?progress=active");
      const trouble = ({ problems }: GroupPage["items"][number]) =>
        problems ? Math.min(problems.impossible, 1) * 100 + Math.min(problems.pace, 1) * 50 + problems.impossible : 0;
      const group = [...items].sort((a, b) => trouble(b) - trouble(a))[0];
      if (group) await shoot(`/guruhlar/${group.id}`, "07-guruh");
    });
  }
});
