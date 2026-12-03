from pathlib import Path
from typing import Any

import psycopg
from psycopg import sql
from psycopg.conninfo import make_conninfo
from pydantic import SecretStr

from etl.db_config import DatabaseSettings, RolePasswordSettings

MIGRATIONS_DIR = Path(__file__).resolve().parent.parent / "migrations"

CREATE_TRACKING_TABLE = """
CREATE TABLE IF NOT EXISTS public.schema_migrations (
    filename   text PRIMARY KEY,
    applied_at timestamptz NOT NULL DEFAULT now()
)
"""


def find_migration_files(directory: Path) -> list[Path]:
    return sorted(directory.glob("*.sql"))


def apply_migrations(conn: psycopg.Connection[Any], directory: Path = MIGRATIONS_DIR) -> list[str]:
    conn.execute(CREATE_TRACKING_TABLE)
    rows = conn.execute("SELECT filename FROM public.schema_migrations").fetchall()
    already_applied = {row[0] for row in rows}

    applied_now: list[str] = []
    for path in find_migration_files(directory):
        if path.name in already_applied:
            continue
        with conn.transaction():
            conn.execute(path.read_text(encoding="utf-8-sig"))
            conn.execute("INSERT INTO public.schema_migrations (filename) VALUES (%s)", (path.name,))
        applied_now.append(path.name)
    return applied_now


def set_role_passwords(conn: psycopg.Connection[Any], passwords: dict[str, SecretStr]) -> None:
    for role, password in passwords.items():
        conn.execute(sql.SQL("ALTER ROLE {} PASSWORD {}").format(sql.Identifier(role), sql.Literal(password.get_secret_value())))


def main() -> None:
    settings = DatabaseSettings() # type: ignore[call-arg]
    role_passwords = RolePasswordSettings().by_role # type: ignore[call-arg]
    with psycopg.connect(make_conninfo(**settings.connection_kwargs), autocommit=True) as conn:
        applied = apply_migrations(conn)
        set_role_passwords(conn, role_passwords)
    if applied:
        for name in applied:
            print(f"applied {name}")
    else:
        print("nothing to apply")
    print("role passwords updated")


if __name__ == "__main__":
    main()