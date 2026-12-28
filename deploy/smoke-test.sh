#!/usr/bin/env bash
# Installs the panel from scratch as docs/ORNATISH.md describes, checks that it works, lets everything go wrong that
# can cost the owner his data, then removes it again. CI runs it on a clean machine. It works in a copy of the
# repository, with its own project name and port, so a panel that is installed on the same machine is not touched.
# All data in it is invented.
set -euo pipefail
cd "$(dirname "$0")/.."

export COMPOSE_PROJECT_NAME=tta-panel-smoke PANEL_PORT=${PANEL_PORT:-18010}
export GIT_AUTHOR_NAME=Sinov GIT_AUTHOR_EMAIL=sinov@example.uz GIT_COMMITTER_NAME=Sinov GIT_COMMITTER_EMAIL=sinov@example.uz
panel=http://127.0.0.1:$PANEL_PORT
password=synthetic-password-1

# `next` is where new versions are written, `origin.git` stands for GitHub, `panel` is the clone on the server.
work=$(mktemp -d)
mkdir "$work/next"
git ls-files -z --cached --others --exclude-standard | tar --null --files-from=- --create | tar --extract --directory="$work/next"
next() { git -C "$work/next" "$@"; }
next init --quiet --initial-branch=main
next add --all && next commit --quiet --message="Version 1"
git clone --quiet --bare "$work/next" "$work/origin.git"
next remote add origin "$work/origin.git"
git clone --quiet "$work/origin.git" "$work/panel"
cd "$work/panel"

clean_up() {
    local result=$?
    if [ $result -ne 0 ]; then
        echo "FAILED. Last output of the scripts and of the containers:" >&2
        tail -n 40 last.log >&2 || true
        docker compose logs --tail 40 >&2 || true
    fi
    docker compose down --volumes --timeout 5 >/dev/null 2>&1 || true
    docker image rm "$COMPOSE_PROJECT_NAME" "$COMPOSE_PROJECT_NAME:oldingi" >/dev/null 2>&1 || true
    rm -rf "$work"
    exit $result
}
trap clean_up EXIT

step() { printf '\n== %s (%d s)\n' "$1" "$SECONDS"; }
check() { # check DESCRIPTION ACTUAL EXPECTED
    if [ "$2" != "$3" ]; then
        echo "$1: expected '$3', got '$2'" >&2
        exit 1
    fi
    echo "ok: $1"
}
says() { # says TEXT: the last script told the owner so
    grep -qF -- "$1" last.log || { echo "no such message: $1" >&2 && exit 1; }
    echo "ok: it says «$1»"
}
attempt() { "$@" >last.log 2>&1 && echo worked || echo refused; } # its output goes to last.log
fetch() { curl --silent --show-error --fail --noproxy 127.0.0.1 "$@"; }
field() { python3 -c "import json, sys; print(json.load(sys.stdin)$1)"; }
in_app() { docker compose exec -T app "$@"; }
restore() { echo "$1" | sh deploy/restore.sh "$2"; } # restore ANSWER FILE
sql() { docker compose exec -T db psql -U tta -d "${2:-tta}" -qAtc "$1" </dev/null; }
databases() { sql "SELECT string_agg(datname, ' ' ORDER BY datname) FROM pg_database WHERE NOT datistemplate"; }
started() { docker inspect --format '{{.State.StartedAt}}' "$(docker compose ps --quiet app)"; }
add_admin() { echo "$password" | in_app python -m app.cli create-admin --login "$1" --name "Sinov" --password-stdin; }
login() {
    curl --silent --noproxy 127.0.0.1 -H 'Content-Type: application/json' \
        -d "{\"login\": \"$1\", \"password\": \"$password\"}" "$panel/api/auth/login"
}
who() { login "$1" | field '.get("user", {}).get("login")'; } # None when the account does not exist
last_import() { fetch -H "Authorization: Bearer $token" "$panel/api/imports" | field "[\"items\"][0][\"$1\"]"; }
report() { in_app sh -c 'wc -c </data/reports/haftalik.xlsx'; }

step "Installation"
sh deploy/init-env.sh
key=$(grep ^SECRET_KEY= .env)
sh deploy/init-env.sh
check "a second run keeps the secrets" "$(grep ^SECRET_KEY= .env)" "$key"
docker compose up -d --build --wait

