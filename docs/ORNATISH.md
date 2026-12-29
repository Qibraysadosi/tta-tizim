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

Protsessor eng ko'p katta faylni yuklash paytida ishlaydi. 50 000 qatorli ro'yxatni qayta yuklash GitHub'ning sinov serverida 14–58 soniya oldi; birinchi yuklash va katta davomat fayli 1–3 daqiqa, bir yadroli yoki sekinroq serverda bundan ham ko'p vaqt oladi. Yuklash fonda boradi, sahifalar shu payt ham ochiladi.

Yana: serverga ulangan domen yoki subdomen, masalan `panel.sizning-domen.uz`. Botlar turgan serverga ham o'rnatsa bo'ladi: panel ularga tegmaydi.

Buyruqlar `root` foydalanuvchi uchun yozilgan. Serverga boshqa nom bilan kirsangiz (masalan `ubuntu`), avval `sudo -i` deb yozing.

**Kerakli dasturlar.** Docker bor bo'lsa, bu buyruqlar unga tegmaydi, yo'q bo'lsa — o'rnatadi:

```sh
apt-get update
apt-get install -y git curl cron
command -v docker || apt-get install -y docker.io docker-compose-v2 docker-buildx
docker compose version
```

Oxirgi qatorda 2.21 yoki undan yangi versiya chiqsin (panel fayllariga kerakli imkoniyat [2.20 da](https://github.com/docker/compose/releases/tag/v2.20.0) qo'shilgan; Ubuntu 24.04 omborida 2.40, 2026-12-29 da tekshirilgan). Docker bor-u, versiya eski bo'lsa yoki chiqmasa, rasmiy yo'riqnoma: <https://docs.docker.com/engine/install/ubuntu/>. Botlar ishlab turgan serverda Docker'ni yangilash ularni bir necha daqiqaga to'xtatadi.

**Xotira 4 GB dan kam bo'lsa,** diskdan 2 GB zaxira xotira (swap) ajrating. Busiz panelni yig'ish paytida xotira yetmay, serverdagi boshqa dastur ham to'xtab qolishi mumkin. Swap allaqachon bor bo'lsa, buyruq hech narsa qilmaydi:

```sh
[ -n "$(swapon --show)" ] || { fallocate -l 2G /swapfile && chmod 600 /swapfile && mkswap /swapfile && swapon /swapfile && echo '/swapfile none swap sw 0 0' >> /etc/fstab; }
```

## 2. Panelni ishga tushirish

Buyruqlar `/root/tta-tizim` papkasi uchun yozilgan. Papka boshqa joyda bo'lsa, yo'lni almashtiring. Har bir blok `cd /root/tta-tizim` bilan boshlanadi, uni tashlab ketmang: xuddi shu buyruq boshqa papkada, masalan bot papkasida bajarilsa, o'sha dasturga ta'sir qiladi.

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

Demo nusxa asosiy panelga aralashmaydi: nomi (`-p tta-panel-demo`), bazasi va porti alohida. Avval 2-qadamdagi `.env` yaratilgan bo'lsin.

```sh
cd /root/tta-tizim
PANEL_PORT=8019 docker compose -p tta-panel-demo up -d --build --wait
docker compose -p tta-panel-demo exec app python -m app.cli demo
```

Oxirgi buyruq 8 000 ta soxta lidni yuklaydi (1–2 daqiqa) va uchta hisob (`admin`, `rahbar`, `operator`) parolini ko'rsatadi. Kompyuteringizdan ko'rish: `ssh -L 8019:127.0.0.1:8019 root@SERVER_IP`, so'ng brauzerda `http://localhost:8019`.

Ko'rib bo'lgach, demo nusxani bazasi bilan birga o'chiring. **`-p tta-panel-demo` ni tushirib qoldirmang:** usiz bu buyruq asosiy panelning bazasini o'chiradi.

```sh
cd /root/tta-tizim
docker compose -p tta-panel-demo down --volumes
```

## 3. Domen va HTTPS

**1-qadam.** Domen boshqaruvida `panel` nomli **A** yozuv qo'shing, qiymati — server IP manzili.

**2-qadam.** Caddy qayerda ishlayotganini aniqlang:

```sh
systemctl is-active caddy                                    # active — serverning o'zida
docker ps --format '{{.Names}}  {{.Image}}' | grep -i caddy  # qator chiqsa — Docker ichida
ss -ltnp | grep -E ':(80|443) '                              # 80 va 443-portlarni kim egallagan
```

Birinchisi `inactive` desa va ikkinchisi hech narsa ko'rsatmasa, Caddy yo'q. Uchinchisi ham bo'sh bo'lsa, uni o'rnating: `apt-get install -y caddy`. Portlarni boshqa dastur (masalan `nginx`) egallagan bo'lsa, Caddy o'rnatmang: saytlaringiz to'xtab qoladi, panelni o'sha dasturga ulashni dasturchidan so'rang.

**3-qadam. Caddy serverning o'zida bo'lsa.** Birinchi qatorda o'z domeningizni yozing. Buyruqlar [namunadagi blokni](../deploy/Caddyfile.example) Caddy sozlamasiga qo'shadi, tekshiradi va to'g'ri bo'lsagina qo'llaydi.

```sh
DOMEN=panel.sizning-domen.uz
cp /etc/caddy/Caddyfile /etc/caddy/Caddyfile.oldingi
grep -q "$DOMEN" /etc/caddy/Caddyfile || sed "s/panel.example.uz/$DOMEN/" /root/tta-tizim/deploy/Caddyfile.example >> /etc/caddy/Caddyfile
sudo -u caddy caddy validate --config /etc/caddy/Caddyfile && systemctl reload caddy
```

`Valid configuration` chiqmasa, eski sozlamani qaytaring, aks holda server qayta yonganda Caddy ishga tushmaydi: `cp /etc/caddy/Caddyfile.oldingi /etc/caddy/Caddyfile`.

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
4. **Caddy papkasida** bajaring: `docker compose up -d`, so'ng `docker compose exec -w /etc/caddy caddy caddy reload` ([Caddy hujjati](https://caddyserver.com/docs/running)). Birinchi `caddy` — xizmat nomi, sizda boshqacha bo'lishi mumkin. Xato chiqsa, `Caddyfile` ni avvalgi holiga qaytaring: server qayta yonganda Caddy buzuq fayl bilan ishga tushmaydi.

**4-qadam.** Brauzerda `https://panel.sizning-domen.uz` ni oching. Sertifikatni Caddy o'zi oladi. Sahifa ochilmasa, 80 va 443-portlar yopiq bo'lishi mumkin: `ufw status` ga `active` chiqsa, `ufw allow 80/tcp && ufw allow 443/tcp`; provayder panelidagi firewall'ni ham qarang.

Panelga `http://` orqali kirmang: kirish cookie'si faqat HTTPS orqali yuboriladi, sahifa yangilanganda qayta kirish so'raladi. Lokal sinov uchun `.env` da `COOKIE_SECURE=false` qilsa bo'ladi, internetda esa hech qachon.

## 4. Birinchi kirish va birinchi fayllar

1. Login va parolingiz bilan kiring.
2. Qo'llanmadagi [«Birinchi kun»](QOLLANMA.md#birinchi-kun) ni boshidan oxirigacha bajaring. Tartibi muhim: avval sozlamalar, keyin fayllar. Kartochka so'zlari birinchi fayldan oldin to'g'rilanmasa, lidlarning bir qismi chala o'qiladi.

Kundalik ishlatish ham shu [qo'llanmada](QOLLANMA.md).

## 5. Zaxira nusxa

Qo'lda olish:

```sh
cd /root/tta-tizim
sh deploy/backup.sh
```

Oxirida `Tayyor: … (… ta lid, … KB)` chiqsa, nusxa olindi: lidlar soni panelnikiga mosmi, qarang. `XATO … nusxa OLINMADI` chiqsa — olinmadi, sababi yuqorida yozilgan. `backups/` papkasiga ikkita fayl tushadi: `baza_….dump` va `hisobotlar_….tar`.

**Har kecha avtomatik.** Shu buyruqlarni bir marta bajaring (qayta bajarilsa ham zarari yo'q). Serverdagi boshqa vazifalar o'zgarmaydi:

```sh
cd /root/tta-tizim
mkdir -p backups
(crontab -l 2>/dev/null | grep -v 'tta-tizim && sh deploy/backup.sh'; echo '0 3 * * * cd /root/tta-tizim && sh deploy/backup.sh >> backups/zaxira.log 2>&1') | crontab -
crontab -l
```

Oxirgi buyruq ro'yxatni ko'rsatadi, unda `deploy/backup.sh` qatori bo'lsin. Soat 03:00 — server vaqti. Server UTC da bo'lsa (`date` buyrug'i ko'rsatadi), bu Toshkentda 08:00.

**Ertasi kuni albatta tekshiring,** keyin haftada bir marta. Nusxa 2 kundan ortiq olinmasa, panelning bosh sahifasida ogohlantirish chiqadi, lekin disk to'lib borayotganini panel aytmaydi. Oxirgi fayllar bugungi sana bilan turibdimi, jurnalda `XATO` yo'qmi, diskda joy bormi:

```sh
cd /root/tta-tizim
ls -lh backups | tail -n 5
tail -n 3 backups/zaxira.log
df -h .
```

- 14 kundan eski nusxalar o'chiriladi, lekin eng yangi 7 tasi har doim qoladi. 30 kun saqlash uchun **cron qatorining o'zida** `KEEP_DAYS=30 sh deploy/backup.sh` deb yozing. Biror nusxa hech qachon o'chmasin desangiz, ikkala faylining nomidagi sanani so'zga almashtiring: `baza_muhim.dump` va `hisobotlar_muhim.tar`.
- Yangi nusxa oldingilaridan ikki baravardan ham kichik chiqsa, bu ma'lumot yo'qolgan bo'lishi mumkinligini bildiradi: `DIQQAT` yoziladi va eski nusxalar o'chirilmaydi.
- Nusxa shu serverning o'zida tursa, server ishdan chiqqanda u ham yo'qoladi. Haftada bir marta **o'z kompyuteringizda** yuklab oling: `scp -r root@SERVER_IP:/root/tta-tizim/backups .` Ichida odamlarning ma'lumoti bor — ochiq joyda saqlamang.
- `.env` nusxaga kirmaydi. Uning **nusxasini** alohida, ishonchli joyda saqlang; faylning o'zi shu papkada qolsin.
- Panelga yuklagan asl fayllaringiz (eksportlar) ham kirmaydi: ular importdan keyin serverdan o'chiriladi, asli o'zingizda qolsin.

**Tiklash** (hozirgi ma'lumot o'rniga nusxadagisi qo'yiladi). `sh deploy/restore.sh` ni faylsiz yozsangiz, bor nusxalar ro'yxati chiqadi:

```sh
cd /root/tta-tizim
sh deploy/restore.sh backups/baza_2026-12-22_03-00-00.dump
```

1. Nusxa avval alohida bazaga o'qiladi va tekshiriladi. Panel bu paytda ishlab turadi. Fayl buzuq yoki boshqa dasturniki bo'lsa, shu yerda to'xtaydi va hech narsa o'zgarmaydi.
2. Nusxada va hozir panelda nechta lid va foydalanuvchi borligi yoziladi. Mos bo'lsa, `HA` deb yozing.
3. Panel bir-ikki daqiqaga to'xtaydi: hozirgi holatdan ham nusxa olinadi (`baza_…_tiklashdan-oldin.dump`) va ma'lumot almashadi. Panel tiklangan ma'lumot bilan ishga tushmasa yoki aloqa uzilsa, oldingisi o'zi qaytadi.
4. Adashib tiklagan bo'lsangiz, oxirgi qatorda oldingi holatga qaytish buyrug'i tayyor turadi.

Tiklangach, hamma qaytadan kiradi. **Sozlamalar → Foydalanuvchilar** va **API tokenlar** ni qarab chiqing: nusxa olingandan keyin o'chirilgan hisob va to'xtatilgan token yana ishlaydi, almashtirilgan parol esa yana eskisi bo'ladi. Ularni qaytadan yoping.

Zaxira ishlashini bilishning yagona yo'li — tiklab ko'rish. Oyda bir marta sinab ko'ring.

## 6. Yangilash

Yangi versiya chiqqanda, lekin kamida oyda bir marta: Python va PostgreSQL ning xavfsizlik tuzatishlari ham shu buyruq bilan keladi.

```sh
cd /root/tta-tizim
sh deploy/update.sh
```

Yangi versiya yig'ilayotganda (3–10 daqiqa) panel ishlab turadi, keyin bir-ikki daqiqaga to'xtaydi: nusxa olinadi (`baza_…_yangilashdan-oldin.dump`) va yangisi ishga tushadi. Ishga tushmasa, oldingi versiya va ma'lumot o'zi qaytadi, sababi `backups/yangilash-xatosi.log` da qoladi.

**Keyinroq oldingi versiyaga qaytish.** Muammo ikki hafta ichida bilinsa, qaytsa bo'ladi (kerakli nusxa shuncha saqlanadi). Yangilashdan keyin kiritilgan ma'lumot panelda qolmaydi, u `baza_…_tiklashdan-oldin.dump` faylida saqlanadi.

```sh
cd /root/tta-tizim
git reset --keep oldingi && docker tag tta-panel:oldingi tta-panel && sh deploy/restore.sh "$(ls backups/baza_2*_yangilashdan-oldin.dump | tail -n 1)"
```

Fikringizdan qaytsangiz yoki xato chiqsa, `sh deploy/update.sh` yana eng yangi versiyani qo'yadi.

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

1. Odam botni ochib, menyu tugmasini bosadi. Panel «Telegram hisobingiz ulanmagan» deydi va raqamini ko'rsatadi. U «Nusxalash»ni bosib, raqamni sizga yuboradi.
2. Siz panelni brauzerda ochasiz: Sozlamalar → Foydalanuvchilar → o'sha odam → **Telegram ID raqami**. Raqamni qo'yib, saqlaysiz.
3. U «Qayta tekshirish»ni bosadi va panelga kiradi.

O'zingizni ham shunday ulang. Botning o'zi `/start` ga ham javob yozmaydi, shunday bo'lishi kerak: odam xabar yozmaydi, pastdagi «Panel» tugmasini bosadi.

**5-qadam. Tekshiring.** Panelni yopib, menyu tugmasini yana bosing: u hech narsa so'ramay ochilishi kerak.

### Panel ochilmasa

| Ekrandagi yozuv | Sababi va yechimi |
|---|---|
| Telegram hisobingiz ulanmagan | 4-qadam qilinmagan. Bloklangan hisobga ham shu yozuv chiqadi |
| Telegram orqali kirish yoqilmagan | `.env` da token yo'q yoki undan keyin `docker compose up -d` bajarilmagan |
| Telegram orqali kirish noto'g'ri sozlangan | Token hozir almashtirilgan bo'lsa, panelni yopib, qayta ochish kifoya. Bo'lmasa, `.env` dagi token boshqa botniki yoki eskisi: menyu tugmasi qaysi botda bo'lsa, o'shaning tokeni kerak |
| Telegram kim ekaningizni aytmadi | Panel pastdagi klaviatura tugmasidan ochilgan. Menyu tugmasidan oching |
| Panel uzoq vaqt ochiq turdi | Telegram ma'lumoti 24 soat amal qiladi (`TELEGRAM_INIT_MAX_AGE_MINUTES`). Panelni yopib, qayta oching. Darhol yana shu yozuv chiqsa, serverning soati orqada: `date` bilan ko'ring |

Har birida «Login va parol bilan kirish» tugmasi ham bor.

### Bilib qo'ying

- **Har kim faqat o'z panelini ko'radi.** Bitta telefonda ikkita Telegram hisobi bo'lsa ham, biri kirgan panel ikkinchisiga ochilmaydi.
- **«Chiqish»** panelni shu oynada yopadi. Uni Telegram'da qaytadan ochsangiz, o'zi yana kiradi.
- **Telefon yo'qolsa:** Sozlamalar → Foydalanuvchilar → odam → Telegram ID raqamini o'chiring va yangi parol bering. Yangi parol hisobning hamma ochiq oynalarini shu zahoti chiqaradi.
- **Token begona qo'lga tushsa:** @BotFather'da [`/token`](https://core.telegram.org/bots/features) bilan yangisini oling va 3-qadamni takrorlang. Yangi token eskisidan **farq qilishi shart**. Bir xil bo'lsa, eskisi hali ishlayapti: `/mybots` → bot → **API Token** → **Revoke current token** ni bosing `[TEKSHIRILSIN]`.
- **web.telegram.org da parol bilan kirmang.** U yerda brauzer kirishni eslab qolmaydi va yarim soatda parolni yana so'raydi. Telegram hisobi ulanmagan odam panelni o'z manzilida, brauzerda ochsin.
- **Hisobot fayllari.** Telegram «yuklab olinsinmi?» deb o'zi so'raydi va o'zi yuklab oladi. Buning uchun panel unga 5 daqiqalik havola beradi. Havola faylni parolsiz ochadi va Telegram uni avval [o'z serverida tekshiradi](https://core.telegram.org/api/web-events). Ism va telefonlar bor faylni bu yo'l bilan bergingiz kelmasa, uni brauzerdan yuklab oling. 2024-yil noyabridan eski ilova havolani telefon brauzerida ochadi.
- **Alohida bot ochgingiz kelmasa,** bitta botga menyu tugmasidan tashqari `https://t.me/BOT/NOM` ko'rinishidagi havola bilan ochiladigan ilova ham qo'shsa bo'ladi: @BotFather'da `/newapp` `[TEKSHIRILSIN]`. Unda `.env` ga o'sha botning tokeni yoziladi.

Telegram hujjatlari 2026-12-22 va 2026-12-29 da tekshirilgan. `[TEKSHIRILSIN]` belgili ikki joy ularda topilmadi.

## 8. Boshqa serverga ko'chirish

`YANGI_IP` — yangi server manzili. Tartibini o'zgartirmang: `.env` yangi serverda panel birinchi marta ishga tushishidan **oldin** turishi kerak.

1. **Yangi serverda** kerakli dasturlarni o'rnating (1-bo'lim) va kodni yuklab oling (2-bo'lim, 1-qadam). Hali hech narsani ishga tushirmang.
2. **Eski serverda** panelni to'xtating, nusxa oling va eng yangi nusxani yuboring. Shundan keyin eski panelga ma'lumot kiritilmaydi.

   ```sh
   cd /root/tta-tizim
   docker compose stop app
   sh deploy/backup.sh
   ssh root@YANGI_IP 'mkdir -p -m 700 /root/tta-tizim/backups'
   scp .env root@YANGI_IP:/root/tta-tizim/
   scp $(ls backups/baza_2*.dump | tail -n 1) $(ls backups/hisobotlar_2*.tar | tail -n 1) root@YANGI_IP:/root/tta-tizim/backups/
   ```

3. **Yangi serverda** ishga tushiring va tiklang:

   ```sh
   cd /root/tta-tizim
   docker compose up -d --build --wait
   sh deploy/restore.sh "$(ls backups/baza_2*.dump | tail -n 1)"
   ```

4. Yangi serverda Caddy'ni sozlang (3-bo'lim) va har kecha nusxa olishni yoqing (5-bo'lim).
5. Domenning A yozuvini yangi IP ga o'zgartiring, panelni ochib tekshiring.
6. Hammasi ishlaganiga ishonch hosil qilgach, eski serverni tozalang. Unda Caddy Docker ichida bo'lsa, avval uning compose faylidan `tta-panel_web` qatorlarini olib tashlab, Caddy papkasida `docker compose up -d` qiling. Keyin `crontab -e` da `deploy/backup.sh` qatorini olib tashlang, so'ng `cd /root/tta-tizim && docker compose down -v` (**hamma** ma'lumotni o'chiradi) va `backups/`, `.env` fayllarini o'chiring.

### Eski server ishdan chiqqan bo'lsa

Kompyuteringizga yuklab olgan nusxalar yetarli (5-bo'lim). Yuqoridagi 1-qadamni bajaring, keyin **kompyuteringizda**, `backups` papkasi va `.env` nusxasi turgan joyda:

```sh
scp -r backups root@YANGI_IP:/root/tta-tizim/
scp .env root@YANGI_IP:/root/tta-tizim/
```

So'ng 3–5-qadamlar. `.env` saqlanmagan bo'lsa, yangi serverda `sh deploy/init-env.sh` bilan yangisini yarating: ma'lumot baribir to'liq tiklanadi, faqat hamma qaytadan kiradi va Telegram tokeni qayta yoziladi (7-bo'lim).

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
| `service "db" is not running` | Baza to'xtagan: `docker compose up -d --wait`. Yana to'xtasa, sababi: `docker compose logs --tail 30 db` |
| `No space left on device`, «Diskda joy kam», «Diskda joy yetmaydi» | Disk to'lgan. Joy ochish buyruqlari jadval ostida |
| `POSTGRES_PASSWORD .env faylida yozilmagan` | `.env` da qiymat bo'sh qolgan. Saqlab qo'ygan nusxangizdan qaytaring. Nusxa yo'q bo'lsa: `rm .env && sh deploy/init-env.sh`, so'ng keyingi qatorga qarang |
| `password authentication failed for user "tta"` | `.env` dagi parol bazanikidan boshqa, masalan `.env` yo'qolib, yangisi yaratilgan. **Ma'lumot joyida, hech narsani o'chirmang.** Jadval ostidagi buyruq bazaga yangi parolni beradi |
| `SECRET_KEY yozilmagan yoki 32 belgidan qisqa…` | Xabarda aytilganidek: `.env` dagi `SECRET_KEY` ni to'ldiring |
| `port is already allocated`, `address already in use` | Port band: `.env` da `PANEL_PORT` ni o'zgartiring, Caddy sozlamasida ham |
| Sahifa yangilansa, qayta kirish so'raydi | Panel `http://` orqali ochilgan. HTTPS dan foydalaning |
| Fayl yuklaganda `413` | Fayl `MAX_UPLOAD_MB` dan katta. `.env` dagi qiymatni va Caddy'dagi `max_size` ni oshiring, so'ng `docker compose up -d` |
| Import «uzildi» deb turibdi | Import paytida server qayta ishga tushgan. Faylni qayta yuklang — takror qator qo'shilmaydi |
| Tiklash yoki yangilash paytida server o'chib qoldi | `docker compose up -d --wait`, so'ng o'sha buyruqni qaytadan bajaring. Uzilishdan oldingi ma'lumot `backups/` da: o'sha payt olingan `…_tiklashdan-oldin.dump` yoki `…_yangilashdan-oldin.dump` |
| «… panel ishga tushmadi» (tiklash yoki yangilashdan keyin) | Ma'lumot ekranda nomi yozilgan faylda, uni o'chirmang. Avval diskda joy borligini ko'ring (`df -h .`), so'ng o'sha fayldan tiklang |
| «Panel ishga tushmadi: baza javob bermayapti yoki …» | Haqiqiy sababi shu yozuvning tepasida: jadvaldan o'shani qidiring. Server endi yongan bo'lsa, bir daqiqa kuting: panel bazani o'zi kutib oladi |
| `Can't locate revision` | Baza yangiroq versiyaniki, kod esa eski. `sh deploy/update.sh` |
| Tiklash nusxa ololmay to'xtadi | Sababi ekranda. Disk to'lmagan bo'lsa, hozirgi baza buzilgan: `NO_BACKUP=1 sh deploy/restore.sh backups/baza_….dump`. Unda buzilgan baza ham o'chirilmaydi, keyingi tiklashgacha turadi |
| Parol unutilgan | Yangi admin yarating (2-bo'lim, 4-qadam, boshqa login bilan), so'ng eski hisobga Sozlamalarda yangi parol bering |

**Internetdagi maslahatlardan ehtiyot bo'ling.** `docker compose down -v`, `docker volume rm`, `docker system prune --volumes` xatoni «tuzatadi», chunki bazani butunlay o'chiradi.

**Disk to'lsa.** Qayerda joy borligini ko'ring va keraksiz oraliq fayllarni o'chiring. Bu buyruqlar bazaga, nusxalarga va ishlab turgan botlarga tegmaydi:

```sh
df -h /
du -sh /root/tta-tizim/backups
docker image prune -f
docker builder prune -f
journalctl --vacuum-size=200M
```

Yetmasa, `backups/` dagi eng eski nusxalarni avval kompyuteringizga yuklab oling, keyin serverdan o'chiring.

**Baza paroli.** Uni `.env` dagiga moslash (hech narsani o'chirmaydi):

```sh
cd /root/tta-tizim
docker compose up -d
docker compose exec db sh -c "psql -U tta -c \"ALTER ROLE tta PASSWORD '\$POSTGRES_PASSWORD'\""
docker compose up -d --wait
```

**Baza umuman ishga tushmasa** va disk to'lmagan bo'lsa (masalan, elektr o'chgandan keyin `docker compose ps` da `db` doim `Restarting`), buzilgan bazani chetga olib, oxirgi nusxadan tiklang. Buzilgani `tta-panel_db_buzilgan` nomi bilan saqlanib qoladi:

```sh
cd /root/tta-tizim
docker compose rm --stop --force
docker run --rm -v tta-panel_db_data:/baza:ro -v tta-panel_db_buzilgan:/chetga postgres:16-alpine cp -a /baza/. /chetga/ && docker volume rm tta-panel_db_data
docker compose up -d --wait
sh deploy/restore.sh "$(ls backups/baza_2*.dump | tail -n 1)"
```

Panel jurnaliga qidiruv so'zlari, ism va telefonlar yozilmaydi. Caddy esa panel o'chiq turgan paytdagi so'rovlar manzilini o'z jurnaliga yozadi, unda qidirilgan ism ham bo'lishi mumkin.

## 10. Sozlamalar ro'yxati

Hammasi `.env` da, izohlari bilan — [.env.example](../.env.example). `.env` o'zgargach: `cd /root/tta-tizim && docker compose up -d` (`restart` yetmaydi). Qoidalar, ish vaqti, reaksiyalar ma'nosi, tabel imzolovchilari kabi ish sozlamalari esa panelning o'zida — **Sozlamalar** sahifasida.
