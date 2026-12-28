#!/bin/sh
# Zaxira nusxa: baza va tayyor hisobotlar. Ishlatish (repo ildizida): sh deploy/backup.sh [papka]
# Har kuni avtomatik olish uchun buyruq docs/ORNATISH.md da.
#   KEEP_DAYS=30       necha kunlik nusxa saqlansin (odatda 14; eng yangi 7 tasi yoshidan qat'i nazar qoladi)
#   LABEL=ish-oldidan  fayl nomiga qo'shiladigan izoh
# NESTED=1 — restore.sh va update.sh ichidan: qulf ularning qo'lida va eski nusxalar o'chirilmaydi.
set -eu
umask 077 # nusxada odamlarning ma'lumoti bor: faqat egasi o'qiy olsin

cd "$(dirname "$0")/.."
FOLDER=${1:-backups}
KEEP_DAYS=${KEEP_DAYS:-14}
KEEP_COPIES=7
OURS='baza_????-??-??_??-??-??*.dump' # nomini odam o'zgartirgan faylga tegilmaydi
export COMPOSE_PROGRESS=quiet

DRAFT=
finish() {
    result=$?
    [ -z "$DRAFT" ] || rm -rf "$DRAFT"
    [ "$result" = 0 ] || echo "XATO ($(date '+%Y-%m-%d %H:%M')): nusxa OLINMADI. Sababi yuqorida yozilgan, yechimi: docs/ORNATISH.md, 9-bo'lim." >&2
}
trap finish EXIT
trap 'exit 130' HUP INT TERM

sql() { docker compose exec -T db psql -qXAt -v ON_ERROR_STOP=1 -U tta -d tta -c "$1" < /dev/null; }
size() { wc -c < "$1" | tr -d ' '; }

# Nusxa olish, tiklash va yangilash bir-birining ustiga tushmasin: uchalasi ham shu qulfni ushlab turadi.
if [ -z "${NESTED:-}" ]; then
    [ -f .env ] || { echo ".env fayli yo'q. Panel shu papkaga o'rnatilganmi: $(pwd)?" >&2; exit 1; }
    exec 9< .env
    flock -w 3600 9 || { echo "Bir soatdan beri boshqa nusxa olish, tiklash yoki yangilash tugamadi." >&2; exit 1; }
fi

# Joy tugab qolsa, shu diskda turgan baza ham to'xtaydi. Shuning uchun oldindan qaraladi.
mkdir -p "$FOLDER"
DATABASE_KB=$(sql "SELECT pg_database_size('tta') / 1024") || { echo "Baza javob bermayapti." >&2; exit 1; }
NEED_KB=$((DATABASE_KB / 4 + 100 * 1024))
FREE_KB=$(df -Pk "$FOLDER" | awk 'NR == 2 { print $4 }')
if [ "$FREE_KB" -lt "$NEED_KB" ]; then
    echo "Diskda joy kam: $((FREE_KB / 1024)) MB bor, kamida $((NEED_KB / 1024)) MB kerak." >&2
    exit 1
fi

# Ikkala fayl avval vaqtinchalik papkada tayyorlanadi: uzilib qolsa yoki joy tugasa, chala nusxa qolmaydi.
find "$FOLDER" -maxdepth 1 -type d -name 'chala.??????' -mtime +0 -exec rm -rf {} + # elektr o'chganda qolgani
DRAFT=$(mktemp -d "$FOLDER/chala.XXXXXX")
docker compose exec -T db pg_dump -U tta -d tta --format=custom > "$DRAFT/baza" < /dev/null
# Boshidan oxirigacha o'qib ko'riladi: nusxa buzuq bo'lsa, kerak bo'lgan kuni emas, hozir bilinsin.
docker compose exec -T db pg_restore --file=/dev/null < "$DRAFT/baza"
# `exec` emas, `run`: panel ishlamay turgan paytda ham nusxa olinadi. tar ning 1 kodi — o'qish paytida hisobot
# yaratilgan yoki o'chirilgan, arxivning o'zi butun.
docker compose run --rm --no-deps -T --entrypoint sh app \
    -c 'mkdir -p /data/reports && { tar -C /data -cf - reports || [ $? = 1 ]; }' > "$DRAFT/hisobotlar" < /dev/null
tar -tf "$DRAFT/hisobotlar" > /dev/null
LEADS=$(sql 'SELECT count(*) FROM leads')

STAMP=$(date +%Y-%m-%d_%H-%M-%S)${LABEL:+_$LABEL}
LARGEST=$(find "$FOLDER" -maxdepth 1 -type f -name "$OURS" -exec wc -c {} \; | sort -n | awk 'END { print $1 + 0 }')
SIZE=$(size "$DRAFT/baza")
sync # elektr o'chsa, nomi bor-u, ichi bo'sh fayl qolmasin
mv "$DRAFT/hisobotlar" "$FOLDER/hisobotlar_$STAMP.tar"
mv "$DRAFT/baza" "$FOLDER/baza_$STAMP.dump" # oxirida: .dump bor bo'lsa, juftlik to'liq
# Shu belgi eskirsa, bosh sahifa nusxa olinmay qolganini aytadi (backend/app/services/backups.py).
docker compose run --rm --no-deps -T --entrypoint touch app /data/oxirgi-nusxa < /dev/null || true

if [ -n "${NESTED:-}" ]; then
    echo "Nusxa olindi: $FOLDER/baza_$STAMP.dump"
    exit 0
fi
if [ $((SIZE * 2)) -lt "$LARGEST" ]; then
    echo "DIQQAT: bu nusxa oldingilaridan ikki baravardan ham kichik. Ma'lumot yo'qolmaganmi, panelni ochib qarang."
    echo "Shu sabab eski nusxalar o'chirilmadi. Hammasi joyida bo'lsa, keraksizlarini o'zingiz o'chiring."
else
    find "$FOLDER" -maxdepth 1 -type f -name "$OURS" | sort -r | tail -n "+$((KEEP_COPIES + 1))" | while read -r OLD; do
        [ -n "$(find "$OLD" -mtime "+$KEEP_DAYS")" ] || continue
        NAME=${OLD##*/baza_}
        rm -f "$OLD" "$FOLDER/hisobotlar_${NAME%.dump}.tar"
    done
fi
echo "Tayyor: $(cd "$FOLDER" && pwd)/baza_$STAMP.dump ($LEADS ta lid, $((SIZE / 1024)) KB)"