step "The page and the API"
check "health" "$(fetch "$panel/api/health" | field '["status"]')" ok
script=$(fetch "$panel/" | grep -o '/assets/[^"]*\.js' | head -n 1)
check "script of the page" "$(fetch -o /dev/null -w '%{content_type}' "$panel$script")" "text/javascript; charset=utf-8"
check "address of the port" "$(docker compose port app 8000)" "127.0.0.1:$PANEL_PORT"

step "Rights and privacy"
check "user of the process" "$(in_app id -u)" 10001
check "program files" "$(in_app sh -c 'touch /srv/x 2>/dev/null && echo writable || echo read-only')" read-only
check "way out of the database" "$(docker compose exec -T db sh -c 'ip route | grep ^default || echo none' </dev/null)" none
curl --silent --noproxy 127.0.0.1 -o /dev/null "$panel/api/leads?search=Karimova"
check "searched names in the log" "$(docker compose logs app | grep -c Karimova || true)" 0

step "First sign-in and first import"
add_admin birinchi
token=$(login birinchi | field '["access_token"]')
python3 - <<'PYTHON'
import json

text = "Ism: Dilnoza Karimova\nTelefon raqami: 00 111 22 33\nYoshi: 24\ntumani: Yunusobod\nkurs: Buxgalteriya"
post = {"id": 7, "type": "message", "date": "2026-12-21T10:00:00", "date_unixtime": "1797829200", "text": text}
channel = {"name": "Sinov", "type": "public_channel", "id": 1000000001}
with open("kanal.json", "w", encoding="utf-8") as file:
    json.dump({**channel, "messages": [{**post, "from": "Sinov", "from_id": "channel1000000001"}]}, file)
PYTHON
fetch -o /dev/null -H "Authorization: Bearer $token" -F "file=@kanal.json" "$panel/api/imports"
for _ in $(seq 30); do
    [ "$(last_import status)" = running ] || break
    sleep 1
done
check "import" "$(last_import status)" "done"
check "new leads" "$(last_import rows_new)" 1

step "Backups"
in_app sh -c 'mkdir -p /data/reports && head -c 300000 /dev/urandom >/data/reports/haftalik.xlsx'
check "backup" "$(attempt sh deploy/backup.sh)" worked
says "(1 ta lid, "
backup=$(echo backups/baza_*.dump)
check "readable only for the owner" "$(stat -c %a "$backup")" 600
check "the panel knows about it" "$(in_app python -c 'from app.services.backups import last_backup; print(last_backup() is not None)' </dev/null)" True
mkdir rotation
for day in $(seq 10 29); do
    echo old >"rotation/baza_2026-01-${day}_03-00-00.dump"
    echo old >"rotation/hisobotlar_2026-01-${day}_03-00-00.tar"
