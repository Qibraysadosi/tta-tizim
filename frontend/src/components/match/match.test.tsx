import { describe, expect, test } from "vitest";
import { renderApp } from "@/test-utils";
import { explainMatch, marksOf, type Match, ruleLabel, type Rules } from "./explain";
import { AnswerBadge, MarkBadges } from "./MatchBadges";

/** An answer without any doubt; the tests change what they are about. */
const answer = (patch: Partial<Match> = {}): Match => ({
  is_found: true,
  to_check: false,
  rule: "Q1",
  flags: [],
  similarity: 1,
  others: 0,
  has_same_phone: true,
  reason: null,
  citizen: null,
  ...patch,
});

const rules: Rules = {
  added_since: "2026-10-01",
  voucher_since: "2025-07-15",
  q3_enabled: true,
  q3_only_incomplete: false,
};

const notFound = (patch: Partial<Match> = {}) => answer({ is_found: false, rule: null, similarity: null, others: null, ...patch });

describe("why somebody was found", () => {
  test.each<[string, Partial<Match>, string[]]>([
    ["the full name is the same", {}, ["Ismi va familiyasi vaucher tizimidagi odamniki bilan bir xil."]],
    [
      "the full name is only alike",
      { to_check: true, similarity: 0.92 },
      ["F.I.Sh. vaucher tizimidagi odamnikiga 92% o'xshaydi, lekin to'liq bir xil emas."],
    ],
    [
      "first name and phone",
      { rule: "Q2a", similarity: null },
      [
        "Faqat ismi ma'lum. Vaucher tizimiga 2026-yil 1-oktabrdan boshlab qo'shilganlardan birining ismi ham, telefoni ham mos.",
      ],
    ],
    [
      "the same phone, and a first name with an ending",
      { rule: "Q2a", to_check: true, similarity: null },
      [
        "Faqat ismi ma'lum. Vaucher tizimiga 2026-yil 1-oktabrdan boshlab qo'shilganlardan birining telefoni mos, ismi esa o'xshash, lekin bir xil emas.",
      ],
    ],
    [
      "nobody else has this first name, but the phone is another one",
      { rule: "Q2b", to_check: true, similarity: null, has_same_phone: false },
      [
        "Faqat ismi ma'lum. Vaucher tizimiga 2026-yil 1-oktabrdan boshlab qo'shilganlar orasida shu ismli odam bitta.",
        "Telefoni buni tasdiqlamaydi, shuning uchun bu boshqa odam bo'lishi ham mumkin.",
      ],
    ],
    [
      "first name, course and phone",
      { rule: "Q3", similarity: null },
      ["Tanlangan kursga 2025-yil 15-iyuldan boshlab vaucher olganlar orasida shu ismli odam bor."],
    ],
    [
      "first name and course, one of several people",
      { rule: "Q3", to_check: true, similarity: null, has_same_phone: false, others: 2 },
      [
        "Tanlangan kursga 2025-yil 15-iyuldan boshlab vaucher olganlar orasida shu ismli odam bor.",
        "Telefoni buni tasdiqlamaydi, shuning uchun bu boshqa odam bo'lishi ham mumkin.",
        "Yana 2 kishi ham shunday mos keladi, eng yaqini tanlangan.",
      ],
    ],
    [
      "first name and course, but another surname",
      { rule: "Q3", to_check: true, similarity: 0.61 },
      [
        "Tanlangan kursga 2025-yil 15-iyuldan boshlab vaucher olganlar orasida shu ismli odam bor, lekin familiyasi boshqa.",
      ],
    ],
  ])("%s", (_, patch, sentences) => {
    expect(explainMatch(answer(patch), rules)).toEqual(sentences);
  });
});

describe("why nobody was found", () => {
  test("every reason of the server has its own sentence", () => {
    const reasons = ["no_name", "several_people", "not_recent", "only_phone", "not_listed"] as const;
    const texts = reasons.map((reason) => explainMatch(notFound({ reason }), rules));
    expect(new Set(texts.flat()).size).toBe(reasons.length);
    expect(texts[2]).toEqual([
      "Faqat ismi ma'lum. Shu ismli odamlar vaucher tizimiga 2026-yil 1-oktabrdan oldin qo'shilgan.",
    ]);
    expect(texts[3]).toEqual([
      "Telefoni vaucher tizimida bor, lekin boshqa ism-familiyada. Faqat telefon mos kelsa, «bor» sanalmaydi.",
    ]);
  });

  test("a person who is gone from the latest voucher list is simply not there", () => {
    const gone = notFound({ flags: ["tekshirib_koring", "bir_nechta_nomzod"], others: 1 });
    expect(explainMatch(gone, rules)).toEqual(["Vaucher tizimida bunday odam topilmadi."]);
    expect(marksOf(gone)).toEqual([]);
  });
});

test("marks: the doubt of the server first, then what else is not certain", () => {
  expect(marksOf(answer())).toEqual([]);
  expect(marksOf(answer({ to_check: true, flags: ["tekshirib_koring", "bir_nechta_nomzod"] }))).toEqual(["check", "several"]);
  expect(marksOf(notFound({ flags: ["ism_yoq"] }))).toEqual(["no_name"]);
});

test("the two forms of the second rule have one label", () => {
  expect((["Q1", "Q2a", "Q2b", "Q3"] as const).map(ruleLabel)).toEqual(["Q1", "Q2", "Q2", "Q3"]);
});

test("without a voucher list the answer is a dash, not a no", () => {
  const { container } = renderApp(
    <>
      <AnswerBadge match={null} />|<AnswerBadge match={answer()} />|<AnswerBadge match={notFound()} />|
      <MarkBadges marks={["check", "several", "no_name"]} />
    </>,
  );
  expect(container.textContent).toBe("—|Bor|Yo'q|Tekshirib ko'ringBir nechta nomzodIsm yo'q");
});
