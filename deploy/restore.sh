#!/bin/sh
# Zaxiradan tiklash. DIQQAT: hozirgi ma'lumot o'chib, o'rniga nusxadagisi yoziladi.
# Ishlatish (repo ildizida): sh deploy/restore.sh backups/baza_2026-12-22_03-00-00.dump
# Avval hozirgi holatdan ham nusxa olinadi. Baza buzilgani uchun nusxa olib bo'lmasa: NO_BACKUP=1 sh deploy/restore.sh …
set -eu
cd "$(dirname "$0")/.."
FILE=${1:?Nusxa faylini ko\'rsating: sh deploy/restore.sh backups/baza_….dump}
test -s "$FILE" || { echo "Fayl topilmadi yoki bo'sh: $FILE" >&2; exit 1; }
REPORTS=$(echo "$FILE" | sed 's/baza_\([^/]*\)\.dump$/hisobotlar_\1.tar/')

printf 'Hozirgi baza %s bilan almashtiriladi. Davom etish uchun HA deb yozing: ' "$FILE"
read -r ANSWER || ANSWER=
[ "$ANSWER" = "HA" ] || { echo "Bekor qilindi."; exit 1; }

sql() { docker compose exec -T db psql -qX -v ON_ERROR_STOP=1 -U tta -d postgres -c "$1" < /dev/null; }

docker compose up -d --wait db
[ -n "${NO_BACKUP:-}" ] || sh deploy/backup.sh
docker compose stop app

# Nusxa yonidagi yangi, bo'sh bazaga o'qiladi. Buzuq bo'lib chiqsa, hozirgi ma'lumot joyida qoladi. Hozirgi baza
# ustiga yozilsa, unda yangiroq versiyaning jadvallari qolib ketar va panel qayta ishga tusha olmas edi.
if sql 'DROP DATABASE IF EXISTS tta_yangi' && sql 'CREATE DATABASE tta_yangi' &&
    docker compose exec -T db pg_restore -U tta -d tta_yangi --no-owner --exit-on-error < "$FILE"; then
    sql 'DROP DATABASE IF EXISTS tta WITH (FORCE)'
    sql 'ALTER DATABASE tta_yangi RENAME TO tta'
else
    docker compose up -d --wait
    echo "Nusxani o'qib bo'lmadi. Panel hozirgi ma'lumot bilan qayta ishga tushirildi." >&2
    exit 1
fi
if [ -s "$REPORTS" ]; then
    docker compose run --rm --no-deps -T --entrypoint sh app \
        -c 'rm -rf /data/reports && tar -C /data -xf -' < "$REPORTS"
fi

# Eski versiyadan olingan nusxani panel ishga tushayotganda o'zi yangilaydi.
docker compose up -d --wait
echo "Tiklandi. Panelni ochib, raqamlarni tekshiring."
