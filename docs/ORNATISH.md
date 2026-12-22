# Serverga o'rnatish

Bu yo'riqnoma bo'yicha panel toza serverda taxminan 30 daqiqada ishga tushadi. Buyruqlarni serverda, terminalda, ko'rsatilgan tartibda bajaring.

- [Avval o'qing: shaxsiy ma'lumotlar](#avval-oqing-shaxsiy-malumotlar)
- [1. Nima kerak](#1-nima-kerak)
- [2. Panelni ishga tushirish](#2-panelni-ishga-tushirish)
- [3. Domen va HTTPS](#3-domen-va-https)
- [4. Birinchi kirish va birinchi fayllar](#4-birinchi-kirish-va-birinchi-fayllar)
- [5. Zaxira nusxa](#5-zaxira-nusxa)
- [6. Yangilash](#6-yangilash)
- [7. Telegram Mini App](#7-telegram-mini-app)
- [8. Boshqa serverga ko'chirish](#8-boshqa-serverga-kochirish)
- [9. Muammo chiqsa](#9-muammo-chiqsa)
- [10. Sozlamalar ro'yxati](#10-sozlamalar-royxati)

## Avval o'qing: shaxsiy ma'lumotlar

Panelda real odamlarning ismi, telefoni va o'qish ma'lumoti saqlanadi. Bunday ma'lumotni qaysi serverda (qaysi mamlakatda) saqlash mumkinligini siz hal qilasiz. Bu masala «Shaxsga doir ma'lumotlar to'g'risida»gi qonun bilan tartibga solingan: [O'RQ-547, 02.07.2019](https://lex.uz/docs/-4396419), oxirgi o'zgartirishlar — [O'RQ-1125, 26.03.2026](https://lex.uz/uz/docs/-8099215) (havolalar 2026-12-22 da tekshirilgan). Bu yo'riqnoma huquqiy maslahat emas: server tanlashdan oldin yurist bilan gaplashib oling.

Texnik tomondan cheklov yo'q: panel tashqi bulut xizmatlariga bog'lanmagan, hamma narsa bitta serverda turadi va istalgan boshqa serverga ko'chiriladi (8-bo'lim).

## 1. Nima kerak

| | Kamida | Tavsiya |
|---|---|---|
| Tizim | Linux (Ubuntu 22.04 yoki yangiroq) | Ubuntu 24.04 |
| Xotira | 2 GB | 4 GB |
| Protsessor | 1 yadro | 2 yadro |
| Disk | 10 GB bo'sh joy | 20 GB |

Yana: Docker (Compose bilan), Git va serverga ulangan domen yoki subdomen, masalan `panel.sizning-domen.uz`. Botlar turgan serverda Docker va Caddy allaqachon bor bo'lsa, qayta o'rnatish shart emas: panel ularga tegmaydi.

Docker bor-yo'qligini tekshirish:

```sh
docker compose version
```

Yo'q bo'lsa, rasmiy yo'riqnoma: <https://docs.docker.com/engine/install/ubuntu/>.

## 2. Panelni ishga tushirish

**1-qadam. Kodni yuklab oling.**

```sh
git clone https://github.com/Qibraysadosi/tta-tizim.git
cd tta-tizim
```

**2-qadam. Sozlama faylini yarating.**

```sh
cp .env.example .env
chmod 600 .env
python3 -c "import secrets; print('SECRET_KEY=' + secrets.token_urlsafe(48)); print('POSTGRES_PASSWORD=' + secrets.token_hex(24))"
```

Oxirgi buyruq ikkita qator chiqaradi. `.env` faylini oching (`nano .env`) va shu ikki qatorni o'z joyiga qo'ying. Bu fayl — maxfiy: uni hech kimga yubormang, repoga qo'shmang.

**3-qadam. Ishga tushiring.** Birinchi marta 3–10 daqiqa ketadi.

```sh
docker compose -f deploy/docker-compose.yml --env-file .env up -d --build --wait
```

**4-qadam. O'zingizga hisob oching.** Parol so'raladi; bo'sh qoldirsangiz, tasodifiy parol yaratib, bir marta ko'rsatadi.

```sh
docker compose -f deploy/docker-compose.yml --env-file .env exec app \
  python -m app.cli create-admin --login shohrux --name "Shohrux Yerjanov"
```

**5-qadam. Tekshiring.**

```sh
curl http://127.0.0.1:8010/api/health
```

`{"status":"ok", …}` chiqsa, panel ishlayapti. Hozircha u faqat shu serverning ichidan ochiladi.

> **Avval sinab ko'rmoqchimisiz?** Bo'sh bazaga sintetik (o'ylab topilgan) ma'lumot yuklash mumkin:
> `docker compose -f deploy/docker-compose.yml --env-file .env exec app python -m app.cli demo --folder /data/demo`.
> Buyruq demo loginlar va parolni ko'rsatadi. Real ishni boshlashdan oldin bazani tozalang:
> `docker compose -f deploy/docker-compose.yml --env-file .env down -v` (bu **hamma** ma'lumotni o'chiradi), so'ng 3-qadamdan qaytaring.

## 3. Domen va HTTPS

1. Domen boshqaruvida `panel` nomli **A** yozuv qo'shing, qiymati — server IP manzili.
2. Serverdagi `Caddyfile` ga [deploy/Caddyfile.example](../deploy/Caddyfile.example) dagi blokni qo'shing va `panel.example.uz` o'rniga o'z domeningizni yozing.
3. Caddy sozlamasini qayta o'qiting: `caddy reload --config /etc/caddy/Caddyfile` (Caddy Docker'da bo'lsa — uning konteynerida; u holda `127.0.0.1:8010` o'rniga `host.docker.internal:8010` yoki umumiy Docker tarmog'i kerak bo'ladi).
4. Brauzerda `https://panel.sizning-domen.uz` ni oching. Sertifikatni Caddy o'zi oladi.

Caddy'siz (faqat HTTP) kirib bo'lmaydi: kirish cookie'si faqat HTTPS orqali yuboriladi. Lokal sinov uchun `.env` da `COOKIE_SECURE=false` qiling, internetda esa hech qachon bunday qoldirmang.

## 4. Birinchi kirish va birinchi fayllar

1. Login va parolingiz bilan kiring.
2. **Import** sahifasida fayllarni shu tartibda yuklang: Telegram kanali va guruh eksporti → «Kursga yozilganlar» → vaucher ro'yxati → davomat → reklama sarfi. Har bir faylni qayerdan va qanday olish — [IMPORT.md](IMPORT.md) va [IMPORT-TELEGRAM.md](IMPORT-TELEGRAM.md) da.
3. **Sozlamalar** da tanilmagan kurs va tumanlarni lug'atga qo'shing, izoh yozgan odamlarni operator qilib belgilang.
4. Xodimlarga hisob oching: Sozlamalar → Foydalanuvchilar. Har kimga o'z logini bo'lsin.

Kundalik ishlatish — [QOLLANMA.md](QOLLANMA.md).

## 5. Zaxira nusxa

Qo'lda olish:

```sh
sh deploy/backup.sh
```

Nusxalar `backups/` papkasiga tushadi, 14 kundan eskisi o'chiriladi (`KEEP_DAYS=30 sh deploy/backup.sh` — 30 kun). Har kecha soat 03:00 da avtomatik olish uchun `crontab -e` ga shu qatorni qo'shing (yo'lni o'zingiznikiga almashtiring):

```text
0 3 * * * cd /root/tta-tizim && sh deploy/backup.sh >> /var/log/tta-backup.log 2>&1
```

Nusxa shu serverning o'zida tursa, server ishdan chiqqanda u ham yo'qoladi. Haftada bir marta `backups/` ni boshqa joyga ko'chiring. Faylda odamlarning ma'lumoti bor — ochiq joyda saqlamang.

Tiklash (hozirgi baza o'rniga nusxadagisi yoziladi):

```sh
sh deploy/restore.sh backups/baza_2026-12-22_03-00.dump
```

Zaxira ishlashini bilishning yagona yo'li — tiklab ko'rish. Buni oyda bir marta sinov serverida qiling.

## 6. Yangilash

```sh
sh deploy/backup.sh
git pull
docker compose -f deploy/docker-compose.yml --env-file .env up -d --build --wait
```

Baza tuzilishi o'zgargan bo'lsa, panel ishga tushganda o'zi yangilaydi. Muammo chiqsa, oldingi versiyaga qaytish: `git checkout <oldingi commit>`, so'ng zaxiradan tiklash.

## 7. Telegram Mini App

Panelni Telegram ichida, login-parolsiz ochish uchun. Buning uchun mavjud botlardan biri yoki alohida yangi bot kerak; panel botga hech narsa yozmaydi, token faqat Telegram yuborgan imzoni tekshirishga ishlatiladi.

1. [@BotFather](https://t.me/BotFather) da: `/mybots` → bot → **Bot Settings** → **Menu Button** → havolaga `https://panel.sizning-domen.uz` ni yozing. (Yoki `/newapp` orqali alohida Mini App oching.)
2. Shu botning tokenini `.env` ga yozing: `TELEGRAM_BOT_TOKEN=…`
3. Panelni qayta ishga tushiring: `docker compose -f deploy/docker-compose.yml --env-file .env up -d`.
4. Kim kira olishini belgilang: Sozlamalar → Foydalanuvchilar → odam → **Telegram ID**. ID ni bilish oson: odam Mini App'ni ochsa, panel «hisobingiz ulanmagan» deb o'sha odamning ID raqamini ko'rsatadi, u sizga yuboradi.
5. Botni ochib, menyu tugmasini bosing — panel darrov ochilishi kerak.

Telegram ma'lumoti 24 soat amal qiladi (`TELEGRAM_INIT_MAX_AGE_MINUTES`); ilova uzoq ochiq qolsa, uni yopib qayta ochish kifoya.

## 8. Boshqa serverga ko'chirish

1. Eski serverda: `sh deploy/backup.sh`.
2. Yangi serverda 2-bo'limning 1–3-qadamlarini bajaring. `.env` faylini eski serverdan ko'chiring (`SECRET_KEY` o'zgarsa, hamma qayta kirishi kerak bo'ladi, xolos).
3. Nusxa faylini yangi serverga ko'chirib, `sh deploy/restore.sh …` bilan tiklang.
4. Domenning A yozuvini yangi IP ga o'zgartiring.
5. Hammasi ishlashiga ishonch hosil qilgach, eski serverdagi ma'lumotni o'chiring: `docker compose -f deploy/docker-compose.yml --env-file .env down -v` va `backups/` papkasi.

## 9. Muammo chiqsa

| Belgi | Sababi va yechimi |
|---|---|
| `POSTGRES_PASSWORD .env faylida yozilmagan` | `.env` yo'q yoki qiymat bo'sh. 2-qadamga qayting |
| `SECRET_KEY must be set…` | `SECRET_KEY` bo'sh yoki 32 belgidan qisqa |
| `password authentication failed for user "tta"` | Baza birinchi ishga tushganda boshqa parol bilan yaratilgan. `.env` dagi parolni o'sha qiymatga qaytaring (bo'sh bazada `down -v` qilib boshidan boshlasa ham bo'ladi) |
| Kirgandan keyin darrov chiqarib yuboradi | Panel `http://` orqali ochilgan. HTTPS dan foydalaning |
| `413` xatosi fayl yuklaganda | Fayl `MAX_UPLOAD_MB` dan katta. `.env` dagi qiymatni va Caddy'dagi `max_size` ni oshiring |
| Import «uzildi» deb turibdi | Import paytida server qayta ishga tushgan. Faylni qayta yuklang — takror qator qo'shilmaydi |
| Parol unutilgan | Yangi admin yarating (4-qadam, boshqa login bilan), so'ng eski hisobga Sozlamalarda yangi parol bering |

Jurnalni ko'rish: `docker compose -f deploy/docker-compose.yml --env-file .env logs --tail 100 app`. Jurnalda ism va telefonlar yozilmaydi.

## 10. Sozlamalar ro'yxati

Hammasi `.env` da, izohlari bilan — [.env.example](../.env.example). Qoidalar, ish vaqti, reaksiyalar ma'nosi, tabel imzolovchilari kabi ish sozlamalari esa panelning o'zida — **Sozlamalar** sahifasida.
