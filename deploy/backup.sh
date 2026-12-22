#!/bin/sh
# Zaxira nusxa: baza va tayyor hisobotlar. Ishlatish (repo ildizida): sh deploy/backup.sh [papka]
# Har kuni avtomatik olish uchun cron qatori docs/ORNATISH.md da.
set -eu
umask 077 # nusxada odamlarning ma'lumoti bor: faqat egasi o'qiy olsin

cd "$(dirname "$0")/.."
FOLDER=${1:-./backups}
KEEP_DAYS=${KEEP_DAYS:-14}
STAMP=$(date +%Y-%m-%d_%H-%M)
COMPOSE="docker compose -f deploy/docker-compose.yml --env-file .env"

mkdir -p "$FOLDER"
# Avval vaqtinchalik nom bilan: chala qolgan fayl tayyor nusxa bilan adashtirilmasin.
$COMPOSE exec -T db pg_dump -U tta -d tta --format=custom > "$FOLDER/baza_$STAMP.part"
test -s "$FOLDER/baza_$STAMP.part"
mv "$FOLDER/baza_$STAMP.part" "$FOLDER/baza_$STAMP.dump"
$COMPOSE exec -T app sh -c 'mkdir -p /data/reports && tar -C /data -cf - reports' > "$FOLDER/hisobotlar_$STAMP.tar"

find "$FOLDER" -maxdepth 1 -type f \( -name 'baza_*.dump' -o -name 'hisobotlar_*.tar' -o -name '*.part' \) \
    -mtime "+$KEEP_DAYS" -delete
echo "Tayyor: $FOLDER/baza_$STAMP.dump"
