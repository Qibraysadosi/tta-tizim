#!/bin/sh
# .env ni .env.example dan yaratadi, maxfiy kalit va baza parolini tasodifiy tanlaydi. Bor .env ga tegmaydi.
# Ishlatish: sh deploy/init-env.sh
set -eu
cd "$(dirname "$0")/.."
if [ -e .env ]; then
    echo ".env allaqachon bor, o'zgartirilmadi."
    exit 0
fi

secret() { od -An -N32 -tx1 /dev/urandom | tr -d ' \n'; }

umask 077
sed -e "s/^SECRET_KEY=\$/SECRET_KEY=$(secret)/" -e "s/^POSTGRES_PASSWORD=\$/POSTGRES_PASSWORD=$(secret)/" \
    .env.example > .env.new
# Bo'sh kalit bilan panel ishga tushmaydi: masalan, .env.example Windows'da saqlangan bo'lsa.
if [ "$(grep -cE '^(SECRET_KEY|POSTGRES_PASSWORD)=[0-9a-f]{64}$' .env.new)" != 2 ]; then
    rm -f .env.new
    echo "XATO: .env.example buzilgan. Uni qaytaring: git checkout .env.example, so'ng buyruqni takrorlang." >&2
    exit 1
fi
mv .env.new .env
echo ".env yaratildi: maxfiy kalit va baza paroli tasodifiy tanlandi. Uni hech kimga bermang."

if docker volume inspect "${COMPOSE_PROJECT_NAME:-tta-panel}_db_data" > /dev/null 2>&1; then
    echo "DIQQAT: bu serverda panelning bazasi allaqachon bor, uning paroli esa oldingi .env da edi." >&2
    echo "Oldingi .env ning nusxasi bo'lsa, shuning o'rniga qo'ying. Bo'lmasa: docs/ORNATISH.md, 9-bo'lim," >&2
    echo "«password authentication failed» qatori. Hech narsani o'chirmang, ma'lumot joyida." >&2
fi
