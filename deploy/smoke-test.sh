#!/usr/bin/env bash
# Installs the panel from scratch as docs/ORNATISH.md describes, checks that it works, then removes it again.
# CI runs it on a clean machine. It works in a copy of the repository, with its own project name and port, so a
# panel that is installed on the same machine is not touched. All data in it is invented.
set -euo pipefail
cd "$(dirname "$0")/.."

export COMPOSE_PROJECT_NAME=tta-panel-smoke PANEL_PORT=${PANEL_PORT:-18010}
panel=http://127.0.0.1:$PANEL_PORT
password=synthetic-password-1

work=$(mktemp -d)
git ls-files -z | tar --null --files-from=- --create | tar --extract --directory="$work"
cd "$work"

clean_up() {
    local result=$?
    if [ $result -ne 0 ]; then
        echo "FAILED. Last lines of the logs:" >&2
        docker compose logs --tail 40 >&2 || true
    fi
    docker compose down --volumes --timeout 5 >/dev/null 2>&1 || true
    rm -rf "$work"
    exit $result
}
trap clean_up EXIT

step() { printf '\n== %s\n' "$1"; }
check() { # check DESCRIPTION ACTUAL EXPECTED
    if [ "$2" != "$3" ]; then
        echo "$1: expected '$3', got '$2'" >&2
        exit 1
    fi
    echo "ok: $1"
}
fetch() { curl --silent --show-error --fail --noproxy '*' "$@"; }
field() { python3 -c "import json, sys; print(json.load(sys.stdin)$1)"; }
in_app() { docker compose exec -T app "$@"; }
restore() { # restore ANSWER FILE: tells what restore.sh reported
    echo "$1" | sh deploy/restore.sh "$2" >restore.log 2>&1 && echo restored || echo refused
}
sql() { docker compose exec -T db psql -U tta -d tta -Atc "$1" </dev/null; }
add_admin() { echo "$password" | in_app python -m app.cli create-admin --login "$1" --name "Sinov" --password-stdin; }
login() {
    curl --silent --noproxy '*' -H 'Content-Type: application/json' \
        -d "{\"login\": \"$1\", \"password\": \"$password\"}" "$panel/api/auth/login"
}
last_import() { fetch -H "Authorization: Bearer $token" "$panel/api/imports" | field "[\"items\"][0][\"$1\"]"; }

step "Installation"
sh deploy/init-env.sh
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
curl --silent --noproxy '*' -o /dev/null "$panel/api/leads?search=Karimova"
check "searched names in the log" "$(docker compose logs app | grep -c Karimova || true)" 0

step "First sign-in and first import"
add_admin birinchi
token=$(login birinchi | field '["access_token"]')
python3 - <<'PYTHON'
import json

text = "Ism: Dilnoza Karimova\nTelefon raqami: 00 111 22 33\nYoshi: 24\ntumani: Yunusobod\nkurs: Buxgalteriya"
post = {"id": 7, "type": "message", "date": "2026-12-21T10:00:00", "date_unixtime": "1797742800", "text": text}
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

step "Backup, an update that goes wrong, and back again"
in_app sh -c 'mkdir -p /data/reports && head -c 300000 /dev/urandom >/data/reports/haftalik.xlsx'
sh deploy/backup.sh
backup=$(echo backups/baza_*.dump)
touch -d '20 days ago' backups/* # old enough to be cleaned away, but not while it is being restored
add_admin ikkinchi
in_app rm /data/reports/haftalik.xlsx
sql 'CREATE TABLE table_of_a_newer_version (id int)'
check "answer other than HA" "$(restore ha "$backup")" refused
check "second account" "$(login ikkinchi | field '["user"]["login"]')" ikkinchi
check "answer HA" "$(restore HA "$backup")" restored
check "what it reports" "$(tail -n 1 restore.log)" "Tiklandi: 1 ta lid, 1 ta foydalanuvchi. Panelni ochib, raqamlarni tekshiring."
check "second account after the restore" "$(login ikkinchi | field '["detail"]["code"]')" login_failed
check "table of the newer version" "$(sql "SELECT count(*) FROM pg_tables WHERE tablename = 'table_of_a_newer_version'")" 0
token=$(login birinchi | field '["access_token"]')
check "leads after the restore" "$(last_import rows_new)" 1
check "file of a report" "$(in_app sh -c 'wc -c </data/reports/haftalik.xlsx')" 300000
check "both copies are kept" "$(find backups -name '*.dump' | wc -l | tr -d ' ')" 2

step "Files that must not be restored"
head -c 3000 "$backup" >backups/baza_damaged.dump
cp "$backup" backups/baza_cut.dump
head -c 100000 "$(echo "$backup" | sed 's/baza_/hisobotlar_/; s/dump$/tar/')" >backups/hisobotlar_cut.tar
sql 'CREATE DATABASE other' && docker compose exec -T db psql -qU tta -d other -c 'CREATE TABLE bot (id int)' </dev/null
docker compose exec -T db pg_dump -U tta -d other --format=custom </dev/null >backups/baza_other.dump
check "damaged database" "$(restore HA backups/baza_damaged.dump)" refused
check "damaged reports" "$(restore HA backups/baza_cut.dump)" refused
check "backup of another program" "$(restore HA backups/baza_other.dump)" refused
check "sign-in" "$(login birinchi | field '["user"]["role"]')" admin
check "leads" "$(sql 'SELECT count(*) FROM leads')" 1
check "file of a report" "$(in_app sh -c 'wc -c </data/reports/haftalik.xlsx')" 300000

step "A backup under a name of its own, and one that fails"
cp "$backup" backups/yangilashdan-oldin.dump
check "renamed" "$(restore HA backups/yangilashdan-oldin.dump)" restored
check "sign-in" "$(login birinchi | field '["user"]["role"]')" admin
docker compose stop db
check "without a database" "$(sh deploy/backup.sh failed >/dev/null 2>&1 && echo made || echo failed)" failed
check "leftovers" "$(ls -A failed)" ""
docker compose up -d --wait

step "Restart"
docker compose restart app
docker compose up -d --wait
check "sign-in" "$(login birinchi | field '["user"]["role"]')" admin

printf '\nAll checks passed.\n'
