#!/bin/sh
# Zaxira nusxa: baza va tayyor hisobotlar. Ishlatish (repo ildizida): sh deploy/backup.sh [papka]
# Har kuni avtomatik olish uchun cron qatori docs/ORNATISH.md da.
set -eu
umask 077 # nusxada odamlarning ma'lumoti bor: faqat egasi o'qiy olsin

cd "$(dirname "$0")/.."
FOLDER=${1:-./backups}
KEEP_DAYS=${KEEP_DAYS:-14}
STAMP=$(date +%Y-%m-%d_%H-%M-%S)

mkdir -p "$FOLDER"
# Avval vaqtinchalik nom bilan: chala qolgan fayl tayyor nusxa bilan adashtirilmasin.
docker compose exec -T db pg_dump -U tta -d tta --format=custom > "$FOLDER/baza_$STAMP.part"
# Boshidan oxirigacha o'qib ko'riladi: nusxa buzuq bo'lsa, kerak bo'lgan kuni emas, hozir bilinsin.
docker compose exec -T db pg_restore --file=/dev/null < "$FOLDER/baza_$STAMP.part"
mv "$FOLDER/baza_$STAMP.part" "$FOLDER/baza_$STAMP.dump"
# `exec` emas, `run`: panel ishlamay turgan paytda ham nusxa olinadi.
docker compose run --rm --no-deps -T --entrypoint sh app \
    -c 'mkdir -p /data/reports && tar -C /data -cf - reports' > "$FOLDER/hisobotlar_$STAMP.tar" < /dev/null

find "$FOLDER" -maxdepth 1 -type f \( -name 'baza_*.dump' -o -name 'hisobotlar_*.tar' -o -name '*.part' \) \
    -mtime "+$KEEP_DAYS" -delete
echo "Tayyor: $FOLDER/baza_$STAMP.dump"
