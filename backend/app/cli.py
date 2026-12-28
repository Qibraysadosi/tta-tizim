"""Command line: `python -m app.cli <command>`. The owner runs it on the server, so its texts are in Uzbek."""

from __future__ import annotations

import argparse
import json
import secrets
import sys
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from getpass import getpass
from pathlib import Path

from pydantic import ValidationError

from app.api.errors import ApiError
from app.core.clock import local_today
from app.core.config import REPO_DIR, get_settings
from app.db.seed import ensure_defaults
from app.db.session import get_sessionmaker, session_scope
from app.main import app
from app.models.enums import Role
from app.schemas.users import UserCreate
from app.services.users import MIN_PASSWORD_LENGTH, create_user

# Without look-alikes such as 0 and o: the password is often read from one screen and typed on another.
CLEAR_CHARACTERS = "abcdefghjkmnpqrstuvwxyz23456789"

MESSAGES = {
    "full_name": "Ism bo'sh bo'lmasin va 200 belgidan oshmasin.",
    "login": "Login 3-64 belgi: lotin harflari, raqamlar va . _ @ + - belgilari.",
    "password": "Parol 200 belgidan oshmasin.",
    "login_taken": "Bu login band.",
    "password_equals_login": "Parol login bilan bir xil bo'lmasin.",
    "password_too_short": f"Parol kamida {MIN_PASSWORD_LENGTH} belgidan iborat bo'lsin.",
    "password_too_simple": "Parolni topish oson: harf ham bo'lsin, login yoki «qwerty» kabi so'z bo'lmasin.",
}


@dataclass(frozen=True)
class Command:
    """`run` returns the exit code; `add_arguments` declares the options, if there are any."""

    help: str
    run: Callable[[argparse.Namespace], int]
    add_arguments: Callable[[argparse.ArgumentParser], None] | None = None


def _admin_arguments(parser: argparse.ArgumentParser) -> None:
    parser.add_argument("--login", required=True, help="kirish uchun login")
    parser.add_argument("--name", required=True, help="to'liq ismi")
    parser.add_argument("--password-stdin", action="store_true", help="parolni stdin orqali olish")


def _create_admin(args: argparse.Namespace) -> int:
    """First account of a new installation; the others are added in the panel."""
    typed = sys.stdin.readline().rstrip("\r\n") if args.password_stdin else _ask_password()
    password = _random_password() if typed is None else typed
    try:
        data = UserCreate(full_name=args.name, login=args.login, role=Role.ADMIN, password=password)
        with session_scope() as db:
            create_user(db, data, actor=None, request=None)
    except ValidationError as error:
        return _fail(str(error.errors()[0]["loc"][0]))
    except ApiError as error:
        return _fail(error.code)
    print(f"Administrator yaratildi: {data.login}")
    if typed is None:
        print(f"Parol: {password}")
        print("Parolni saqlab qo'ying: u qayta ko'rsatilmaydi.")
    return 0


def _ask_password() -> str | None:
    """The password typed at the terminal; None when there is no terminal or nothing was typed."""
    if not sys.stdin.isatty():
        return None
    while password := getpass("Parol (bo'sh qoldirsangiz, tasodifiy parol yaratiladi): "):
        if getpass("Parolni takrorlang: ") == password:
            return password
        print("Parollar bir xil emas, qaytadan kiriting.", file=sys.stderr)
    return None


def _random_password() -> str:
    return "-".join("".join(secrets.choice(CLEAR_CHARACTERS) for _ in range(4)) for _ in range(4))


def _fail(code: str) -> int:
    print(f"Xato: {MESSAGES.get(code, code)}", file=sys.stderr)
    return 1


def _seed(_args: argparse.Namespace) -> int:
    """Missing dictionary rows; safe to run at every start of the container."""
    with session_scope() as db:
        report = ensure_defaults(db)
    print(
        f"Lug'atlar tayyor. Qo'shildi: tumanlar {report.districts}, kurslar {report.courses}, "
        f"manbalar {report.sources}, muassasalar {report.organizations}."
    )
    return 0


def _demo_arguments(parser: argparse.ArgumentParser) -> None:
    parser.add_argument("--password", help="uchala hisobning paroli; berilmasa, tasodifiy yaratiladi")
    parser.add_argument("--folder", type=Path, help="namunaviy fayllar papkasi (odatda DATA_DIR/namunalar)")
    parser.add_argument("--leads", type=int, default=8000, help="lidlar soni (odatda 8000)")
    parser.add_argument("--days", type=int, default=184, help="necha kunlik tarix (odatda yarim yil)")


def _demo(args: argparse.Namespace) -> int:
    """An empty database gets half a year of an invented centre; a database in use is left alone."""
    sys.path.append(str(REPO_DIR))  # the generator lives next to backend/, not inside it
    from sintetik.world import WorldConfig

    from app.services import demo

    folder: Path = args.folder or get_settings().data_dir / "namunalar"
    password = args.password or _random_password()
    config = WorldConfig(
        end=local_today(),
        days=args.days,
        leads=args.leads,
        citizens=max(1500, args.leads * 3 // 16),
        groups=max(40, args.leads // 200),
    )
    print("Sintetik ma'lumot tayyorlanyapti, bir-ikki daqiqa kuting.", flush=True)
    try:
        for batch in demo.fill(get_sessionmaker(), folder, config, password):
            print(f"  {batch.file_name}: {batch.rows_new} ta yangi qator", flush=True)
    except demo.DemoRefused:
        print("Xato: bazada ma'lumot bor. Demo faqat bo'sh bazaga yuklanadi.", file=sys.stderr)
        return 1
    except demo.DemoFailed as error:
        print("Xato: {} yuklanmadi ({}).".format(*error.args), file=sys.stderr)
        return 1
    print(f"Tayyor. Fayllar: {folder}")
    print(f"Loginlar: {', '.join(role.value for role in demo.ACCOUNTS)}. Hammasining paroli: {password}")
    return 0


def _print_openapi(_args: argparse.Namespace) -> int:
    print(json.dumps(app.openapi(), ensure_ascii=False, indent=2))
    return 0


# A new command is one more entry here.
COMMANDS: dict[str, Command] = {
    "create-admin": Command("administrator hisobini yaratish", _create_admin, _admin_arguments),
    "seed": Command("boshlang'ich lug'atlarni (tumanlar, kurslar) to'ldirish", _seed),
    "demo": Command("bo'sh bazani sintetik ma'lumot bilan to'ldirish", _demo, _demo_arguments),
    "openapi": Command("API sxemasini (OpenAPI, JSON) chiqarish", _print_openapi),
}


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="python -m app.cli", description="TTA nazorat paneli buyruqlari")
    subparsers = parser.add_subparsers(dest="command", metavar="buyruq", required=True)
    for name, command in COMMANDS.items():
        subparser = subparsers.add_parser(name, help=command.help)
        if command.add_arguments:
            command.add_arguments(subparser)
    args = parser.parse_args(argv)
    return COMMANDS[args.command].run(args)


if __name__ == "__main__":
    sys.exit(main())
