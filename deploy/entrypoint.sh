#!/bin/sh
# Brings the database up to date before every start; both steps do nothing when there is nothing to do.
# restore.sh runs it on a copy, too, to see whether that copy fits this version.
set -e
if ! alembic upgrade head; then
    echo "Panel ishga tushmadi: baza javob bermayapti yoki panelning shu versiyasiga mos emas." >&2
    echo "Ma'lumot joyida, hech narsani o'chirmang. Yechimi: docs/ORNATISH.md, 9-bo'lim." >&2
    exit 1
fi
python -m app.cli seed
exec "$@"
