#!/bin/sh
# Zaxiradan tiklash. DIQQAT: hozirgi ma'lumot o'chib, o'rniga nusxadagisi yoziladi.
# Ishlatish (repo ildizida): sh deploy/restore.sh backups/baza_2026-12-22_03-00-00.dump
# Avval hozirgi holatdan ham nusxa olinadi. Baza buzilgani uchun nusxa olib bo'lmasa: NO_BACKUP=1 sh deploy/restore.sh …
set -eu
cd "$(dirname "$0")/.."
FILE=${1:?Nusxa faylini ko\'rsating: sh deploy/restore.sh backups/baza_….dump}
test -s "$FILE" || { echo "Fayl topilmadi yoki bo'sh: $FILE" >&2; exit 1; }

# Hisobotlar yonidagi shu nomli .tar dan olinadi. U bazaga tegishdan oldin tekshiriladi.
case "$FILE" in
    *baza_*.dump) REPORTS=$(echo "$FILE" | sed 's/baza_\([^/]*\)\.dump$/hisobotlar_\1.tar/') ;;
    *) REPORTS= ;;
esac
if [ ! -s "$REPORTS" ]; then
    echo "Diqqat: yonida hisobotlar_….tar topilmadi. Faqat baza tiklanadi, tayyor hisobotlar hozirgidek qoladi."
    REPORTS=
elif ! tar -tf "$REPORTS" > /dev/null 2>&1; then
    echo "Hisobotlar nusxasi buzuq: $REPORTS. Hech narsa o'zgarmadi." >&2
    exit 1
fi

printf 'Hozirgi baza %s bilan almashtiriladi. Davom etish uchun HA deb yozing: ' "$FILE"
read -r ANSWER || ANSWER=
[ "$ANSWER" = "HA" ] || { echo "Bekor qilindi."; exit 1; }

sql() { docker compose exec -T db psql -qXAt -v ON_ERROR_STOP=1 -U tta -d "$1" -c "$2" < /dev/null; }

# Tiklash qayerda to'xtasa ham (xato, Ctrl-C, aloqa uzilishi), panel o'chiq qolmaydi.
finish() {
    result=$?
    trap - EXIT
    if [ "$result" != 0 ]; then
        docker compose up -d --wait || true
        echo "Tiklash TUGAMADI. Panel ochilmasa: docs/ORNATISH.md, 9-bo'lim." >&2
    fi
    exit "$result"
}
docker compose up -d --wait db
trap finish EXIT
trap 'exit 130' HUP INT TERM
docker compose stop app
# KEEP_DAYS: bu yerda eski nusxalar o'chirilmaydi, chunki tiklanayotgan faylning o'zi ham eski bo'lishi mumkin.
[ -n "${NO_BACKUP:-}" ] || KEEP_DAYS=99999 sh deploy/backup.sh

# Nusxa yangi, bo'sh bazaga o'qiladi. Buzuq bo'lib chiqsa, hozirgi ma'lumot joyida qoladi. Hozirgi baza ustiga
# yozilsa, unda yangiroq versiyaning jadvallari qolib ketar va panel qayta ishga tusha olmas edi.
sql postgres 'DROP DATABASE IF EXISTS tta_yangi'
sql postgres 'DROP DATABASE IF EXISTS tta_eski'
sql postgres 'CREATE DATABASE tta_yangi'
if ! docker compose exec -T db pg_restore -U tta -d tta_yangi --no-owner --exit-on-error < "$FILE" ||
    ! USERS=$(sql tta_yangi 'SELECT count(*) FROM users') || [ "$USERS" = 0 ]; then
    sql postgres 'DROP DATABASE tta_yangi'
    echo "Bu fayl buzuq, bo'sh yoki boshqa dasturniki. Hozirgi ma'lumot o'zgarmadi." >&2
    exit 1
fi
# Ikkala nom bitta amalda almashadi: orada bazasiz payt bo'lmaydi.
sql postgres 'ALTER DATABASE tta RENAME TO tta_eski; ALTER DATABASE tta_yangi RENAME TO tta'
sql postgres 'DROP DATABASE tta_eski'
[ -z "$REPORTS" ] || docker compose run --rm --no-deps -T --entrypoint sh app \
    -c 'rm -rf /data/reports && tar -C /data -xf -' < "$REPORTS"

# Eski versiyadan olingan nusxani panel ishga tushayotganda o'zi yangilaydi.
docker compose up -d --wait
echo "Tiklandi: $(sql tta 'SELECT count(*) FROM leads') ta lid, $USERS ta foydalanuvchi. Panelni ochib, raqamlarni tekshiring."
