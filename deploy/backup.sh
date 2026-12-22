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
# Ikkala fayl avval vaqtinchalik papkada tayyorlanadi: uzilib qolsa yoki joy tugasa, chala nusxa qolmaydi.
find "$FOLDER" -maxdepth 1 -type d -name 'chala.??????' -mtime +0 -exec rm -rf {} + # elektr o'chganda qolgani
DRAFT=$(mktemp -d "$FOLDER/chala.XXXXXX")
finish() {
    result=$?
    rm -rf "$DRAFT"
    [ "$result" = 0 ] || echo "XATO: nusxa OLINMADI. Sababi yuqorida yozilgan." >&2
}
trap finish EXIT
trap 'exit 130' HUP INT TERM

docker compose exec -T db pg_dump -U tta -d tta --format=custom > "$DRAFT/baza"
# Boshidan oxirigacha o'qib ko'riladi: nusxa buzuq bo'lsa, kerak bo'lgan kuni emas, hozir bilinsin.
docker compose exec -T db pg_restore --file=/dev/null < "$DRAFT/baza"
# `exec` emas, `run`: panel ishlamay turgan paytda ham nusxa olinadi.
docker compose run --rm --no-deps -T --entrypoint sh app \
    -c 'mkdir -p /data/reports && tar -C /data -cf - reports' > "$DRAFT/hisobotlar" < /dev/null
tar -tf "$DRAFT/hisobotlar" > /dev/null
mv "$DRAFT/hisobotlar" "$FOLDER/hisobotlar_$STAMP.tar"
mv "$DRAFT/baza" "$FOLDER/baza_$STAMP.dump" # oxirida: .dump bor bo'lsa, juftlik to'liq

find "$FOLDER" -maxdepth 1 -type f \( -name 'baza_*.dump' -o -name 'hisobotlar_*.tar' \) -mtime "+$KEEP_DAYS" -delete
echo "Tayyor: $(cd "$FOLDER" && pwd)/baza_$STAMP.dump"
