# Backend structure

This directory houses the backend service structure for the FastAPI application, including:

- `app/` for the FastAPI application code.
- `alembic/` for database migrations.
- `tests/` for automated tests.
- `scripts/` for helper scripts.

## Environment configuration

Set `DATABASE_URL` to a SQLAlchemy-compatible MySQL URL. For PyMySQL, use:

    DATABASE_URL=mysql+pymysql://user:password@host:3306/database

The backend supports Python 3.11.x (see `backend/pyproject.toml` for the exact range).

`ALLOWED_HOSTS` supports JSON arrays or a comma-separated list of hosts. Whitespace is trimmed for the CSV format. When using `source .env`, prefer single-quoted JSON so the shell does not strip the quotes. For example:

    ALLOWED_HOSTS='["alphater.kz","www.alphater.kz"]'

Or:

    ALLOWED_HOSTS=alphater.kz,www.alphater.kz

The same formatting rules apply to `TRUSTED_PROXIES`, `CORS_ALLOW_ORIGINS`, `CORS_ALLOW_METHODS`,
`CORS_ALLOW_HEADERS`, and `OUTGOING_HTTP_ALLOWLIST`. Leaving the value empty results in an empty list;
omit the variable entirely to use defaults instead.

### Admin panel

The admin panel is available at `/admin`. By default it is restricted to loopback
addresses only. Set `ADMIN_LOCAL_ONLY=false` to allow access from non-localhost
clients. To reach it remotely while keeping the restriction enabled, use an SSH
tunnel (for example: `ssh -L 8080:127.0.0.1:8000 user@host`). When enabled,
requests must originate from `127.0.0.1` or `::1`.
