#!/bin/sh
# Zaxiradan tiklash. DIQQAT: hozirgi baza o'chib, o'rniga nusxadagisi yoziladi.
# Ishlatish (repo ildizida): sh deploy/restore.sh backups/baza_2026-12-22_03-00.dump
set -eu
cd "$(dirname "$0")/.."
FILE=${1:?Nusxa faylini ko\'rsating: sh deploy/restore.sh backups/baza_….dump}
test -s "$FILE" || { echo "Fayl topilmadi yoki bo'sh: $FILE" >&2; exit 1; }
COMPOSE="docker compose -f deploy/docker-compose.yml --env-file .env"

printf 'Hozirgi baza %s bilan almashtiriladi. Davom etish uchun HA deb yozing: ' "$FILE"
read -r ANSWER
[ "$ANSWER" = "HA" ] || { echo "Bekor qilindi."; exit 1; }

$COMPOSE stop app
$COMPOSE exec -T db pg_restore -U tta -d tta --clean --if-exists --no-owner --single-transaction < "$FILE"
$COMPOSE start app
echo "Tiklandi. Panelni ochib, raqamlarni tekshiring."