done
echo mine >rotation/baza_muhim.dump
touch -d '20 days ago' rotation/*
check "backup into a folder with old copies" "$(attempt sh deploy/backup.sh rotation)" worked
check "copies that stay" "$(find rotation -name 'baza_2026-*.dump' | wc -l)" 7
check "their reports" "$(find rotation -name 'hisobotlar_*.tar' | wc -l)" 7
check "a copy with a name of its own" "$(cat rotation/baza_muhim.dump)" mine
truncate --size=50M rotation/baza_2026-01-29_03-00-00.dump # the data were once much larger
touch -d '20 days ago' rotation/*
check "backup after a loss of data" "$(attempt sh deploy/backup.sh rotation)" worked
says "DIQQAT: bu nusxa oldingilaridan ikki baravardan ham kichik"
check "all copies stay" "$(find rotation -name 'baza_2026-*.dump' | wc -l)" 8
mkdir "$work/full-disk" # commands that see a full disk, on the server and in the container of the database
printf '#!/bin/sh\necho "Filesystem 1024-blocks Used Available Capacity Mounted on"\necho "disk 100 99 1 99%% /"\n' >"$work/full-disk/df"
printf '#!/bin/sh\ncase "$*" in *" df "*) exec df ;; esac\nexec %s "$@"\n' "$(command -v docker)" >"$work/full-disk/docker"
chmod +x "$work/full-disk"/*
check "backup on a full disk" "$(PATH=$work/full-disk:$PATH attempt sh deploy/backup.sh failed)" refused
says "Diskda joy kam: 0 MB bor"
docker compose stop db
check "backup without a database" "$(attempt sh deploy/backup.sh failed)" refused
says "nusxa OLINMADI"
check "leftovers" "$(ls -A failed)" ""
docker compose up -d --wait

step "Files that must not be restored"
touch -d '20 days ago' backups/* # old enough to be cleaned away, but not while it is being restored
running_since=$(started)
revision=$(sql 'SELECT version_num FROM alembic_version')
head -c 3000 "$backup" >backups/baza_damaged.dump
cp "$backup" backups/baza_cut.dump
head -c 100000 "$(echo "$backup" | sed 's/baza_/hisobotlar_/; s/dump$/tar/')" >backups/hisobotlar_cut.tar
# Another program of the owner, made with the same tools: it has users, too, and even the same revision number.
sql 'CREATE DATABASE other'
sql 'CREATE TABLE users (id int); INSERT INTO users VALUES (1); CREATE TABLE alembic_version (version_num text)' other
sql "INSERT INTO alembic_version VALUES ('$revision')" other
docker compose exec -T db pg_dump -U tta -d other --format=custom </dev/null >backups/baza_other.dump
sql 'DROP DATABASE other'
sql "UPDATE alembic_version SET version_num = '9999'"
docker compose exec -T db pg_dump -U tta -d tta --format=custom </dev/null >backups/baza_newer.dump
sql "UPDATE alembic_version SET version_num = '$revision'"
check "damaged database" "$(attempt restore HA backups/baza_damaged.dump)" refused
check "damaged reports" "$(attempt restore HA backups/baza_cut.dump)" refused
check "backup of another program" "$(attempt restore HA backups/baza_other.dump)" refused
says "boshqa dasturniki"
check "backup of a newer version" "$(attempt restore HA backups/baza_newer.dump)" refused
says "yangiroq versiyasidan olingan"
check "reports in place of the database" "$(attempt restore HA "$(echo backups/hisobotlar_*.tar | cut -d ' ' -f 1)")" refused
check "no file" "$(attempt sh deploy/restore.sh)" refused
says "$backup"
check "full disk" "$(PATH=$work/full-disk:$PATH attempt restore HA "$backup")" refused
says "Diskda joy yetmaydi: 0 MB bor"
sql "UPDATE import_batches SET status = 'running'"
check "answer other than HA" "$(attempt restore ha "$backup")" refused
says "hozir import ketyapti"
says "Hozirgi ma'lumot o'zgarmadi"
sql "UPDATE import_batches SET status = 'done'"
exec 8<.env && flock 8
check "a second restore at the same time" "$(attempt restore HA "$backup")" refused
exec 8<&-
check "the panel has not even stopped" "$(started)" "$running_since"
check "nothing is left behind" "$(databases)" "postgres tta"

step "Restore, and back again"
add_admin ikkinchi
in_app rm /data/reports/haftalik.xlsx
check "answer HA" "$(attempt restore HA "$backup")" worked
says "Tiklandi: 1 ta lid (oxirgisi 2026-12-21), 1 ta foydalanuvchi."
check "session from before the restore" "$(curl --silent --noproxy 127.0.0.1 -o /dev/null -w '%{http_code}' \
    -H "Authorization: Bearer $token" "$panel/api/auth/me")" 401
check "account that is not in the copy" "$(who ikkinchi)" None
token=$(login birinchi | field '["access_token"]')
check "leads" "$(last_import rows_new)" 1
check "file of a report" "$(report)" 300000
check "the copy itself is still there" "$(find "$backup" | wc -l)" 1
check "nothing is left behind" "$(databases)" "postgres tta"
undo=$(sed -n "s/^Oldingi holatga qaytmoqchi bo'lsangiz: //p" last.log)
check "the command that it offers" "$(echo HA | attempt sh -c "${undo:?}")" worked
check "account that was not in the copy" "$(who ikkinchi)" ikkinchi
check "report that was not there" "$(in_app sh -c 'ls /data/reports')" ""

step "A restore that is cut off right after the databases have changed places"
cut_off() { # cut_off SIGNAL
    setsid sh -c "echo HA | sh deploy/restore.sh '$backup'" >last.log 2>&1 &
    local restore=$! give_up=$((SECONDS + 180))
    until [ "$(sql "SELECT count(*) FROM pg_database WHERE datname = 'tta_eski'" postgres)" = 1 ]; do
        [ $SECONDS -lt $give_up ] || { echo "the databases never changed places" >&2 && exit 1; }
        sleep 0.1
    done
    kill "-$1" -- "-$restore"
    wait "$restore" || true
    flock .env true # until it has cleaned up
}
cut_off HUP # the terminal was closed
check "account that is not in the copy" "$(who ikkinchi)" ikkinchi
check "nothing is left behind" "$(databases)" "postgres tta"
cut_off KILL # as good as a power cut
docker compose up -d --wait
check "sign-in" "$(who birinchi)" birinchi
check "once more, under a name of its own" "$(cp "$backup" backups/baza_muhim.dump && attempt restore HA backups/baza_muhim.dump)" worked
check "nothing is left behind" "$(databases)" "postgres tta"

step "Updates"
versions=backend/app/db/migrations/versions
migration() { # migration NUMBER PREVIOUS
    printf 'from alembic import op\n\nrevision = "%s"\ndown_revision = "%s"\n\n\ndef upgrade() -> None:\n    op.execute("CREATE TABLE sinov_%s (id int)")\n' \
        "$1" "$2" "$1" >"$work/next/$versions/$1_sinov.py"
}
release() { next add --all && next commit --quiet --message="$1" && next push --quiet origin main; }
state() { echo "$(git log -1 --format=%s), $(sql 'SELECT version_num FROM alembic_version')"; }

migration 9001 "$revision"
release "Version 2"
# A copy or a restore that was cut off can leave its container behind. It is not the panel.
leftover=$(docker compose run --detach --no-deps --entrypoint sleep app 900)
check "update" "$(umask 077 && attempt sh deploy/update.sh)" worked # some servers have such a umask
docker rm --force "$leftover" >/dev/null
check "version of code and database" "$(state)" "Version 2, 9001"
add_admin uchinchi

migration 9002 9001
echo 'raise RuntimeError("this version does not start")' >>"$work/next/backend/app/main.py"
release "Version 3"
check "update that changes the database and then does not start" "$(attempt sh deploy/update.sh)" refused
says "Panel oldingi versiyada yana ishlayapti, ma'lumot joyida."
check "its reason is kept" "$(grep -c 'this version does not start' backups/yangilash-xatosi.log | sed 's/[1-9].*/yes/')" yes
check "version of code and database" "$(state)" "Version 2, 9001"
check "account" "$(who uchinchi)" uchinchi
check "nothing is left behind" "$(databases)" "postgres tta"

