#!/bin/sh
# Zaxiradan tiklash: hozirgi ma'lumot o'rniga nusxadagisi qo'yiladi.
# Ishlatish (repo ildizida): sh deploy/restore.sh backups/baza_2026-12-22_03-00-00.dump
#
# Nusxa yangi, alohida bazaga o'qiladi, panelning shu versiyasiga moslanadi va tekshiriladi: panel bu paytda ishlab
# turadi. So'ng panel to'xtaydi, hozirgi holatdan nusxa olinadi va ikki baza o'rin almashadi. Panel tiklangan baza
# bilan ishga tushmasa yoki ish uzilsa, eskisi o'z joyiga qaytadi: u faqat eng oxirida o'chiriladi.
#   NO_BACKUP=1  hozirgi holatdan nusxa olinmaydi (baza buzilgani uchun olib bo'lmasa). Unda eski baza o'chirilmaydi.
# NESTED=1 — update.sh ichidan: qulf uning qo'lida.
set -eu
umask 077
export COMPOSE_PROGRESS=quiet

fail() {
    echo "$1" >&2
    exit 1
}
sql() { # sql BAZA SO'ROV
    docker compose exec -T -e PGOPTIONS='-c client_min_messages=warning' db \
        psql -qXAt -v ON_ERROR_STOP=1 -U tta -d "$1" -c "$2" < /dev/null
}
in_app() { docker compose run --rm --no-deps -T --entrypoint sh app -c "$1"; }
exists() { [ "$(sql postgres "SELECT count(*) FROM pg_database WHERE datname = '$1'")" = 1 ]; }
swap() { # swap BAZA CHETGA: panel endi BAZA bilan ishlaydi, hozirgisi CHETGA nomi bilan qoladi. Bitta amalda.
    sql postgres "SELECT pg_terminate_backend(pid) FROM pg_stat_activity WHERE datname IN ('tta', '$1')" > /dev/null
    sql postgres "ALTER DATABASE tta RENAME TO $2; ALTER DATABASE $1 RENAME TO tta"
}

