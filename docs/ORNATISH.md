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

Yana: Docker (Compose bilan), Git, [Caddy](https://caddyserver.com/docs/install) (HTTPS uchun) va serverga ulangan domen yoki subdomen, masalan `panel.sizning-domen.uz`. Botlar turgan serverda bular allaqachon bor bo'lsa, qayta o'rnatish shart emas: panel ularga tegmaydi.

Docker bor-yo'qligini tekshirish:

```sh
docker compose version
```

Versiya 2.21 yoki undan yangi bo'lsin (panel fayllariga kerakli imkoniyat [2.20 da](https://github.com/docker/compose/releases/tag/v2.20.0) qo'shilgan). Docker yo'q yoki eski bo'lsa, rasmiy yo'riqnoma: <https://docs.docker.com/engine/install/ubuntu/>. Botlar ishlab turgan serverda Docker'ni yangilash ularni bir necha daqiqaga to'xtatadi.

## 2. Panelni ishga tushirish

Buyruqlar `root` foydalanuvchi va `/root/tta-tizim` papkasi uchun yozilgan. Papka boshqa joyda bo'lsa, yo'lni almashtiring. Har bir blok `cd /root/tta-tizim` bilan boshlanadi, uni tashlab ketmang: xuddi shu buyruq boshqa papkada, masalan bot papkasida bajarilsa, o'sha dasturga ta'sir qiladi.

**1-qadam. Kodni yuklab oling.**

```sh
git clone https://github.com/Qibraysadosi/tta-tizim.git /root/tta-tizim
```

**2-qadam. Sozlama faylini yarating.**

```sh
cd /root/tta-tizim
sh deploy/init-env.sh
```

Buyruq `.env` faylini yaratadi, maxfiy kalit va baza parolini o'zi tanlaydi. Qo'lda hech narsa yozish shart emas. Bu fayl — maxfiy: uni hech kimga yubormang, repoga qo'shmang.

**3-qadam. Ishga tushiring.** Birinchi marta 3–10 daqiqa ketadi.

```sh
cd /root/tta-tizim
docker compose up -d --build --wait
```

