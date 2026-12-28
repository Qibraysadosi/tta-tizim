#!/bin/sh
# Yangi versiyaga o'tish; Python va PostgreSQL ning xavfsizlik tuzatishlari ham olinadi.
# Ishlatish (repo ildizida): sh deploy/update.sh
#
# Yangi versiya yig'ilayotganda eskisi ishlab turadi. So'ng panel to'xtaydi, nusxa olinadi va yangisi ishga tushadi.
# Tushmasa yoki ish uzilsa, oldingi versiya va uning ma'lumoti qaytadi. Yangilash chiqsa, oldingi kod va image
# `oldingi` nomi bilan qoladi: keyinroq ham qaytsa bo'ladi (docs/ORNATISH.md, 6-bo'lim).
set -eu
export COMPOSE_PROGRESS=quiet GIT_TERMINAL_PROMPT=0
IMAGE=${COMPOSE_PROJECT_NAME:-tta-panel} # docker-compose.yml dagi nom
LOG=backups/yangilash-xatosi.log

fail() {
    echo "$1" >&2
    exit 1
}

# `docker compose ps --all` bu yerga yaramaydi: uzilib qolgan nusxa olish yoki tiklashdan qolgan konteynerni ham aytadi.
panel_container() {
    docker ps "$@" --quiet --filter "label=com.docker.compose.project=$IMAGE" \
        --filter label=com.docker.compose.service=app --filter label=com.docker.compose.oneoff=False | head -n 1
}

# shellcheck disable=SC2317,SC2329 # pastdagi trap chaqiradi
finish() {
    result=$?
    trap - EXIT
    trap '' HUP INT TERM
    set +e
    git reset --quiet --keep "$OLD"
    docker image tag "$IMAGE:hozirgi" "$IMAGE"
    docker image rm "$IMAGE:hozirgi" > /dev/null
    if [ "$STAGE" = yigish ]; then
        echo "Yangilanmadi. Panel oldingi versiyada ishlayapti, ma'lumot o'zgarmadi." >&2
        exit "$result"
    fi
    echo "Oldingi versiya qaytarilyapti, bir necha daqiqa kuting." >&2
    [ "$STAGE" = toxtagan ] || docker compose logs --no-log-prefix --tail 200 app > "$LOG" 2>&1
    # Yangi versiya bazani o'zgartirib ulgurgan bo'lsa, eskisi u bilan ishga tushmaydi: unda nusxadan tiklanadi.
    if docker compose up -d --wait 2> /dev/null || go_back; then
        echo "Yangilanmadi. Panel oldingi versiyada yana ishlayapti, ma'lumot joyida." >&2
        [ ! -s "$LOG" ] || echo "Sababi $LOG faylida: uni dasturchiga ko'rsating." >&2
        # Bu endi oddiy nusxa: `…_yangilashdan-oldin` nomi `oldingi` versiyaniki bo'lib qolsin.
        for PART in "$BACKUP" "$(echo "$BACKUP" | sed 's/baza_/hisobotlar_/; s/dump$/tar/')"; do
            [ ! -f "$PART" ] || mv "$PART" "$(echo "$PART" | sed 's/_yangilashdan-oldin//')"
        done
    else
        echo "Yangilanmadi va panel ishga tushmadi: docs/ORNATISH.md, 9-bo'lim." >&2
        [ -z "$BACKUP" ] || echo "Ma'lumot shu faylda: $BACKUP" >&2
    fi
    exit "$result"
}
# shellcheck disable=SC2317,SC2329
go_back() {
    docker compose stop app
    echo HA | NO_BACKUP=1 sh deploy/restore.sh "$BACKUP" > /dev/null || return 1
    docker compose exec -T db psql -qU tta -d postgres -c 'DROP DATABASE tta_eski' < /dev/null
    return 0
}

{ # qavs ichi oldin to'liq o'qib olinadi: `git pull` shu faylning o'zini ham almashtirishi mumkin
    cd "$(dirname "$0")/.."
    [ -f .env ] || fail ".env fayli yo'q. Panel shu papkaga o'rnatilganmi: $(pwd)?"
    exec 9< .env
    flock -n 9 || fail "Boshqa oynada nusxa olinyapti, tiklanyapti yoki yangilanyapti. U tugagach, qaytadan urinib ko'ring."
    export NESTED=1
    CONTAINER=$(panel_container)
    [ -n "$CONTAINER" ] || CONTAINER=$(panel_container --all) # to'xtatib qo'yilgan bo'lsa
    [ -n "$CONTAINER" ] || fail "Panel hali ishga tushirilmagan: docs/ORNATISH.md, 2-bo'lim."
    git symbolic-ref --quiet HEAD > /dev/null || fail "Kod eski versiyada qotirilgan. Avval bajaring: git checkout main"

    OLD=$(git rev-parse HEAD)
    docker image tag "$(docker inspect --format '{{.Image}}' "$CONTAINER")" "$IMAGE:hozirgi"
    BACKUP=
    STAGE=yigish
    trap finish EXIT
    trap 'exit 130' HUP INT TERM
    git pull --quiet --ff-only || fail "Yangi versiyani yuklab bo'lmadi, sababi yuqorida."
    echo "Yangi versiya yig'ilyapti, 3-10 daqiqa. Panel bu paytda ishlab turadi."
    (umask 077 && mkdir -p backups) # butun skriptga umask berilmaydi: git yuklagan kodni konteyner o'qiy olmay qolardi
    docker compose pull db || fail "PostgreSQL ni yuklab bo'lmadi, sababi yuqorida."
    COMPOSE_PROGRESS=plain docker compose build --pull app > "$LOG" 2>&1 || {
        tail -n 30 "$LOG" >&2
        fail "Yangi versiyani yig'ib bo'lmadi, sababi yuqorida."
    }
    rm -f "$LOG"

    STAGE=toxtagan
    echo "Panel to'xtatilyapti, nusxa olinyapti. Oynani yopmang."
    docker compose stop app
    LABEL=yangilashdan-oldin sh deploy/backup.sh
    BACKUP=$(find backups -maxdepth 1 -name 'baza_2*_yangilashdan-oldin.dump' | sort | tail -n 1)
    STAGE=yangi
    echo "Yangi versiya ishga tushyapti, bir-ikki daqiqa kuting."
    docker compose up -d --wait

    trap - EXIT
    trap '' HUP INT TERM
    docker image rm "$IMAGE:oldingi" > /dev/null 2>&1 || true # undan ham oldingisi endi joy egallab yotmasin
    docker image tag "$IMAGE:hozirgi" "$IMAGE:oldingi"
    docker image rm "$IMAGE:hozirgi" > /dev/null
    git tag --force oldingi "$OLD" > /dev/null
    echo "Yangilandi: $(git log -1 --format='%h, %cs'). Panelni ochib tekshiring. Oldingi versiyaga qaytish: docs/ORNATISH.md, 6-bo'lim."
    exit
}