# --- Fayl. Hali hech narsaga tegilmaydi.
FILE=${1:-}
[ ! -e "$FILE" ] || FILE=$(cd "$(dirname "$FILE")" && pwd)/${FILE##*/} # boshqa papkadan chaqirilsa ham topilsin
cd "$(dirname "$0")/.."
if [ -z "$FILE" ]; then
    echo "Qaysi nusxadan tiklash kerak? Masalan: sh deploy/restore.sh backups/baza_2026-12-22_03-00-00.dump" >&2
    echo "Bor nusxalar, eng yangisi oxirida:" >&2
    find backups -maxdepth 1 -name '*.dump' 2> /dev/null | sort >&2
    exit 1
fi
if [ ! -f "$FILE" ] || [ ! -s "$FILE" ]; then fail "Fayl topilmadi yoki bo'sh: $FILE"; fi
[ "$(head -c 5 "$FILE")" = PGDMP ] || fail "Bu baza nusxasi emas: $FILE. Nomi baza_ bilan boshlanib, .dump bilan tugaydigan faylni ko'rsating."

# Hisobotlar yonidagi shu nomli .tar dan olinadi.
NAME=${FILE##*/}
REPORTS=$(dirname "$FILE")/hisobotlar_${NAME#baza_}
REPORTS=${REPORTS%.dump}.tar
if [ ! -s "$REPORTS" ]; then
    echo "Diqqat: yonida ${REPORTS##*/} yo'q. Faqat baza tiklanadi, tayyor hisobotlar hozirgidek qoladi."
    REPORTS=
elif ! tar -tf "$REPORTS" > /dev/null 2>&1 || tar -tf "$REPORTS" | grep -qv '^reports/'; then
    fail "Hisobotlar nusxasi buzuq yoki boshqa dasturniki: $REPORTS. Hech narsa o'zgarmadi.
Faqat bazani tiklash uchun shu faylning nomini o'zgartiring va buyruqni takrorlang."
fi

if [ -z "${NESTED:-}" ]; then
    [ -f .env ] || fail ".env fayli yo'q. Panel shu papkaga o'rnatilganmi: $(pwd)?"
    exec 9< .env
    flock -n 9 || fail "Boshqa oynada nusxa olinyapti, tiklanyapti yoki yangilanyapti. U tugagach, qaytadan urinib ko'ring."
fi
docker compose up -d --wait db || fail "Baza ishga tushmadi, sababi yuqorida. Hech narsa o'zgarmadi. Yechimi: docs/ORNATISH.md, 9-bo'lim."

# --- Qayerda to'xtasa ham (xato, Ctrl-C, aloqa uzilishi), hamma narsa oldingi holiga qaytadi.
STAGE=tayyorlash
UNDO=
finish() {
    result=$?
    trap - EXIT
    trap '' HUP INT TERM
    set +e
    docker compose up -d --wait db
    if [ "$STAGE" = almashish ]; then
        docker compose stop app
        ! exists tta_eski || swap tta_eski tta_yangi
        in_app 'cd /data && if [ -d reports.eski ]; then rm -rf reports && mv reports.eski reports; fi' < /dev/null
    fi
    sql postgres 'DROP DATABASE IF EXISTS tta_yangi WITH (FORCE)'
    in_app 'rm -rf /data/reports.yangi' < /dev/null
    if [ "$STAGE" = tayyorlash ]; then
        echo "Tiklanmadi. Hozirgi ma'lumot o'zgarmadi." >&2
    elif docker compose up -d --wait; then
        echo "Tiklash CHIQMADI. Panel oldingi ma'lumoti bilan yana ishlayapti." >&2
    else
        echo "Tiklash CHIQMADI va panel ishga tushmadi: docs/ORNATISH.md, 9-bo'lim." >&2
        [ -z "$UNDO" ] || echo "Tiklashdan oldingi ma'lumot shu faylda: $UNDO" >&2
    fi
    exit "$result"
}
trap finish EXIT
trap 'exit 130' HUP INT TERM

# --- Tayyorlash. Joy tugab qolsa, hozirgi baza ham to'xtaydi, shuning uchun oldindan qaraladi: tiklangan baza
# nusxa faylidan 10 baravar katta, jurnali ham shuncha.
NEED_KB=$(sql postgres "SELECT coalesce(sum(pg_database_size(oid)), 0)::bigint / 4096 FROM pg_database WHERE datname = 'tta'")
NEED_KB=$((NEED_KB + $(wc -c < "$FILE") * 20 / 1024 + 100 * 1024))
FREE_KB=$(docker compose exec -T db df -Pk /var/lib/postgresql/data < /dev/null | awk 'NR == 2 { print $4 }')
[ "$FREE_KB" -ge "$NEED_KB" ] ||
    fail "Diskda joy yetmaydi: $((FREE_KB / 1024)) MB bor, $((NEED_KB / 1024)) MB kerak. Joy ochish: docs/ORNATISH.md, 9-bo'lim."

echo "Nusxa o'qilyapti va tekshirilyapti. Hozircha hech narsa o'zgarmaydi."
FOREIGN="Bu fayl buzuq, chala ko'chirilgan yoki boshqa dasturniki: $FILE"
sql postgres 'DROP DATABASE IF EXISTS tta_yangi WITH (FORCE)'
sql postgres 'CREATE DATABASE tta_yangi'
docker compose exec -T db pg_restore -U tta -d tta_yangi --no-owner --no-privileges --exit-on-error < "$FILE" || fail "$FOREIGN"
# Panel ishga tushayotganda nima qilsa, shu yerda ham o'sha bajariladi: eski nusxa yangilanadi, begonasi o'tmaydi.
# shellcheck disable=SC2016 # DATABASE_URL konteyner ichida ochiladi: parol bu yerda ko'rinmaydi
if ! LOG=$(in_app 'DATABASE_URL="${DATABASE_URL%/*}/tta_yangi" sh /usr/local/bin/panel-entrypoint true' < /dev/null 2>&1); then
    sql tta_yangi 'SELECT count(*) FROM voucher_citizens' > /dev/null 2>&1 || fail "$FOREIGN"
    case "$LOG" in
        *"Can't locate revision"*) fail "Nusxa panelning yangiroq versiyasidan olingan. Avval panelni yangilang (sh deploy/update.sh), keyin tiklang." ;;
        *) fail "$LOG
Nusxa panelning shu versiyasiga moslanmadi, sababi yuqorida." ;;
    esac
fi
COUNT="SELECT count(*) || ' ta lid (oxirgisi ' || coalesce(max(received_day)::text, 'yo''q') || '), ' ||
    (SELECT count(*) FROM users) || ' ta foydalanuvchi' FROM leads"
RESTORED=$(sql tta_yangi "$COUNT") || fail "$FOREIGN"
case "$RESTORED" in *", 0 ta "*) fail "Nusxa bo'sh: unda birorta ham foydalanuvchi yo'q." ;; esac
# Nusxadan keyin tugatilgan sessiya, masalan yo'qolgan telefondagisi, qayta ochilib qolmasin: hamma qaytadan kiradi.
[ -n "${NESTED:-}" ] || sql tta_yangi 'UPDATE users SET token_version = token_version + 1000'
sql tta_yangi 'VACUUM ANALYZE' # busiz birinchi daqiqalarda sahifalar sekin ochilardi
[ -z "$REPORTS" ] || in_app 'cd /data && rm -rf reports.yangi && mkdir reports.yangi && tar -C reports.yangi --strip-components=1 -xf -' < "$REPORTS"