`port is already allocated` yoki `address already in use` chiqsa, 8010-portni boshqa dastur band qilgan: `.env` da `PANEL_PORT` ga boshqa son yozing (masalan 8011) va buyruqni qaytaring. Caddy sozlamasida ham (3-bo'lim) shu son tursin.

**4-qadam. O'zingizga hisob oching.** `admin` va ismni o'zingiznikiga almashtiring. Parol so'raladi: yozayotganingizda ekranda ko'rinmaydi, kamida 8 belgi bo'lsin. Bo'sh qoldirsangiz, tasodifiy parol yaratib, bir marta ko'rsatadi.

```sh
cd /root/tta-tizim
docker compose exec app python -m app.cli create-admin --login admin --name "Ism Familiya"
```

**5-qadam. Tekshiring.**

```sh
curl http://127.0.0.1:8010/api/health
```

`{"status":"ok", …}` chiqsa, panel ishlayapti. Hozircha u faqat shu serverning ichidan ochiladi.

### Avval o'ylab topilgan ma'lumotda ko'rmoqchi bo'lsangiz

Demo nusxa asosiy panelga aralashmaydi: bazasi ham, porti ham alohida.

```sh
cd /root/tta-tizim
export COMPOSE_PROJECT_NAME=tta-panel-demo PANEL_PORT=8019
docker compose up -d --build --wait
docker compose exec app python -m app.cli demo
```

Oxirgi buyruq 8 000 ta soxta lidni yuklaydi (1–2 daqiqa) va uchta hisob (`admin`, `rahbar`, `operator`) parolini ko'rsatadi. Kompyuteringizdan ko'rish: `ssh -L 8019:127.0.0.1:8019 root@SERVER_IP`, so'ng brauzerda `http://localhost:8019`.

Ko'rib bo'lgach, demo nusxani bazasi bilan birga o'chiring va oynani yoping:

```sh
cd /root/tta-tizim
export COMPOSE_PROJECT_NAME=tta-panel-demo PANEL_PORT=8019
docker compose down --volumes
exit
```

## 3. Domen va HTTPS

**1-qadam.** Domen boshqaruvida `panel` nomli **A** yozuv qo'shing, qiymati — server IP manzili.

**2-qadam.** Caddy qayerda ishlayotganini aniqlang:

```sh
systemctl is-active caddy                                    # active — serverning o'zida
docker ps --format '{{.Names}}  {{.Image}}' | grep -i caddy  # qator chiqsa — Docker ichida
```

**3-qadam. Caddy serverning o'zida bo'lsa.** `/etc/caddy/Caddyfile` oxiriga [deploy/Caddyfile.example](../deploy/Caddyfile.example) dagi blokni qo'shing, `panel.example.uz` o'rniga o'z domeningizni yozing, so'ng: `sudo systemctl reload caddy`.

**3-qadam. Caddy Docker ichida bo'lsa.** Unda `127.0.0.1` — Caddy konteynerining o'zi, panel emas. Shuning uchun Caddy'ni panel tarmog'iga ulaysiz. Tarmoqni panel yaratadi, u oldin ishga tushgan bo'lsin.

1. Caddy papkasini toping (`NOMI` — 2-qadamda chiqqan birinchi so'z):

   ```sh
   docker inspect NOMI --format '{{index .Config.Labels "com.docker.compose.project.working_dir"}}'
   ```

2. O'sha papkadagi compose faylida Caddy xizmatiga tarmoq qo'shing. Xizmatda `networks` hali bo'lmasa, `default` ni ham yozing, aks holda Caddy botlardan uziladi:

   ```yaml
   services:
     caddy:
       # … bor qatorlar o'zgarmaydi
       networks: [default, tta-panel_web]

   networks:
     tta-panel_web:
       external: true
   ```

   Xizmatda `network_mode: host` yozilgan bo'lsa, tarmoq qo'shmang: bunday Caddy `127.0.0.1:8010` ni o'zi ko'radi.
3. `Caddyfile` ga namunadagi blokni qo'shing, domenni yozing va `127.0.0.1:8010` o'rniga `tta-panel:8000` qo'ying.
4. **Caddy papkasida** bajaring: `docker compose up -d`, so'ng `docker compose exec -w /etc/caddy caddy caddy reload` ([Caddy hujjati](https://caddyserver.com/docs/running)). Birinchi `caddy` — xizmat nomi, sizda boshqacha bo'lishi mumkin.

**4-qadam.** Brauzerda `https://panel.sizning-domen.uz` ni oching. Sertifikatni Caddy o'zi oladi.

Panelga `http://` orqali kirmang: kirish cookie'si faqat HTTPS orqali yuboriladi, sahifa yangilanganda qayta kirish so'raladi. Lokal sinov uchun `.env` da `COOKIE_SECURE=false` qilsa bo'ladi, internetda esa hech qachon.

## 4. Birinchi kirish va birinchi fayllar

1. Login va parolingiz bilan kiring.
2. **Import** sahifasida fayllarni shu tartibda yuklang: Telegram kanali va guruh eksporti → «Kursga yozilganlar» → vaucher ro'yxati → davomat → reklama sarfi. Har bir faylni qayerdan va qanday olish — [IMPORT.md](IMPORT.md) va [IMPORT-TELEGRAM.md](IMPORT-TELEGRAM.md) da.
3. **Sozlamalar** da tanilmagan kurs va tumanlarni lug'atga qo'shing, izoh yozgan odamlarni operator qilib belgilang.
4. Xodimlarga hisob oching: Sozlamalar → Foydalanuvchilar. Har kimga o'z logini bo'lsin.

Kundalik ishlatish — [QOLLANMA.md](QOLLANMA.md).

## 5. Zaxira nusxa

Qo'lda olish:

```sh
cd /root/tta-tizim
sh deploy/backup.sh
```

Oxirida `Tayyor: …` chiqsa, nusxa olindi. `XATO: nusxa OLINMADI` chiqsa — olinmadi, sababi yuqorida yozilgan. `backups/` papkasiga ikkita fayl tushadi: `baza_….dump` va `hisobotlar_….tar`.

**Har kecha avtomatik.** `crontab -e` ga shu qatorni qo'shing:

```text
0 3 * * * cd /root/tta-tizim && sh deploy/backup.sh >> backups/zaxira.log 2>&1
```

Soat 03:00 — server vaqti. Server UTC da bo'lsa (`date` buyrug'i ko'rsatadi), bu Toshkentda 08:00.

**Ertasi kuni albatta tekshiring,** keyin haftada bir marta: oxirgi fayllar bugungi sana bilan turibdimi, diskda joy bormi.

```sh
cd /root/tta-tizim
ls -lh backups | tail -4
df -h .
```

Fayl yo'q bo'lsa, sababi `backups/zaxira.log` da.

- 14 kundan eski nusxalar o'chiriladi. 30 kun saqlash uchun **cron qatorining o'zida** `KEEP_DAYS=30 sh deploy/backup.sh` deb yozing.
- Nusxa shu serverning o'zida tursa, server ishdan chiqqanda u ham yo'qoladi. Haftada bir marta o'z kompyuteringizga yuklab oling: `scp -r root@SERVER_IP:/root/tta-tizim/backups .` Ichida odamlarning ma'lumoti bor — ochiq joyda saqlamang.
- `.env` nusxaga kirmaydi. Uning **nusxasini** alohida, ishonchli joyda saqlang; faylning o'zi shu papkada qolsin.

**Tiklash** (hozirgi ma'lumot o'rniga nusxadagisi yoziladi):

```sh
cd /root/tta-tizim
sh deploy/restore.sh backups/baza_2026-12-22_03-00-00.dump
```

Davom etish uchun `HA` deb yozasiz. Panel avval hozirgi holatdan ham nusxa oladi, ya'ni adashib tiklasangiz, orqaga qaytish mumkin. Yonidagi `hisobotlar_….tar` o'zi tiklanadi. Fayl buzuq yoki boshqa dasturniki bo'lsa, hozirgi ma'lumot o'zgarmaydi. Oxirida nechta lid va foydalanuvchi tiklangani yoziladi: kutganingizga mosmi, qarang.

Zaxira ishlashini bilishning yagona yo'li — tiklab ko'rish. Oyda bir marta sinab ko'ring.

## 6. Yangilash

```sh
cd /root/tta-tizim
sh deploy/backup.sh && git pull && docker compose up -d --build --wait
```

Bitta qatorda yozing: nusxa olinmasa, yangilanish ham boshlanmaydi. Baza tuzilishi o'zgargan bo'lsa, panel ishga tushganda o'zi yangilaydi.

**Oldingi versiyaga qaytish.** Yangilashdan keyin kiritilgan ma'lumot yo'qoladi.

```sh
cd /root/tta-tizim
git reflog -5                              # ikkinchi qator boshidagi belgi — oldingi versiya
git checkout BELGI
docker compose build
sh deploy/restore.sh backups/baza_….dump   # yangilashdan oldin olingan nusxa
```

Keyin yana yangi versiyaga o'tish: `git checkout main`, so'ng shu bo'lim boshidagi buyruqlar.

**Oyda bir marta** Python va PostgreSQL ning xavfsizlik tuzatishlarini ham oling:

```sh
cd /root/tta-tizim
sh deploy/backup.sh && docker compose pull db && docker compose build --pull && docker compose up -d --wait
```

## 7. Telegram Mini App

Panel Telegram ichida, login va parolsiz ochiladi: telefonda, kompyuterda va <https://web.telegram.org> da. U botga hech narsa yozmaydi, token bilan faqat Telegram imzosini tekshiradi. **Tokenni parol kabi saqlang:** uni bilgan odam panelga ulangan istalgan xodim nomidan kira oladi.

> **Yordamchi bot tugmasini almashtirib yubormang.** Bitta botda menyu tugmasi bitta. Yordamchi botda u o'z Mini App'ini ochayotgan bo'lsa, panel havolasini yozsangiz, o'sha ilovaning tugmasi yo'qoladi. Shuning uchun panelga alohida bot oching.

Avval panel domen va HTTPS bilan ishlab turgan bo'lsin (3-bo'lim).

**1-qadam. Bot oching.** [@BotFather](https://t.me/BotFather) ga `/newbot` yozing. U botning nomini va `bot` bilan tugaydigan manzilini so'raydi, oxirida token beradi ([Telegram hujjati](https://core.telegram.org/bots/features)).

**2-qadam. Menyu tugmasini ulang.** @BotFather'ga `/setmenubutton` yozing yoki `/mybots` → panel boti → **Bot Settings** → **Menu Button** ni bosing. Ikki narsa kerak bo'ladi ([Telegram hujjati](https://core.telegram.org/bots/webapps#launching-mini-apps-from-the-menu-button)):

- havola: `https://panel.sizning-domen.uz`
- tugmadagi yozuv, masalan `Panel`

**3-qadam. Tokenni panelga yozing.** `.env` da `TELEGRAM_BOT_TOKEN=` qatorining davomiga, bo'sh joysiz. Saqlash — `Ctrl+O` va Enter, chiqish — `Ctrl+X`.

```sh
cd /root/tta-tizim
nano .env
docker compose up -d
```

**4-qadam. Odamlarni ulang.** Har kimning Telegram ID raqami kerak. Uni panelning o'zi aytadi:

1. Odam botni ochib, menyu tugmasini bosadi. Panel «Telegram hisobingiz ulanmagan» deydi va raqamini ko'rsatadi. U «Nusxalash» ni bosib, raqamni sizga yuboradi.
2. Siz panelni brauzerda ochasiz: Sozlamalar → Foydalanuvchilar → o'sha odam → **Telegram ID raqami**. Raqamni qo'yib, saqlaysiz.
3. U «Qayta tekshirish» ni bosadi va panelga kiradi.

O'zingizni ham shunday ulang.

**5-qadam. Tekshiring.** Panelni yopib, menyu tugmasini yana bosing: u hech narsa so'ramay ochilishi kerak.

### Panel ochilmasa

| Ekrandagi yozuv | Sababi va yechimi |
|---|---|
| Telegram hisobingiz ulanmagan | 4-qadam qilinmagan. Bloklangan hisobga ham shu yozuv chiqadi |
| Telegram orqali kirish yoqilmagan | `.env` da token yo'q yoki undan keyin `docker compose up -d` bajarilmagan |
| Telegram orqali kirish noto'g'ri sozlangan | Token boshqa botniki yoki eskisi. Menyu tugmasi qaysi botda bo'lsa, o'shaning tokeni kerak |
| Telegram kim ekaningizni aytmadi | Panel pastdagi klaviatura tugmasidan ochilgan. Menyu tugmasidan oching |
| Panel uzoq vaqt ochiq turdi | Telegram ma'lumoti 24 soat amal qiladi (`TELEGRAM_INIT_MAX_AGE_MINUTES`). Panelni yopib, qayta oching |

Har birida «Login va parol bilan kirish» tugmasi ham bor.

### Bilib qo'ying

- **Har kim faqat o'z panelini ko'radi.** Bitta telefonda ikkita Telegram hisobi bo'lsa ham, biri kirgan panel ikkinchisiga ochilmaydi.
- **«Chiqish»** panelni shu oynada yopadi. Uni Telegram'da qaytadan ochsangiz, o'zi yana kiradi.
- **Telefon yo'qolsa:** Sozlamalar → Foydalanuvchilar → odam → Telegram ID raqamini o'chiring va yangi parol bering. Yangi parol hisobning hamma ochiq oynalarini shu zahoti chiqaradi.
- **Token begona qo'lga tushsa:** @BotFather'da `/token` bilan yangisini oling va 3-qadamni takrorlang.
- **Hisobot fayllari.** Telegram «yuklab olinsinmi?» deb o'zi so'raydi va o'zi yuklab oladi. Buning uchun panel unga 5 daqiqalik havola beradi. Havola faylni parolsiz ochadi va Telegram uni avval [o'z serverida tekshiradi](https://core.telegram.org/api/web-events). Ism va telefonlar bor faylni bu yo'l bilan bergingiz kelmasa, uni brauzerdan yuklab oling. 2024-yil noyabridan eski ilova havolani telefon brauzerida ochadi.
- **Alohida bot ochgingiz kelmasa,** bitta botga menyu tugmasidan tashqari `https://t.me/BOT/NOM` ko'rinishidagi havola bilan ochiladigan ilova ham qo'shsa bo'ladi: @BotFather'da `/newapp` `[TEKSHIRILSIN]`. Unda `.env` ga o'sha botning tokeni yoziladi.

Telegram hujjatlari 2026-12-22 da tekshirilgan.

## 8. Boshqa serverga ko'chirish

`YANGI_IP` — yangi server manzili. Tartibini o'zgartirmang: `.env` yangi serverda panel birinchi marta ishga tushishidan **oldin** turishi kerak.

1. **Yangi serverda** kodni yuklab oling (2-bo'lim, 1-qadam). Hali hech narsani ishga tushirmang.
2. **Eski serverda** panelni to'xtating, nusxa oling va fayllarni yuboring. Shundan keyin eski panelga ma'lumot kiritilmaydi.

   ```sh
   cd /root/tta-tizim
   docker compose stop app
   sh deploy/backup.sh
   ssh root@YANGI_IP 'mkdir -p /root/tta-tizim/backups'
   scp .env root@YANGI_IP:/root/tta-tizim/
   scp backups/baza_….dump backups/hisobotlar_….tar root@YANGI_IP:/root/tta-tizim/backups/
   ```

3. **Yangi serverda** ishga tushiring va tiklang:

   ```sh
   cd /root/tta-tizim
   docker compose up -d --build --wait
   sh deploy/restore.sh backups/baza_….dump
   ```

4. Yangi serverda Caddy'ni sozlang (3-bo'lim) va zaxira uchun cron qatorini qo'shing (5-bo'lim).
5. Domenning A yozuvini yangi IP ga o'zgartiring, panelni ochib tekshiring.
6. Hammasi ishlaganiga ishonch hosil qilgach, eski serverni tozalang: cron qatorini olib tashlang, so'ng `cd /root/tta-tizim && docker compose down -v` (**hamma** ma'lumotni o'chiradi) va `backups/`, `.env` fayllarini o'chiring.

## 9. Muammo chiqsa

Avval jurnalni oching, so'ng jadvaldan o'sha yozuvni qidiring:

```sh
cd /root/tta-tizim
docker compose ps
docker compose logs --tail 60 app
```

| Yozuv yoki belgi | Sababi va yechimi |
|---|---|
| `no configuration file provided` yoki `.env: no such file` | Boshqa papkadasiz: `cd /root/tta-tizim`. Papka to'g'ri bo'lsa, `.env` yo'q: 2-bo'lim, 2-qadam |
| `POSTGRES_PASSWORD .env faylida yozilmagan` | `.env` da qiymat bo'sh qolgan. Saqlab qo'ygan nusxangizdan qaytaring. Panel hali ishga tushmagan bo'lsa: `rm .env && sh deploy/init-env.sh` |
| `SECRET_KEY yozilmagan yoki 32 belgidan qisqa…` | Xabarda aytilganidek: `.env` dagi `SECRET_KEY` ni to'ldiring |
| `password authentication failed for user "tta"` | `.env` dagi parol bazanikidan boshqa, masalan `.env` yo'qolib, yangisi yaratilgan. **Ma'lumot joyida, hech narsani o'chirmang.** Jadval ostidagi buyruq bazaga yangi parolni beradi |
| `port is already allocated`, `address already in use` | Port band: `.env` da `PANEL_PORT` ni o'zgartiring, Caddy sozlamasida ham |
| Sahifa yangilansa, qayta kirish so'raydi | Panel `http://` orqali ochilgan. HTTPS dan foydalaning |
| Fayl yuklaganda `413` | Fayl `MAX_UPLOAD_MB` dan katta. `.env` dagi qiymatni va Caddy'dagi `max_size` ni oshiring, so'ng `docker compose up -d` |
| Import «uzildi» deb turibdi | Import paytida server qayta ishga tushgan. Faylni qayta yuklang — takror qator qo'shilmaydi |
| Tiklash yarmida uzildi, panel ochilmayapti | `docker compose up -d --wait`. Hozirgi ma'lumot joyida; tiklashni qaytadan boshlang |
| Tiklashdan keyin `Can't locate revision` | Nusxa yangiroq versiyadan. `git checkout main && git pull`, so'ng `docker compose up -d --build --wait` |
| Tiklash nusxa ololmay to'xtadi | Avval diskni tekshiring: `df -h .` Joy bo'lsa, hozirgi baza buzilgan: `NO_BACKUP=1 sh deploy/restore.sh …` |
| Parol unutilgan | Yangi admin yarating (2-bo'lim, 4-qadam, boshqa login bilan), so'ng eski hisobga Sozlamalarda yangi parol bering |

Baza parolini `.env` dagiga moslash (hech narsani o'chirmaydi):

```sh
cd /root/tta-tizim
docker compose up -d
docker compose exec db sh -c "psql -U tta -c \"ALTER ROLE tta PASSWORD '\$POSTGRES_PASSWORD'\""
docker compose up -d --wait
```

Panel jurnaliga qidiruv so'zlari, ism va telefonlar yozilmaydi. Caddy esa panel o'chiq turgan paytdagi so'rovlar manzilini o'z jurnaliga yozadi, unda qidirilgan ism ham bo'lishi mumkin.

## 10. Sozlamalar ro'yxati

Hammasi `.env` da, izohlari bilan — [.env.example](../.env.example). `.env` o'zgargach: `cd /root/tta-tizim && docker compose up -d` (`restart` yetmaydi). Qoidalar, ish vaqti, reaksiyalar ma'nosi, tabel imzolovchilari kabi ish sozlamalari esa panelning o'zida — **Sozlamalar** sahifasida.
