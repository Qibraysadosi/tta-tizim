import { act, fireEvent, screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { useState } from "react";
import { Link } from "react-router-dom";
import { beforeEach, describe, expect, test, vi } from "vitest";
import { api } from "@/api/client";
import { ApiError } from "@/api/errors";
import { NumberField } from "@/components/ui/NumberField";
import { Toaster } from "@/components/ui/Toaster";
import { dismissToast, getToasts } from "@/lib/toast";
import { renderApp } from "@/test-utils";
import type { AppSettings, Course, Organization, Recalculation } from "./api";
import { type AuditEntry, describeAudit } from "./audit";
import { STANDARD_WORDS } from "./card-words";
import CardsPage from "./CardsPage";
import CoursesPage from "./CoursesPage";
import MatchingPage from "./MatchingPage";
import OrganizationPage from "./OrganizationPage";
import { makePassword } from "./password";
import { problemText } from "./problems";
import ReactionsPage from "./ReactionsPage";
import { RecalculationNotice } from "./RecalculationNotice";
import { matchesSearch } from "./search";
import { ShownOnce } from "./ShownOnce";
import { cleanUsername, isTelegramId, isUsername } from "./telegram";
import TokensPage from "./TokensPage";
import UsersPage from "./UsersPage";
import { WordList } from "./WordList";
import WorkPage from "./WorkPage";

const settings = {
  matching: {
    added_since: "2026-08-01",
    voucher_since: "2026-07-15",
    q3_enabled: true,
    q3_only_incomplete: false,
    all_institutions: false,
    exact_threshold: 0.95,
    check_threshold: 0.88,
  },
  work: { days: [0, 1, 2, 3, 4, 5], start: "09:00:00", end: "18:00:00" },
  leads: { neglect_hours: 3, min_age: 17 },
} as unknown as AppSettings;

const idle: Recalculation = { status: "idle", changes: [], started_at: null, finished_at: null, error: null };

const DATA = { "/api/settings": settings, "/api/settings/recalculation": idle };

/** Everything that is read again after a change is answered from here. */
const answers = new Map<string, unknown>();
beforeEach(() => {
  for (const { id } of getToasts()) dismissToast(id);
  answers.clear();
  for (const [path, answer] of Object.entries(DATA)) answers.set(path, answer);
  vi.spyOn(api, "get").mockImplementation((path) =>
    answers.has(path) ? Promise.resolve(answers.get(path) as never) : Promise.reject(new ApiError(404, "not_found")),
  );
});

/** Card words of a new panel, some of them changed. */
const withCards = (changed: Partial<AppSettings["cards"]>) => ({
  ...DATA,
  "/api/settings": { ...settings, cards: { ...STANDARD_WORDS, ...changed } },
});

const refused = (problems: unknown) => new ApiError(422, "settings_invalid", { problems });

describe("a page of settings", () => {
  test("saves only what was changed and says so", async () => {
    const user = userEvent.setup();
    const put = vi.spyOn(api, "put").mockImplementation((_path, body) =>
      Promise.resolve({ ...settings, leads: { ...settings.leads, ...(body as object) } } as never),
    );
    renderApp(
      <>
        <WorkPage />
        <Toaster />
      </>,
      { role: "admin", data: DATA },
    );
    expect(screen.queryByText("Saqlanmagan o'zgarishlar bor")).toBeNull();
    const hours = screen.getByLabelText("Necha ish soatidan keyin qarovsiz sanalsin");
    await user.clear(hours);
    await user.type(hours, "2,5");
    await user.click(screen.getByRole("button", { name: "Saqlash" }));
    expect(put).toHaveBeenCalledExactlyOnceWith("/api/settings/leads", { neglect_hours: 2.5 });
    expect(await screen.findByText("Saqlandi.")).toBeInTheDocument();
    await waitFor(() => expect(screen.queryByText("Saqlanmagan o'zgarishlar bor")).toBeNull());
  });

  test("a word instead of a number is not sent; a refused value is explained beside its field", async () => {
    const user = userEvent.setup();
    const put = vi.spyOn(api, "put");
    renderApp(<WorkPage />, { role: "admin", data: DATA });
    const hours = screen.getByLabelText("Necha ish soatidan keyin qarovsiz sanalsin");
    await user.clear(hours);
    await user.type(hours, "uch");
    await user.click(screen.getByRole("button", { name: "Saqlash" }));
    expect(screen.getByText("Son yozing.")).toBeInTheDocument();
    expect(put).not.toHaveBeenCalled();

    await user.clear(hours);
    await user.type(hours, "300");
    put.mockRejectedValue(refused([{ field: "neglect_hours", code: "less_than_equal", params: { le: 240 } }]));
    await user.click(screen.getByRole("button", { name: "Saqlash" }));
    expect(await screen.findByText("240 dan katta bo'lmasin.")).toBeInTheDocument();
    expect(hours).toHaveAttribute("aria-invalid", "true");
    // The refusal is about this value: the text goes when the value changes.
    await user.type(hours, "{backspace}");
    expect(screen.queryByText("240 dan katta bo'lmasin.")).toBeNull();
  });

  test("thresholds are shown and refused in per cent, and stored as shares", async () => {
    const user = userEvent.setup();
    const put = vi
      .spyOn(api, "put")
      .mockRejectedValue(refused([{ field: "check_threshold", code: "greater_than_equal", params: { ge: 0.85 } }]));
    renderApp(<MatchingPage />, { role: "admin", data: DATA });
    await user.click(screen.getByText("O'xshashlik chegaralari"));
    const check = screen.getByLabelText("«Tekshirib ko'ring» uchun o'xshashlik");
    expect(check).toHaveValue("88");
    await user.clear(check);
    await user.type(check, "80");
    await user.click(screen.getByRole("button", { name: "Saqlash" }));
    expect(put).toHaveBeenCalledExactlyOnceWith("/api/settings/matching", { check_threshold: 0.8 });
    expect(await screen.findByText("85 dan kichik bo'lmasin.")).toBeInTheDocument();
    // The refusal goes with the next key, the field that is being corrected does not.
    await user.type(check, "{backspace}");
    expect(screen.queryByText("85 dan kichik bo'lmasin.")).toBeNull();
    expect(check.closest("details")).toHaveAttribute("open");
  });

  test("a list of card words cannot be emptied: the leads that were read before would lose that field", async () => {
    const user = userEvent.setup();
    const put = vi.spyOn(api, "put").mockReset();
    renderApp(<CardsPage />, { role: "admin", data: withCards({ name: ["ism"] }) });
    await user.click(screen.getByRole("button", { name: "«ism» yozuvini olib tashlash" }));
    await user.click(screen.getByRole("button", { name: "Saqlash" }));
    expect(screen.getByText(/^Kamida bitta so'z qolsin/)).toBeInTheDocument();
    expect(put).not.toHaveBeenCalled();
  });

  test("a spoiled list of card words is taken back to the standard one, and only that list is sent", async () => {
    const user = userEvent.setup();
    const put = vi.spyOn(api, "put").mockReset().mockResolvedValue(withCards({})["/api/settings"]);
    renderApp(<CardsPage />, { role: "admin", data: withCards({ age: ["yil", "yosh"] }) });
    // Offered only where there is something to take back.
    const back = screen.getByRole("button", { name: /standart so'zlarga qaytarish$/i });
    expect(back).toHaveAccessibleName("«Yosh»: standart so'zlarga qaytarish");
    back.focus();
    await user.keyboard("{Enter}");
    expect(back).not.toBeInTheDocument();
    expect(screen.getByRole("textbox", { name: "Yosh" })).toHaveFocus();
    await user.click(screen.getByRole("button", { name: "Saqlash" }));
    expect(put).toHaveBeenCalledExactlyOnceWith("/api/settings/cards", { age: ["yosh", "возраст", "age"] });
    // Which leads follow, and which do not
    expect(screen.getByText(/^Saqlaganingizdan keyin .* «Baribir qayta yuklash»ni bosing\.$/)).toBeInTheDocument();
  });

  test("the name of the centre: what somebody else has changed meanwhile is not sent", async () => {
    const centre: Organization = { id: 1, name: "Namuna markazi", short_name: "NM", aliases: ["namuna ntm"] };
    answers.set("/api/settings/organizations", [centre]);
    const patch = vi.spyOn(api, "patch").mockReset().mockResolvedValue({ ...centre, short_name: "Namuna" });
    const user = userEvent.setup();
    renderApp(<OrganizationPage />, { role: "admin" });
    const short = await screen.findByRole("textbox", { name: "Qisqa nomi" });
    await user.clear(short);
    await user.type(short, " Namuna ");
    await user.click(screen.getByRole("button", { name: "Saqlash" }));
    expect(patch).toHaveBeenCalledExactlyOnceWith("/api/settings/organizations/1", { short_name: "Namuna" });
  });

  test("a digit under a key cap is a reaction, a digit is none", async () => {
    const status_map = { reactions: {}, priority: [] };
    const user = userEvent.setup();
    renderApp(<ReactionsPage />, { role: "admin", data: { ...DATA, "/api/settings": { ...settings, status_map } } });
    const field = screen.getByRole("textbox", { name: "Yangi reaksiya" });
    await user.type(field, "1{enter}");
    expect(screen.getByText(/^Bu reaksiya emas/)).toBeInTheDocument();
    await user.clear(field);
    await user.type(field, "1\uFE0F\u20E3{enter}");
    expect(screen.getByRole("combobox", { name: "1\uFE0F\u20E3 reaksiyasining ma'nosi" })).toBeInTheDocument();
  });

  test("a date that nobody can have meant is refused with the limit in words of time", () => {
    const problem = { field: "added_since", code: "greater_than_equal", params: { ge: "2020-01-01" } };
    expect(problemText(problem)).toBe("Sana 01.01.2020 dan oldin bo'lmasin.");
    expect(problemText({ ...problem, code: "less_than_equal", params: { le: "2099-12-31" } })).toBe(
      "Sana 31.12.2099 dan keyin bo'lmasin.",
    );
    expect(problemText({ field: "min_age", code: "less_than_equal", params: { le: 100 } })).toBe("100 dan katta bo'lmasin.");
  });

  test("«bekor qilish» brings the stored values back; leaving with changes asks first", async () => {
    const user = userEvent.setup();
    const { router } = renderApp(
      <>
        <Link to="/lidlar">Boshqa sahifa</Link>
        <MatchingPage />
      </>,
      { at: "/sozlamalar/solishtirish", role: "admin", data: DATA },
    );
    const rule = screen.getByRole("switch", { name: "Bu qoida ishlasin" });
    await user.click(rule);
    expect(rule).not.toBeChecked();
    // Whom the rule is for only matters while it is on.
    expect(screen.queryByText("Qaysi lidlarga qo'llanadi")).toBeNull();
    await user.click(screen.getByRole("button", { name: "Bekor qilish" }));
    expect(rule).toBeChecked();

    await user.click(rule);
    await user.click(screen.getByRole("link", { name: "Boshqa sahifa" }));
    const question = await screen.findByRole("dialog", { name: "O'zgarishlar saqlanmagan" });
    await user.click(within(question).getByRole("button", { name: "Davom etish" }));
    expect(router.state.location.pathname).toBe("/sozlamalar/solishtirish");
    await user.click(screen.getByRole("link", { name: "Boshqa sahifa" }));
    await user.click(
      within(await screen.findByRole("dialog", { name: "O'zgarishlar saqlanmagan" })).getByRole("button", {
        name: "Saqlamasdan chiqish",
      }),
    );
    expect(router.state.location.pathname).toBe("/lidlar");
  });
});

describe("recalculation after a change", () => {
  const show = (state: Partial<Recalculation>) => {
    answers.set("/api/settings/recalculation", { ...idle, ...state });
    return renderApp(
      <>
        <RecalculationNotice />
        <Toaster />
      </>,
      { role: "admin", data: { "/api/settings/recalculation": { ...idle, ...state } } },
    );
  };

  test("is quiet when nothing happens and says when the figures follow", () => {
    show({ status: "idle" }).unmount();
    show({ status: "running", changes: ["courses"] });
    expect(screen.getByRole("status", { name: "" })).toHaveTextContent("Raqamlar qayta hisoblanmoqda");
  });

  test("a failure offers to start again", async () => {
    const user = userEvent.setup();
    const post = vi.spyOn(api, "post").mockResolvedValue({ ...idle, status: "waiting" });
    show({ status: "failed", changes: ["matching"], error: "interrupted" });
    expect(screen.getByRole("alert")).toHaveTextContent("Hisoblash paytida server qayta ishga tushgan.");
    answers.set("/api/settings/recalculation", { ...idle, status: "running" });
    await user.click(screen.getByRole("button", { name: "Qayta hisoblash" }));
    expect(post).toHaveBeenCalledWith("/api/settings/recalculate");
    expect(await screen.findByText("Raqamlar qayta hisoblanmoqda")).toBeInTheDocument();
  });

  test("tells when it is ready", async () => {
    vi.useFakeTimers({ shouldAdvanceTime: true });
    show({ status: "running" });
    answers.set("/api/settings/recalculation", { ...idle, status: "idle" });
    await act(() => vi.advanceTimersByTimeAsync(3_100));
    expect(await screen.findByText("Raqamlar yangi sozlama bo'yicha hisoblandi.")).toBeInTheDocument();
    vi.useRealTimers();
  });

  test("tells it on another page, too: that one has read the old figures", async () => {
    vi.useFakeTimers({ shouldAdvanceTime: true });
    const user = userEvent.setup({ advanceTimers: vi.advanceTimersByTime });
    const running = { ...idle, status: "running" as const };
    answers.set("/api/settings/recalculation", running);
    function Panel() {
      const [isOpen, setOpen] = useState(true);
      return (
        <>
          {isOpen && <RecalculationNotice />}
          <button type="button" onClick={() => setOpen(false)}>
            Boshqa sahifa
          </button>
          <Toaster />
        </>
      );
    }
    renderApp(<Panel />, { role: "admin", data: { "/api/settings/recalculation": running } });
    await user.click(screen.getByRole("button", { name: "Boshqa sahifa" }));
    expect(screen.queryByText("Raqamlar qayta hisoblanmoqda")).toBeNull();
    answers.set("/api/settings/recalculation", idle);
    await act(() => vi.advanceTimersByTimeAsync(3_100));
    expect(await screen.findByText("Raqamlar yangi sozlama bo'yicha hisoblandi.")).toBeInTheDocument();
    vi.useRealTimers();
  });
});

describe("courses", () => {
  const course: Course = { id: 3, name: "Massaj", aliases: ["massaj kursi"], sort_order: 30, is_active: true };
  const data = { ...DATA, "/api/settings/courses": [course] };

  test("a refused spelling is explained, and nothing typed is lost", async () => {
    const user = userEvent.setup();
    answers.set("/api/settings/courses", [course]);
    const patch = vi
      .spyOn(api, "patch")
      .mockRejectedValue(
        new ApiError(409, "spelling_taken", { spelling: "smm", name: "SMM", is_active: true }),
      );
    const scroll = vi.spyOn(Element.prototype, "scrollIntoView");
    const { router } = renderApp(<CoursesPage />, { at: "/sozlamalar/kurslar", role: "admin", data });
    await user.click(screen.getByRole("link", { name: /Massaj/ }));
    const form = screen.getByRole("dialog", { name: "Massaj" });
    // Typed, but «Qo'shish» was not tapped: saving takes the word all the same.
    await user.type(within(form).getByRole("textbox", { name: "Boshqa yozilishlari" }), "smm");
    await user.click(within(form).getByRole("button", { name: "Saqlash" }));
    // Only what was changed: another administrator may have switched the course off meanwhile.
    expect(patch).toHaveBeenCalledWith("/api/settings/courses/3", { aliases: ["massaj kursi", "smm"] });
    const alert = await within(form).findByRole("alert");
    expect(alert).toHaveTextContent("«smm» yozuvi allaqachon «SMM» nomiga tegishli.");
    // On a phone it stands a screen above the button.
    await waitFor(() => expect(scroll.mock.contexts).toContain(alert));

    // Closing the window with the word in it asks first; the window stays.
    await user.click(within(form).getByRole("button", { name: "Bekor qilish" }));
    const question = await screen.findByRole("dialog", { name: "O'zgarishlar saqlanmagan" });
    await user.click(within(question).getByRole("button", { name: "Davom etish" }));
    expect(screen.getByRole("dialog", { name: "Massaj" })).toBeInTheDocument();
    expect(router.state.location.search).toBe("?id=3");
  });
});

describe("API tokens", () => {
  const token = {
    id: 4,
    name: "Instagram bot",
    prefix: "tta_Namuna00",
    scopes: ["ingest:events", "ingest:leads"],
    created_at: "2025-12-20T05:00:00Z",
    created_by_id: 1,
    last_used_at: "2025-12-21T06:00:00Z",
    revoked_at: null,
  };

  test("a new one is shown once, and closing the window before it is copied asks first", async () => {
    answers.set("/api/tokens", []);
    const secret = `${token.prefix}${"-namuna".repeat(5)}`;
    const post = vi.spyOn(api, "post").mockResolvedValue({ ...token, token: secret });
    const user = userEvent.setup();
    renderApp(<TokensPage />, { at: "/sozlamalar/tokenlar" });
    await user.click(await screen.findByRole("button", { name: "Token yaratish" }));
    const form = await screen.findByRole("dialog", { name: "Yangi token" });
    expect(within(form).getByRole("textbox", { name: "Kim uchun" })).toHaveFocus();
    await user.click(within(form).getByRole("switch", { name: "Lid" }));
    await user.click(within(form).getByRole("button", { name: "Yaratish" }));
    expect(within(form).getByText("Nomini yozing.")).toBeInTheDocument();
    expect(within(form).getByText(/^Kamida bittasini yoqing/)).toBeInTheDocument();
    expect(post).not.toHaveBeenCalled();

    await user.type(within(form).getByRole("textbox", { name: "Kim uchun" }), "Instagram   bot ");
    await user.click(within(form).getByRole("switch", { name: "Lid" }));
    await user.click(within(form).getByRole("button", { name: "Yaratish" }));
    expect(post).toHaveBeenCalledWith("/api/tokens", { name: "Instagram bot", scopes: ["ingest:leads"] });
    expect(await within(form).findByText(secret)).toBeInTheDocument();

    await user.click(within(form).getByRole("button", { name: "Yopish" }));
    const question = await screen.findByRole("dialog", { name: "Tokenni nusxalab oldingizmi?" });
    await user.click(within(question).getByRole("button", { name: "Qaytish" }));
    expect(within(form).getByText(secret)).toBeInTheDocument();
    // The main button would throw it away just as well.
    await user.click(within(form).getByRole("button", { name: "Tushunarli" }));
    await user.click(
      within(await screen.findByRole("dialog", { name: "Tokenni nusxalab oldingizmi?" })).getByRole("button", { name: "Qaytish" }),
    );
    await user.click(within(form).getByRole("button", { name: "Nusxalash" }));
    expect(await navigator.clipboard.readText()).toBe(secret);
    await user.click(within(form).getByRole("button", { name: "Tushunarli" }));
    await waitFor(() => expect(screen.queryByText(secret)).toBeNull());
    expect(screen.queryByRole("dialog")).toBeNull();
  });

  test("without a clipboard the page says how to take the token, and what was copied by hand counts", () => {
    const onClose = vi.fn();
    vi.stubGlobal("navigator", Object.create(navigator, { clipboard: { value: undefined } }));
    renderApp(
      <ShownOnce title="Token" secret={{ label: "Token", value: "namuna" }} copy="namuna" question="Oldingizmi?" onClose={onClose}>
        matn
      </ShownOnce>,
    );
    expect(screen.queryByRole("button", { name: "Nusxalash" })).toBeNull();
    expect(screen.getByText(/^Brauzer nusxalashga ruxsat bermadi/)).toBeInTheDocument();
    const isGuarded = () => !window.dispatchEvent(new Event("beforeunload", { cancelable: true }));
    expect(isGuarded()).toBe(true);
    fireEvent.copy(screen.getByText("namuna"));
    expect(isGuarded()).toBe(false);
    vi.unstubAllGlobals();
  });

  test("stopping one asks first, and a stopped one stays in the list", async () => {
    answers.set("/api/tokens", [token]);
    const post = vi.spyOn(api, "post").mockImplementation(() => {
      const stopped = { ...token, revoked_at: "2025-12-22T06:00:00Z" };
      answers.set("/api/tokens", [stopped]);
      return Promise.resolve(stopped as never);
    });
    const user = userEvent.setup();
    renderApp(<TokensPage />, { at: "/sozlamalar/tokenlar" });
    expect(await screen.findByText("Lid, reaksiya va izoh yuboradi")).toBeInTheDocument();
    await user.click(screen.getByRole("button", { name: "«Instagram bot» tokenini to'xtatish" }));
    const question = await screen.findByRole("dialog", { name: "«Instagram bot» tokeni to'xtatilsinmi?" });
    expect(within(question).getByText("Oxirgi marta ishlatilgan: 21.12.2025 11:00")).toBeInTheDocument();
    await user.click(within(question).getByRole("button", { name: "To'xtatish" }));
    expect(post).toHaveBeenCalledWith("/api/tokens/4/revoke");
    expect(await screen.findByText("to'xtatilgan")).toBeInTheDocument();
    expect(screen.queryByRole("button", { name: /tokenini to'xtatish$/ })).toBeNull();
  });
});

describe("accounts", () => {
  const open = async (operators: unknown[]) => {
    answers.set("/api/users", []);
    answers.set("/api/meta", { operators });
    const user = userEvent.setup();
    renderApp(<UsersPage />, { at: "/sozlamalar/foydalanuvchilar?id=new", role: "admin" });
    return { user, form: await screen.findByRole("dialog", { name: "Yangi foydalanuvchi" }) };
  };

  test("a password that the server would refuse is named beside its field", async () => {
    const { user, form } = await open([{ id: 3, name: "Aziza", is_active: true }]);
    const post = vi.spyOn(api, "post").mockReset();
    await user.type(within(form).getByRole("textbox", { name: "Ism-familiyasi" }), "Namunaeva Lola");
    await user.type(within(form).getByRole("textbox", { name: "Login" }), "lola");
    await user.selectOptions(await within(form).findByRole("combobox", { name: "Qaysi operator" }), "Aziza");
    const password = within(form).getByRole("textbox", { name: "Parol" });
    await user.clear(password);
    await user.click(password);
    await user.paste("a".repeat(201));
    await user.click(within(form).getByRole("button", { name: "Saqlash" }));
    expect(post).not.toHaveBeenCalled();
    expect(password).toHaveAccessibleDescription(/Ko'pi bilan 200 ta belgi\./);
  });

  test("with no operator to choose the form says where they are found", async () => {
    const { form } = await open([{ id: 3, name: "Aziza", is_active: false }]);
    expect(await within(form).findByText(/^Hali operator yo'q\./)).toBeInTheDocument();
    expect(within(form).getByRole("link", { name: "Odamlar ro'yxatini ochish" })).toHaveAttribute(
      "href",
      "/sozlamalar/tanilmaganlar?tur=odamlar",
    );
  });
});

describe("words", () => {
  function Words({ first }: { first: string[] }) {
    const [words, setWords] = useState(first);
    return (
      <>
        <WordList label="Yozilishlari" words={words} onChange={setWords} />
        <output>{words.join("|")}</output>
      </>
    );
  }

  test("are added one by one or pasted together, and taken away", async () => {
    const user = userEvent.setup();
    renderApp(<Words first={["komp"]} />);
    const input = screen.getByRole("textbox", { name: "Yozilishlari" });
    await user.type(input, "Kompyuter  kursi{enter}");
    expect(screen.getByRole("status")).toHaveTextContent("komp|Kompyuter kursi");
    await user.click(input);
    await user.paste("pk kursi, ofis dasturlari; KOMP");
    // Known already, whatever the letters: said, not doubled.
    expect(screen.getByRole("status")).toHaveTextContent("komp|Kompyuter kursi|pk kursi|ofis dasturlari");
    expect(screen.getByText("«KOMP» ro'yxatda bor.")).toBeInTheDocument();
    await user.click(screen.getByRole("button", { name: "«komp» yozuvini olib tashlash" }));
    expect(screen.getByRole("status")).toHaveTextContent("Kompyuter kursi|pk kursi|ofis dasturlari");
  });

  test("a column of Excel and a list longer than the field are taken word by word", async () => {
    const user = userEvent.setup();
    renderApp(<Words first={[]} />);
    const input = screen.getByRole("textbox", { name: "Yozilishlari" });
    await user.click(input);
    await user.paste("bir kurs\r\nikki kurs\r\nuch kurs\r\n");
    expect(screen.getByRole("status")).toHaveTextContent("bir kurs|ikki kurs|uch kurs");
    const many = Array.from({ length: 40 }, (_, index) => `kompyuter savodxonligi ${index + 1}`);
    await user.paste(many.join(", "));
    expect(screen.getByRole("status")).toHaveTextContent(["bir kurs", "ikki kurs", "uch kurs", ...many].join("|"));
  });

  test("a typed word is taken when the field is left, but the list does not grow under a pressed button", async () => {
    const user = userEvent.setup();
    renderApp(<Words first={["komp"]} />);
    const input = screen.getByRole("textbox", { name: "Yozilishlari" });
    await user.type(input, "pk");
    await user.tab();
    expect(screen.getByRole("status")).toHaveTextContent("komp|pk");

    const button = screen.getByRole("button", { name: "Qo'shish" });
    await user.type(input, "kompter");
    await user.pointer({ target: button, keys: "[MouseLeft>]" });
    expect(input).not.toHaveFocus();
    expect(screen.getByRole("status")).toHaveTextContent("komp|pk");
    await user.pointer({ target: button, keys: "[/MouseLeft]" });
    expect(screen.getByRole("status")).toHaveTextContent("komp|pk|kompter");

    // The note about a word that is there already survives the click that has added it.
    await user.type(input, "KOMP");
    await user.click(button);
    expect(screen.getByText("«KOMP» ro'yxatda bor.")).toBeInTheDocument();
    expect(input).toHaveFocus();
  });

  test("a long list is folded, but a new word is seen at once", async () => {
    const user = userEvent.setup();
    renderApp(<Words first={Array.from({ length: 14 }, (_, index) => `yozuv ${index + 1}`)} />);
    const list = screen.getByRole("list", { name: "Yozilishlari" });
    expect(within(list).queryByText("yozuv 14")).toBeNull();
    await user.type(screen.getByRole("textbox", { name: "Yozilishlari" }), "yangi{enter}");
    expect(within(list).getAllByRole("listitem")[0]).toHaveTextContent("yangi");
    await user.click(within(list).getByRole("button", { name: "yana 5 ta" }));
    expect(within(list).getByText("yozuv 14")).toBeInTheDocument();
  });
});

test("a number field takes a comma, and shows a value from outside", async () => {
  const user = userEvent.setup();
  const seen: number[] = [];
  function Hours() {
    const [hours, setHours] = useState(3);
    return (
      <>
        <NumberField
          label="Soat"
          value={hours}
          onChange={(next) => {
            seen.push(next);
            setHours(next);
          }}
        />
        <button type="button" onClick={() => setHours(120)}>
          Tiklash
        </button>
      </>
    );
  }
  renderApp(<Hours />);
  const field = screen.getByLabelText("Soat");
  await user.clear(field);
  await user.type(field, "2,50");
  expect(seen).toEqual([NaN, 2, NaN, 2.5, 2.5]);
  // What is typed is not rewritten under the fingers.
  expect(field).toHaveValue("2,50");
  await user.click(screen.getByRole("button", { name: "Tiklash" }));
  expect(field).toHaveValue("120");
});

describe("small helpers", () => {
  test("a generated password is long, readable and different every time", () => {
    const passwords = Array.from({ length: 50 }, makePassword);
    for (const password of passwords) expect(password).toMatch(/^[a-hjkmnp-z2-9]{4}(-[a-hjkmnp-z2-9]{4}){2}$/);
    expect(new Set(passwords).size).toBe(50);
  });

  test("a Telegram account in any usual form", () => {
    expect(["@Aziza_call", "https://t.me/aziza_call", " t.me/Aziza_Call "].map(cleanUsername)).toEqual([
      "aziza_call",
      "aziza_call",
      "aziza_call",
    ]);
    expect(["ab", "aziza call", "aziza_call"].map(isUsername)).toEqual([false, false, true]);
    expect(["", "7000000001", "+998", "0", String(2 ** 52)].map(isTelegramId)).toEqual([true, true, false, false, false]);
  });

  test("a district is found by any of its spellings, whatever the apostrophe", () => {
    const district = { name: "Mirzo Ulug'bek", name_cyr: "Мирзо Улуғбек", aliases: ["M.Ulugbek", "Ulugʻbek tumani"] };
    expect(["ulugbek", "ULUG‘BEK T", "улуғ", "m.u", ""].map((text) => matchesSearch(district, text))).toEqual([
      true,
      true,
      true,
      true,
      true,
    ]);
    expect(matchesSearch(district, "chilonzor")).toBe(false);
    expect(matchesSearch({ name: "Shayxontohur", aliases: [] }, "shayhontoxur")).toBe(true);
  });
});

describe("the audit trail in words", () => {
  const entry = (action: string, detail: Record<string, unknown> = {}, extra: Partial<AuditEntry> = {}): AuditEntry => ({
    id: 1,
    at: "2026-12-22T05:00:00Z",
    user_id: 1,
    user_name: "Demo administrator",
    action,
    object_type: null,
    object_id: null,
    ip: "127.0.0.1",
    detail,
    ...extra,
  });
  const say = (...given: Parameters<typeof entry>) => {
    const { text, details } = describeAudit(entry(...given));
    return [text, ...details];
  };

  test("actions name what they are about", () => {
    expect(say("login")).toEqual(["Panelga kirdi"]);
    expect(say("login", { via: "telegram" })).toEqual(["Telegram orqali kirdi"]);
    expect(say("user_created", { login: "aziza", role: "operator" })).toEqual(["Foydalanuvchi qo'shdi: aziza, operator"]);
    expect(say("user_updated", { login: "aziza", changed: ["password", "role"] })).toEqual([
      "Foydalanuvchini o'zgartirdi: aziza (paroli, roli)",
    ]);
    expect(say("import_done", { kind: "voucher", new: 1500, updated: 40, skipped: 2, error: 0 })).toEqual([
      "Import tugadi: Vaucher ro'yxati, yangi 1\u00a0500, yangilangan 40, xato 0",
    ]);
    expect(say("import_failed", { kind: null, code: "file_has_password" })[0]).toMatch(/^Import chiqmadi: Faylga parol/);
    expect(describeAudit(entry("login_failed")).isWarning).toBe(true);
    expect(say("something_new")).toEqual(["Boshqa amal (something_new)"]);
  });

  test("changes are told value by value, long lists by what came and went", () => {
    expect(
      say(
        "settings_updated",
        {
          changes: {
            q3_enabled: { from: true, to: false },
            added_since: { from: "2026-08-01", to: "2026-09-15" },
            check_threshold: { from: 0.88, to: 0.9 },
          },
        },
        { object_id: "matching" },
      ),
    ).toEqual([
      "Sozlamani o'zgartirdi: Solishtirish qoidalari",
      "3-qoida: ha → yo'q",
      "2-qoida sanasi: 01.08.2026 → 15.09.2026",
      "«tekshirib ko'ring» chegarasi: 88% → 90%",
    ]);
    expect(say("settings_updated", { changes: { phone: { from: ["tel"], to: ["tel", "raqam"] } } }, { object_id: "cards" })).toEqual([
      "Sozlamani o'zgartirdi: Kartochka so'zlari",
      "Telefon o'zgardi",
    ]);
    expect(say("settings_updated", { changes: { ads_days: { from: 3, to: 5 } } }, { object_id: "freshness" })[1]).toBe(
      "Reklama sarfi: 3 → 5",
    );
    expect(
      say("course_updated", {
        name: "Massaj",
        changes: { aliases: { added: ["massaj kursi"], removed: ["masaj"] }, is_active: { from: true, to: false } },
      }),
    ).toEqual([
      "Kursni o'zgartirdi: Massaj",
      "yozilishlari: qo'shildi: «massaj kursi»",
      "yozilishlari: olib tashlandi: «masaj»",
      "ishlatilishi: ha → yo'q",
    ]);
  });
});
