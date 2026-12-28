# Kirish API si — botlar panelga ma'lumot yuborishi uchun

Bot, sayt yoki boshqa dastur yangi lidni va operatorning belgisini panelga shu zahoti yuborishi mumkin. Panel faqat qabul qiladi: botga ham, Telegram'ga ham o'zi hech narsa yozmaydi. Talab manbasi — [TZ.md](../TZ.md) 4.9-band va D-ilova.

Hujjat bot yozadigan dasturchi uchun. Egasiga faqat [Token](#token) bo'limi kerak. Panelning o'z sahifalari ishlatadigan yo'llar bu yerda emas, `/api/docs` da.

- [Token](#token)
- [So'rov qoidalari](#sorov-qoidalari)
- [ID: bitta lid ikkita bo'lib ketmasligi uchun](#id-bitta-lid-ikkita-bolib-ketmasligi-uchun)
- [Lid yuborish](#lid-yuborish)
- [Hodisa yuborish: reaksiya va izoh](#hodisa-yuborish-reaksiya-va-izoh)
- [Javob](#javob)
- [Xato kodlari](#xato-kodlari)
- [Python'da namuna](#pythonda-namuna)
- [Bilib qo'ying](#bilib-qoying)
- [Panel dasturchisi uchun](#panel-dasturchisi-uchun)

## Token

Token — botning panelga kirish kaliti. Uni administrator **Sozlamalar** sahifasining «API tokenlar» bo'limida yaratadi.

1. **Nom yozing:** token kimga berilyapti, masalan «Instagram bot». Har botga alohida token oching: biri birovga ko'rinib qolsa, faqat o'shani bekor qilasiz.
2. **Ruxsatni tanlang,** faqat keragini:

   | Ruxsat | Nimaga |
   |---|---|
   | `ingest:leads` | Lid yuborish |
   | `ingest:events` | Reaksiya va izoh yuborish |

3. **Tokenni nusxalang.** U `tta_` bilan boshlanadi va **faqat bir marta** ko'rsatiladi, keyin panelning o'zi ham uni bilmaydi. Botning maxfiy sozlamasiga (`.env`) qo'ying. Kodga, repoga, chatga yozmang.

Token yo'qolsa yoki birovga ko'rinib qolsa, uni ro'yxatda bekor qiling va yangisini yarating. Bekor qilingan token shu zahoti ishlamay qoladi va qayta yoqilmaydi. Ro'yxatda tokenning bosh belgilari va oxirgi ishlatilgan vaqti (bir daqiqagacha aniqlikda) ko'rinib turadi.

## So'rov qoidalari

| | |
|---|---|
| Manzil | `https://<panel manzili>/api/ingest/leads` yoki `/api/ingest/lead-events` |
| Usul | `POST`, tanasi — JSON, UTF-8 |
| Sarlavhalar | `Authorization: Bearer tta_…` va `Content-Type: application/json` |

**Chegaralar**

| Nima | Qancha | Oshib ketsa |
|---|---|---|
| Bitta so'rovdagi yozuvlar | 200 tagacha | 422 |
| So'rov tanasi | 1 MB gacha | 413 |
| Bir vaqtda navbat kutayotgan so'rovlar | 20 tagacha | 503 |
| Navbat kutish vaqti | 20 soniyagacha | 503 |

- **Takror yuborish xavfsiz.** Javob kelmasa, aloqa uzilsa yoki 503 kelsa, xuddi shu so'rovni qayta yuboring. Dublikat paydo bo'lmaydi.
- **Birin-ketin yuboring.** Panel so'rovlarni bittalab bajaradi, parallel yuborishdan foyda yo'q. Ko'p yozuvni bitta so'rovga joylang.
- **Javobni kamida 60 soniya kuting:** panelda import ketayotgan bo'lsa, so'rov navbatda turadi.
- **Vaqt** — ISO 8601, mintaqasi bilan: `2026-12-22T04:15:00Z` yoki `2026-12-22T09:15:00+05:00`. Unix vaqti ham bo'ladi: `1766376900` (Telegram botga vaqtni shunday beradi). Mintaqasiz vaqt — xato, panel taxmin qilmaydi. 2000-yildan oldingi va 10 daqiqadan ko'proq kelajakdagi vaqt ham olinmaydi.
- **Bo'sh maydonni** yubormang yoki `null` qiling. Jadvalda yo'q maydon — xato: `phones` o'rniga `phone` yozilsa, telefon jimgina yo'qolib qolmasligi kerak.

## ID: bitta lid ikkita bo'lib ketmasligi uchun

Panel har yozuvni `external_id` bo'yicha taniydi: bir xil ID — bitta yozuv. Bot yuborgan lid keyinroq Telegram eksportida ham keladi. Ikkalasi **bitta lid** bo'lib qolishi uchun ID ni eksportdagidek yasang:

| Nima | `external_id` | Misol |
|---|---|---|
| Kanaldagi lid posti | `tg:<kanal>:<post>` | `tg:1234567890:55` |
| Guruhdagi izoh | `tg:<guruh>:<xabar>` | `tg:1987654321:310` |
| Guruhdagi reaksiya | `tg:<guruh>:<nusxa>:r:<emoji>:<odam>` | `tg:1987654321:301:r:👍:7000000001` |
| Telegram'ga tushmaydigan lid | manba nomi va o'zgarmas raqam | `sayt:2026-000123` |

- `<kanal>`, `<guruh>` — `chat.id`. Bot uni `-1001234567890` ko'rinishida ko'radi, eksportda `-100` bo'lmaydi. **Ikkalasi ham bo'ladi,** panel o'zi bir xil qiladi.
- `<post>`, `<nusxa>`, `<xabar>` — `message_id`. `<nusxa>` — kanal postining guruhdagi avtomatik nusxasi, izoh va reaksiyalar shu nusxaga tushadi.
- `<odam>` — reaksiya qo'ygan odamning `user.id` si, faqat raqam. `<emoji>` — Telegram qanday bergan bo'lsa, shunday; ❤️ va ❤ kabi ikki xil yozuvni panel bitta deb biladi.
- Lidning ID si doim **kanaldagi post** bo'yicha yasaladi, guruhdagi nusxa bo'yicha emas. Hodisadagi `lead_external_id` ham shu.

Yana uchta shart:

1. `raw_text` — post matni so'zma-so'z, HTML belgilarisiz. Guruh eksportidagi nusxa lidga matni bo'yicha ulanadi (bo'sh joylar va katta-kichik harf farqi xalaqit bermaydi). Matn yuborilmasa yoki boshqacha bo'lsa, nusxa alohida lid bo'lib qolishi mumkin.
2. `received_at` — postning Telegram'dagi vaqti, botning o'z soati emas.
3. `occurred_at` — reaksiya yoki izohning Telegram'dagi vaqti.

Shunda tartibi ham ahamiyatsiz: avval bot yuborsa ham, avval eksport yuklansa ham natija bir xil (`tests/ingest/test_telegram_export.py` da tekshirilgan).

**ID ni har yuborishda yangidan o'ylab topmang** (UUID, hozirgi vaqt): qayta yuborilganda ikkinchi lid paydo bo'ladi. Kanalga postni botning o'zi joylasa, avval joylang, keyin Telegram javobidagi `message_id` bilan panelga yuboring.

> **Bot uchun maslahat.** Guruhdagi nusxada `is_automatic_forward` belgisi bor, kanaldagi postning raqami esa `forward_origin.message_id` da `[TEKSHIRILSIN]`. Reaksiyalarni ko'rish uchun bot guruhda administrator bo'lishi va `allowed_updates` da `message_reaction` ni alohida so'rashi kerak; botlar qo'ygan reaksiya haqida xabar kelmaydi. Manba: [Telegram Bot API](https://core.telegram.org/bots/api) (2026-12-29).

## Lid yuborish

`POST /api/ingest/leads` — ruxsat `ingest:leads`. Bitta yoki bir nechta lid.

```json
{
  "leads": [
    {
      "external_id": "tg:1234567890:55",
      "source": "meta_form",
      "received_at": "2026-12-22T04:15:00Z",
      "raw_text": "Ism: Dilnoza Karimova\nTelefon raqami: 00 111 22 33\nYoshi: 24\ntumani: Yunusobod\nkurs: Buxgalteriya",
      "full_name": "Dilnoza Karimova",
      "phones": ["00 111 22 33"],
      "age": 24,
      "district": "Yunusobod",
      "course": "Buxgalteriya"
    }
  ]
}
```

| Maydon | Turi | Majburiy | Izoh |
|---|---|---|---|
| `external_id` | matn, 120 belgigacha | ha | Yuqoridagi qoida bo'yicha. Ichida bo'sh joy bo'lmaydi |
| `received_at` | vaqt | ha | Lid kelgan vaqt |
| `source` | kod | yo'q | `meta_form`, `instagram_bot`, `site`, `manual` yoki `other`. Yuborilmasa, kartochkaning ko'rinishidan aniqlanadi |
| `raw_text` | matn, 4096 belgigacha | yo'q | Kartochkaning to'liq matni |
| `full_name` | matn, 255 belgigacha | yo'q | Odam qanday yozgan bo'lsa shunday, lotin yoki kirill |
| `phones` | matnlar ro'yxati, 10 tagacha | yo'q | Istalgan ko'rinishda, har biri 120 belgigacha. Asosiy telefon — birinchi to'g'ri raqam |
| `age` | butun son | yo'q | 5 dan 99 gacha; boshqa son saqlanmaydi |
| `district` | matn, 255 belgigacha | yo'q | Erkin yozuv |
| `course` | matn, 255 belgigacha | yo'q | Bir nechta bo'lsa, vergul bilan: birinchisi asosiy |

- **Faqat `raw_text` yuborish ham yetarli.** Panel uni import paytidagidek o'zi o'qiydi. Tayyor maydon ham yuborilsa, o'sha ustun turadi, yuborilmaganlari matndan to'ldiriladi.
- **Odam xato yozgani uchun lid rad etilmaydi.** Yaroqsiz telefon, lug'atda yo'q kurs yoki tuman saqlanadi va «Ma'lumot sifati»da ko'rinadi. Matn umuman tushunilmasa, lid «tanilmadi» ro'yxatiga tushadi.
- **Shu ID bilan yana kelsa:** farqi bo'lmasa, o'tkazib yuboriladi; farqi bo'lsa, lid yangilanadi. Yangilashda lidni to'liq yuboring: yuborilmagan maydon bo'shab qoladi. Faqat `raw_text` bundan mustasno — yuborilmasa, avvalgi matn saqlanadi va bo'sh maydonlar undan to'ladi.

## Hodisa yuborish: reaksiya va izoh

`POST /api/ingest/lead-events` — ruxsat `ingest:events`. Operator lidga qo'ygan reaksiya (holat) yoki yozgan izoh.

```json
{
  "events": [
    {
      "external_id": "tg:1987654321:301:r:👍:7000000001",
      "lead_external_id": "tg:1234567890:55",
      "occurred_at": "2026-12-22T04:40:00Z",
      "kind": "reaction",
      "emoji": "👍",
      "actor": "@operator_username",
      "text": null
    },
    {
      "external_id": "tg:1987654321:310",
      "lead_external_id": "tg:1234567890:55",
      "occurred_at": "2026-12-22T04:41:00Z",
      "kind": "comment",
      "actor": "7000000001",
      "text": "ertaga keladi"
    }
  ]
}
```

| Maydon | Turi | Majburiy | Izoh |
|---|---|---|---|
| `external_id` | matn, 140 belgigacha | ha | Yuqoridagi qoida bo'yicha |
| `lead_external_id` | matn, 120 belgigacha | ha | Lidning `external_id` si |
| `occurred_at` | vaqt | ha | Reaksiya qo'yilgan yoki izoh yozilgan vaqt |
| `kind` | kod | ha | `reaction` — reaksiya, `comment` — izoh |
| `emoji` | matn, 32 belgigacha | faqat reaksiyada | Reaksiyaning o'zi. `keladi` kabi holat kodi emas |
| `actor` | matn, 160 belgigacha | yo'q | Kim: Telegram ID si (`"7000000001"`), `@username` yoki ko'rinadigan ismi. Eng ishonchlisi — ID |
| `text` | matn, 4096 belgigacha | faqat izohda | Izoh matni |

- **Reaksiyaning ma'nosi** Sozlamalardagi jadvaldan olinadi. Boshlang'ich jadval: 🆒 ko'tarmadi, 👍 keladi, 👎 rad etdi, 💔 raqam yo'q, 🤝 va 🤔 o'ylayapti. Jadvalda yo'q reaksiya ham saqlanadi, lekin holat bermaydi.
- **Reaksiya olib tashlanib, keyinroq yana qo'yilsa** (masalan, ikkinchi qo'ng'iroqdan keyin yana 🆒), o'sha ID bilan yangi vaqtni yuboring. Birinchi vaqti ham tarixda qoladi, birinchi javob vaqti o'zgarmaydi. Qaysi tartibda yetib kelsa ham, natija bir xil. Bir daqiqagacha farq — o'sha reaksiyaning o'zi, `repeated` bo'ladi.
- **Eski hodisa qayta yuborilsa,** olib tashlangan reaksiya qaytib qolmaydi: eksport uning yo'qligini ko'rsatgan bo'lsa, faqat undan keyingi vaqt yangilik hisoblanadi.
- **Operator** `actor` bo'yicha operatorlar ro'yxatidan topiladi, topilmasa — «noma'lum». `actor` da ID bo'lmasa, reaksiyaning ID sidagi `<odam>` olinadi. `actor` ham, `<odam>` ham bo'lmagan reaksiya shu lid ostidagi eng yaqin izoh muallifiga yoziladi.
- **Lid hali panelda bo'lmasa,** hodisa olinmaydi va `lead_not_found` qaytadi. Uni saqlab turing, lid yetib borgach qayta yuboring.

## Javob

So'rov bajarilsa, HTTP kodi 200 bo'ladi, ayrim yozuvlar xato bo'lsa ham. **Shuning uchun `failed` ni har safar tekshiring.**

```json
{
  "accepted": 2,
  "repeated": 1,
  "failed": 1,
  "errors": [
    {
      "index": 3,
      "external_id": "tg:1234567890:58",
      "code": "time_without_zone",
      "field": "received_at"
    }
  ]
}
```

| Maydon | Ma'nosi |
|---|---|
| `accepted` | Saqlandi: yangi yozuv yoki avvalgisidan farqi bor yozuv |
| `repeated` | O'tkazib yuborildi: aynan shunday yozuv panelda bor |
| `failed` | Xato yozuvlar. Ular qolganlarini to'xtatmaydi |
| `errors` | Har xato yozuvga bitta qator: `index` — so'rovdagi o'rni (0 dan boshlab), `external_id` — ID si (o'zi xato bo'lsa `null`), `code` — sababi, `field` — qaysi maydon |

Uchala son birga — yuborilgan yozuvlar soni. Bir so'rovda bitta ID ikki marta kelsa, oxirgisi olinadi, avvalgisi `repeated` bo'ladi. Vaqti har xil reaksiyalarning esa hammasi olinadi.

## Xato kodlari

**Bitta yozuv olinmadi** (`errors` ichida):

| Kod | Sababi |
|---|---|
| `required` | Majburiy maydon yo'q yoki bo'sh |
| `invalid` | Turi yoki ko'rinishi noto'g'ri: matn o'rniga son, ID ichida bo'sh joy, o'qib bo'lmaydigan vaqt, emoji o'rniga so'z |
| `too_long` | Matn yoki ro'yxat chegaradan uzun |
| `unknown_value` | `source` yoki `kind` da ro'yxatda yo'q kod |
| `unknown_field` | Bunday maydon yo'q, nomini tekshiring |
| `not_allowed` | Reaksiyada `text` yoki izohda `emoji` bor |
| `time_without_zone` | Vaqtning mintaqasi yozilmagan |
| `time_in_future` | Vaqt kelajakda: bot turgan serverning soatini tekshiring |
| `time_too_early` | Vaqt 2000-yildan oldin |
| `empty_lead` | Lid haqida hech narsa yozilmagan |
| `lead_not_found` | Bunday lid panelda hali yo'q. **Keyinroq qayta yuboring** |

`lead_not_found` dan boshqasini qayta yuborishdan foyda yo'q: yozuvni tuzatish kerak.

**Butun so'rov olinmadi** — hech narsa saqlanmadi:

| HTTP | Kod | Sababi | Qayta yuborish |
|---|---|---|---|
| 400 | — | Tanani o'qib bo'lmadi | yo'q |
| 401 | `token_invalid` | Token yo'q, noto'g'ri yoki bekor qilingan | yo'q |
| 403 | `scope_missing` `{scope}` | Tokenga bu ruxsat berilmagan | yo'q |
| 413 | — | Tana 1 MB dan katta | bo'laklarga ajratib |
| 422 | — | JSON emas; `leads` yoki `events` ro'yxati yo'q; ortiqcha maydon bor; yozuvlar 200 tadan ko'p | yo'q |
| 503 | `busy` `{retry_after_seconds}` | Panelda import ketyapti yoki navbat to'la | ha, `Retry-After` sarlavhasidagi soniyadan keyin |
| 500, 502, 504 | — | Panel yoki yo'ldagi nosozlik | ha, biroz kutib |

Kodli xato shunday ko'rinadi: `{"detail": {"code": "scope_missing", "params": {"scope": "ingest:events"}}}`. Kodi yo'q javobning tanasi JSON bo'lmasligi mumkin, shuning uchun avval HTTP kodiga qarang. 422 javobida xato joyi (`loc`), turi (`type`) va chegarasi (`ctx`) yoziladi; siz yuborgan ma'lumotning o'zi qaytmaydi.

## Python'da namuna

Faqat standart kutubxona kerak, Python 3.9 va undan yangi. Panel manzili va token muhit o'zgaruvchisidan olinadi. Namuna testda shu hujjatdan olinib, haqiqiy API ga yuborib tekshiriladi.

```python
import json
import os
import time
import urllib.error
import urllib.request

PANEL_URL = os.environ["PANEL_URL"]  # masalan, https://panel.example.uz
PANEL_TOKEN = os.environ["PANEL_TOKEN"]  # tta_...


def post(path, body, attempts=6):
    """So'rovni yuboradi. Panel band bo'lsa yoki aloqa uzilsa, kutib qayta yuboradi: takroridan zarar yo'q."""
    request = urllib.request.Request(
        PANEL_URL + path,
        data=json.dumps(body).encode(),
        headers={"Authorization": f"Bearer {PANEL_TOKEN}", "Content-Type": "application/json"},
    )
    for attempt in range(1, attempts + 1):
        pause = 5 * attempt
        try:
            with urllib.request.urlopen(request, timeout=60) as response:
                return json.load(response)
        except urllib.error.HTTPError as error:
            if error.code < 500:  # kutish yordam bermaydi: token yoki so'rovning o'zi noto'g'ri
                raise RuntimeError(f"Panel so'rovni olmadi: HTTP {error.code}") from error
            pause = int(error.headers.get("Retry-After", pause))
        except OSError:  # aloqa yo'q yoki javob kelmadi
            pass
        if attempt < attempts:
            time.sleep(pause)
    raise RuntimeError("Panel javob bermayapti. Yozuvlarni saqlab qo'ying, keyinroq yuborasiz")


def send_leads(leads):
    answer = post("/api/ingest/leads", {"leads": leads})
    for error in answer["errors"]:
        print("Lid olinmadi:", error["external_id"], error["code"], error["field"])
    return answer


def send_events(events):
    """Hodisalarni yuboradi. Lidi panelga hali yetib bormaganlarini qaytaradi: ularni keyinroq qayta yuboring."""
    later = []
    for error in post("/api/ingest/lead-events", {"events": events})["errors"]:
        if error["code"] == "lead_not_found":
            later.append(events[error["index"]])
        else:
            print("Hodisa olinmadi:", error["external_id"], error["code"], error["field"])
    return later


if __name__ == "__main__":
    channel, group = -1001234567890, -1001987654321  # chat.id
    lead_id = f"tg:{channel}:55"  # 55 — kanaldagi postning message_id si
    operator = 7000000001  # reaksiya qo'ygan odamning user.id si

    lead = {
        "external_id": lead_id,
        "source": "instagram_bot",
        "received_at": 1766376900,  # postning date maydoni
        "raw_text": "Ism: Dilnoza Karimova\nTelefon raqami: 00 111 22 33\nkurs: Buxgalteriya",
    }
    reaction = {
        "external_id": f"tg:{group}:301:r:👍:{operator}",
        "lead_external_id": lead_id,
        "occurred_at": 1766378400,
        "kind": "reaction",
        "emoji": "👍",
        "actor": str(operator),
    }
    print(send_leads([lead]))
    print("Keyinroq yuboriladi:", len(send_events([reaction])))
```

## Bilib qo'ying

- **Eksportni ham davom ettiring.** Bot o'chib turgan paytdagi lid va izohlar faqat eksport bilan to'ladi. Lid ikki marta sanalmaydi.
- **Lidlarni jonli yuborsangiz, hodisalarni ham yuboring** yoki guruh eksportini har kuni yuklang. Aks holda panel javoblarni bilmaydi: shu lidlarga «—» qo'yadi va qarovsizmi-yo'qmi, ayta olmaydi.
- **Bot aytgani eksportdan ustun.** Shu lid keyin eksportda ham kelsa, bot yuborgan maydonlar (ism, telefon, yosh, tuman, kurs) kartochkada boshqacha yozilgan yoki umuman bo'lmasa ham, o'chib ketmaydi. Kartochkadan o'qilganlari esa post tahrirlansa, u bilan yangilanadi. `source` ham almashmaydi, faqat `other` o'rniga kartochka ko'rinishidan aniqlangan manba yoziladi.
- **Eksport tayyorlanib, yuklanguncha** bot yuborgan reaksiyalar ham joyida qoladi: eksportdagi eng oxirgi vaqtdan keyingisini panel «olib tashlangan» deb hisoblamaydi.
- **Olib tashlangan reaksiyani** API bilan bildirib bo'lmaydi. Uni keyingi guruh eksporti tuzatadi.
- **O'chirish yo'q:** yuborilgan lid va hodisa panelda qoladi. Sinov uchun alohida o'rnatilgan panel ishlating.

## Panel dasturchisi uchun

| Fayl | Vazifasi |
|---|---|
| `api/routes/ingest.py` | Ikki yo'l, token va ruxsat tekshiruvi, tana hajmi (`max_body_size`) |
| `schemas/ingest.py` | Yozuvlarni bittalab tekshirish: xatosi `Wrong` bo'lib o'z o'rnida qoladi |
| `services/ingest.py` | Yozish va qayta hisoblash; bir vaqtda bitta so'rov |
| `services/api_tokens.py`, `api/routes/tokens.py` | Tokenlar |

**Tokenlarni boshqarish** (`tokens:manage` ruxsati — administrator):

| So'rov | Vazifasi |
|---|---|
| `GET /api/tokens` | Ro'yxat: avval ishlaydiganlari, keyin bekor qilinganlari |
| `POST /api/tokens` | `{"name": "Instagram bot", "scopes": ["ingest:leads"]}`. Javobdagi `token` boshqa hech qayerda ko'rinmaydi |
| `POST /api/tokens/{id}/revoke` | Bekor qilish. Takror bosilsa, hech narsa o'zgarmaydi. Bunday token bo'lmasa — 404 `token_not_found` |

- Tokenda 256 bit tasodifiy qism bor. Bazada faqat SHA-256 xeshi va bosh belgilari turadi. Yaratish va bekor qilish audit jurnaliga yoziladi, token yozilmaydi. Lid yuborilgani jurnalga yozilmaydi: aks holda har lidga bitta qator tushardi.
- **Navbat.** So'rov importlar bilan bitta qulfni bo'lishadi (`importers/service.py`), shuning uchun ikki yozuvchi bir-biriga xalaqit bermaydi. 20 soniyada navbat kelmasa, 503 qaytadi va hech narsa saqlanmaydi. Navbat kelganda token yana bir marta tekshiriladi.
- **Bot aytgan maydonlar** `leads.parse_format` da belgilanadi, masalan `api+name+district`: bu ikkisi kartochkadagidan boshqacha. Bunday lid importga tegishli bo'lmaydi (`import_batch_id` bo'sh). Import ham, sozlama o'zgargandagi qayta hisoblash ham faqat qolgan maydonlarni kartochkadan o'qiydi (`services/leads_writer.py`).
- **Reaksiya vaqtlari** uchun qoida bitta joyda: `LeadWriter`, import va API uchun bir xil.
- **Qayta hisoblash** importdagi tartibda, lekin faqat o'zgargan lidlar va ularning kunlari bo'yicha: holat → takror arizalar → solishtirish → `kpi_daily`. Hodisalar takror ariza va solishtirishga ta'sir qilmaydi, u qadamlar bajarilmaydi.

**O'lchov** (2026-12-22, sintetik 200 ming lid, 440 ming hodisa, 1 500 fuqaro; 2 yadro):

| So'rov | PostgreSQL 16 | SQLite |
|---|---|---|
| Bitta yangi lid | 0,11 s | 0,16 s |
| Bitta reaksiya | 0,08 s | 0,15 s |
| Takror yuborilgan lid | 0,02 s | 0,10 s |
| 200 ta lid, bir kunlik | 0,4 s | 0,3 s |
| 200 ta lid, 180 kunga tarqalgan | 3,3 s | 5,8 s |

Bitta lidning vaqtida eng katta ulush — solishtirish: u har safar vaucher ro'yxatini to'liq o'qiydi. 10 ming fuqaroda bu qadam 0,4 s, 50 ming fuqaroda 2,7 s.