next revert --no-edit HEAD >/dev/null
echo 'no-such-package-at-all==9.9.9' >>"$work/next/backend/requirements.txt"
release "Version 4"
running_since=$(started)
check "update that cannot be built" "$(attempt sh deploy/update.sh)" refused
check "version of code and database" "$(state)" "Version 2, 9001"
check "the panel has not even stopped" "$(started)" "$running_since"

# As in the guide, section 6. The two failed updates in between must not get in the way.
# shellcheck disable=SC2012 # the names are ours, and the owner types it like this
before_update=$(ls backups/baza_2*_yangilashdan-oldin.dump | tail -n 1)
git reset --quiet --keep oldingi && docker tag "$COMPOSE_PROJECT_NAME:oldingi" "$COMPOSE_PROJECT_NAME"
check "back to the version before" "$(attempt restore HA "$before_update")" worked
check "version of code and database" "$(state)" "Version 1, $revision"
check "account that came after the update" "$(who uchinchi)" None
check "sign-in" "$(who birinchi)" birinchi

step "A password in .env that is not the one of the database"
sed -i 's/^POSTGRES_PASSWORD=.*/POSTGRES_PASSWORD=anotherpassword1/' .env
docker compose up -d
docker compose exec -T db sh -c "psql -U tta -c \"ALTER ROLE tta PASSWORD '\$POSTGRES_PASSWORD'\"" </dev/null
docker compose up -d --wait
check "sign-in" "$(who birinchi)" birinchi

step "The server restarts, and the panel is up before its database"
docker compose stop db
docker compose restart app
sleep 5
docker compose start db
for _ in $(seq 90); do
    [ "$(who birinchi 2>/dev/null)" != birinchi ] || break
    sleep 1
done
check "sign-in" "$(who birinchi)" birinchi

printf '\nAll checks passed in %d s.\n' "$SECONDS"
