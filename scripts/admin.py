from __future__ import annotations
import argparse
import getpass
import hashlib
import re
import sys
from urllib.parse import urlsplit
from .camara.common import ROOT, Supabase, load_env, request, required


def connect():
    import psycopg

    return psycopg.connect(required("DATABASE_URL"), connect_timeout=15)


def inspect(conn):
    rows = conn.execute(
        "select tablename,rowsecurity from pg_tables where schemaname='public' order by tablename"
    ).fetchall()
    print(
        "Existing public tables:",
        ", ".join(f"{name} (RLS={rls})" for name, rls in rows) or "(none)",
    )
    return rows


def migrate():
    with connect() as conn:
        inspect(conn)
        conn.execute(
            "create table if not exists public.ck_schema_migrations (name text primary key, hash text not null, applied_at timestamptz not null default now())"
        )
        conn.execute(
            "revoke all on public.ck_schema_migrations from anon, authenticated"
        )
        conn.execute(
            "alter table public.ck_schema_migrations enable row level security"
        )
        for path in sorted((ROOT / "supabase/migrations").glob("*.sql")):
            sql = path.read_text()
            checksum = hashlib.sha256(sql.encode()).hexdigest()
            existing = conn.execute(
                "select hash from public.ck_schema_migrations where name=%s",
                (path.name,),
            ).fetchone()
            if existing:
                if existing[0] != checksum:
                    raise ValueError(
                        f"Applied migration was changed: {path.name}; create a new migration"
                    )
                print("Already applied:", path.name)
                continue
            conn.execute(sql)
            conn.execute(
                "insert into public.ck_schema_migrations(name,hash) values(%s,%s)",
                (path.name, checksum),
            )
            print("Applied:", path.name)
        # All migration files and migration ledger commit atomically on context exit.


def disable_signup():
    hostname = urlsplit(required("NEXT_PUBLIC_SUPABASE_URL")).hostname or ""
    match = re.fullmatch(r"([a-z0-9]+)\.supabase\.co", hostname)
    if not match:
        raise ValueError(
            "disable-signup requires the original Supabase project URL (*.supabase.co)"
        )
    project = match.group(1)
    response = request(
        f"https://api.supabase.com/v1/projects/{project}/config/auth",
        method="PATCH",
        headers={"Authorization": "Bearer " + required("SUPABASE_ACCESS_TOKEN")},
        data={"disable_signup": True},
    )
    if response.get("disable_signup") is not True:
        raise ValueError("Signup configuration was not confirmed")
    print("Public signup disabled")


def main():
    load_env()
    parser = argparse.ArgumentParser(
        description="Inspect/migrate the existing Supabase project and manage invited users"
    )
    sub = parser.add_subparsers(dest="command", required=True)
    for name in ("inspect", "migrate", "disable-signup"):
        sub.add_parser(name)
    q = sub.add_parser("quota")
    q.add_argument("limit", type=int)
    c = sub.add_parser("create-user")
    c.add_argument("email")
    g = sub.add_parser("grant-access")
    g.add_argument("email")
    args = parser.parse_args()
    try:
        if args.command == "inspect":
            with connect() as conn:
                inspect(conn)
        elif args.command == "migrate":
            migrate()
        elif args.command == "disable-signup":
            disable_signup()
        elif args.command == "quota":
            if args.limit <= 0:
                raise ValueError("Quota must be positive")
            Supabase().upsert(
                "ck_settings",
                [{"key": "daily_query_limit", "value": args.limit}],
                conflict="key",
            )
            print("Daily quota updated")
        elif args.command == "create-user":
            password = getpass.getpass("Password (hidden): ")
            if len(password) < 12:
                raise ValueError("Use a password of at least 12 characters")
            if password != getpass.getpass("Confirm password (hidden): "):
                raise ValueError("Passwords do not match")
            db = Supabase()
            user = db.auth(
                "admin/users",
                {"email": args.email, "password": password, "email_confirm": True},
            )
            db.upsert("ck_members", [{"user_id": user["id"]}], conflict="user_id")
            print("User created and access granted")
        elif args.command == "grant-access":
            db = Supabase()
            page = 1
            found = None
            while True:
                users = db.auth(
                    f"admin/users?page={page}&per_page=100", method="GET"
                ).get("users", [])
                found = next(
                    (
                        u
                        for u in users
                        if u.get("email", "").lower() == args.email.lower()
                    ),
                    None,
                )
                if found or len(users) < 100:
                    break
                page += 1
            if not found:
                raise ValueError("No matching user; create or invite the account first")
            db.upsert("ck_members", [{"user_id": found["id"]}], conflict="user_id")
            print("Access granted")
        return 0
    except (ValueError, RuntimeError, OSError) as exc:
        print("Administrative operation stopped:", str(exc), file=sys.stderr)
        return 1
    except Exception as exc:
        # Database exceptions can echo connection strings: print only class, never credentials.
        print("Database operation failed:", type(exc).__name__, file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