# --- Savol
echo "Nusxada: $RESTORED."
echo "Hozir panelda: $(sql tta "$COUNT" 2> /dev/null || echo "o'qib bo'lmadi")."
[ "$(sql tta "SELECT count(*) FROM import_batches WHERE status = 'running'" 2> /dev/null || echo 0)" = 0 ] ||
    echo "Diqqat: hozir import ketyapti, u uziladi."
printf "Hozirgi ma'lumot nusxadagisi bilan almashadi. Davom etish uchun katta harflar bilan HA deb yozing: "
read -r ANSWER || ANSWER=
[ "$ANSWER" = "HA" ] || fail "Bekor qilindi."

# --- Almashtirish
STAGE=toxtagan
echo "Panel to'xtatilyapti, hozirgi holatdan nusxa olinyapti. Oynani yopmang."
docker compose stop app
if [ -z "${NO_BACKUP:-}" ]; then
    NESTED=1 LABEL=tiklashdan-oldin sh deploy/backup.sh
    UNDO=$(find backups -maxdepth 1 -name 'baza_2*_tiklashdan-oldin.dump' | sort | tail -n 1)
fi
sql postgres 'DROP DATABASE IF EXISTS tta_eski WITH (FORCE)' # elektr o'chib, yarmida qolgan tiklashdan
in_app 'rm -rf /data/reports.eski' < /dev/null
STAGE=almashish
swap tta_yangi tta_eski
[ -z "$REPORTS" ] || in_app 'cd /data && mkdir -p reports && mv reports reports.eski && mv reports.yangi reports' < /dev/null
echo "Panel tiklangan ma'lumot bilan ishga tushyapti, bir-ikki daqiqa kuting."
docker compose up -d --wait

# --- Panel tiklangan baza bilan ishlayapti: eskisi endi kerak emas
trap - EXIT
trap '' HUP INT TERM
set +e
in_app 'rm -rf /data/reports.eski' < /dev/null
echo "Tiklandi: $RESTORED. Panelni ochib, raqamlarni tekshiring."
[ -n "${NESTED:-}" ] ||
    echo "Hisoblar, parollar va API tokenlar ham o'sha kundagi holatiga qaytdi: keyin yopilganlarini Sozlamalarda yana yoping."
if [ -n "$UNDO" ]; then
    sql postgres 'DROP DATABASE tta_eski'
    echo "Oldingi holatga qaytmoqchi bo'lsangiz: sh deploy/restore.sh $UNDO"
else
    echo "Oldingi baza o'chirilmadi: u tta_eski nomi bilan turibdi, keyingi tiklashda o'chadi."
fi
