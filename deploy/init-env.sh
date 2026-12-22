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
mv .env.new .env
echo ".env yaratildi: maxfiy kalit va baza paroli tasodifiy tanlandi. Uni hech kimga bermang."
