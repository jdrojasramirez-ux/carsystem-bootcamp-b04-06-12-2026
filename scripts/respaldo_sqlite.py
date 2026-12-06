"""Utilidad CLI de respaldo y restauracion de SQLite para Carsystem."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
if str(BASE_DIR) not in sys.path:
    sys.path.insert(0, str(BASE_DIR))

from app import create_sqlite_backup, restore_sqlite_backup  # noqa: E402


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Respaldo y restauracion consistente de carsystem.db (SQLite)."
    )
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("backup", help="Genera un respaldo consistente en backups/.")
    restore_p = sub.add_parser("restore", help="Restaura un archivo .db de respaldo.")
    restore_p.add_argument("backup_file", help="Ruta al archivo de respaldo .db")

    args = parser.parse_args()
    if args.command == "backup":
        path = create_sqlite_backup()
        print(f"Respaldo creado correctamente: {path}")
        return 0
    if args.command == "restore":
        restore_sqlite_backup(args.backup_file)
        print(f"Base restaurada correctamente desde: {args.backup_file}")
        return 0
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
