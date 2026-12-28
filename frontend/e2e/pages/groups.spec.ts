/** Page 7, Guruhlar va davomat: its lists, the reasons in words, and the page of one group. */
import type { Page } from "@playwright/test";
import type { components } from "../../src/api/schema";
import { expect, isPhone, signIn, test } from "../support/demo";
import { cutTables, expectFitsNarrowPhone } from "../support/leads";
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

/** The names in a list of students, in their order. The phone stands under the name. */
const names = (page: Page, list: string) =>
  isPhone()
    ? page
        .getByRole("list", { name: list })
        .locator("li > div:last-child > div:first-child > div:first-child > div > span:first-child")
        .allTextContents()
    : page.getByRole("table", { name: list }).locator("tbody td:first-child > span:first-child").allTextContents();

test("the figures are those of the API, and a group opens with all its students", async ({ page }) => {
  const api = await signIn(page, "rahbar");
  const active = await api.get<GroupPage>("/api/groups?progress=active");
  const finished = await api.get<GroupPage>("/api/groups?progress=finished");
  const { counts } = await api.get<StudentPage>("/api/groups/exam");
  if (!counts) throw new Error("the demo database has no attendance");
  expect(active.counts).toMatchObject({ active: active.total, finished: finished.total });
  await page.goto("/guruhlar");
  const { unknown } = active.counts; // this list is only there when it has something in it
  const groups = [active.total, finished.total, ...(unknown > 0 ? [unknown] : [])];
  await expect.poll(() => figures(page)).toEqual([...groups, counts.not_admitted, counts.impossible + counts.pace]);

  // Running groups in the order of the API: the one that ends soonest needs somebody first
  const codes = active.items.map(({ code }) => code);
  const list = page.getByRole("main").getByRole("link", { name: /^\S+-\d+ / });
  await expect.poll(async () => (await list.allInnerTexts()).map((text) => text.split(/\s/)[0])).toEqual(codes);
  const ends = active.items.flatMap(({ ends_on: day, days_left: left }) => (day && left !== null && left >= -14 ? [day] : []));
  expect(ends).toEqual([...ends].sort());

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
  const fewest = Math.min(...students.map(({ attended_hours }) => attended_hours ?? 0));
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

  const missing = hours(first.missing_hours ?? 0);
  await expect(reasons.first()).toContainText(` ${missing} soat yetmadi.`);
  await expect(page.getByRole("link", { name: new RegExp(`^${first.group.code}`) })).toHaveAttribute(
    "href",
    `/guruhlar/${first.group.id}`,
  );
});

test("whoever has a problem can be called from the list and from the page of the group", async ({ page }) => {
  const api = await signIn(page, "rahbar");
  const { items } = await api.get<StudentPage>("/api/groups/exam?mark=not_admitted&page_size=200");
  const [first] = items;
  if (!first) throw new Error("the demo data has nobody who is not admitted");
  const { students } = await api.get<Schemas["GroupDetail"]>(`/api/groups/${first.group.id}`);
  const links = page.getByRole("main").locator('a[href^="tel:"]');
  for (const [address, people] of [
    ["/guruhlar?mark=not_admitted", items],
    [`/guruhlar/${first.group.id}`, students],
  ] as const) {
    const numbers = people.flatMap(({ phones }) => phones.slice(0, 1).map((number) => `tel:${number}`));
    expect(numbers.length).toBeGreaterThan(0);
    await page.goto(address);
    await expect(links).toHaveCount(numbers.length);
    // The page of a group sorts its students by hours
    const shown = await links.evaluateAll((all) => all.map((link) => link.getAttribute("href")));
    expect(shown.sort()).toEqual(numbers.sort());
    if (isPhone()) await expectFitsNarrowPhone(page);
  }
});

test("those at risk are narrowed by a chip, by course, and widened to old groups", async ({ page }) => {
  const api = await signIn(page, "rahbar");
  await page.goto("/guruhlar");
  await tab(page, "Xavf ostida").check();
  await expect(page).toHaveURL(new RegExp(RISK));
  const { counts, items: all } = await api.get<StudentPage>(`/api/groups/exam?${RISK}&page_size=200`);

  await expect.poll(() => names(page, "Xavf ostida")).toEqual(all.map(({ full_name }) => full_name));

  await page.getByRole("button", { name: `Imkonsiz: ${counts?.impossible}` }).click();
  await expect(page).toHaveURL(/\?mark=impossible$/);
  await expect(page.getByText(/^Qolgan .+ soatga kelsa ham .+ soat bo'ladi\.$/)).toHaveCount(counts?.impossible ?? 0);
  await expect(page.getByText(/^Shu sur'atda .+ soat bo'ladi/)).toHaveCount(0);

  const old = await api.get<StudentPage>("/api/groups/exam?all_groups=true");
  await tab(page, "Imtihonga qo'yilmaydi").check();
  await page.getByRole("button", { name: "Eski guruhlar ham" }).click();
  await expect(page).toHaveURL(/all_groups=true/);
  await expect.poll(async () => (await figures(page)).at(-2)).toBe(old.counts?.not_admitted);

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
