# Omniventory API

A REST API for the inventory data model: SKUs, a tree of containers, and how
many of each SKU every container holds. It's built with **Connexion 3**
(spec-first, Flask app), **SQLAlchemy 2** and **SQLite or PostgreSQL**.

- API contract: [`omniventory/openapi/omniventory.yaml`](omniventory/openapi/omniventory.yaml).
  Routes, request validation and operation → handler binding all come from this file.
- DB schema: [`schema_sqlite.sql`](schema_sqlite.sql) / [`schema_postgres.sql`](schema_postgres.sql).
  Tables are created from these files. The ORM models only mirror them.

## Setup

```sh
python3 -m venv .venv-server
.venv-server/bin/pip install -e ".[dev]"            # add ",postgres" for psycopg
```

## Run

```sh
export DATABASE_URL=sqlite:///./omniventory.db          # or postgresql+psycopg://user:pw@host/db
.venv-server/bin/python scripts/init_db.py            # --reset drops and recreates (destroys data)
.venv-server/bin/uvicorn omniventory.asgi:app --host 127.0.0.1 --port 8000
```

- API: `http://127.0.0.1:8000/api/v1/...`
- Swagger UI: `http://127.0.0.1:8000/api/v1/ui/`
- Spec: `http://127.0.0.1:8000/api/v1/openapi.json`

For production, run several worker processes, e.g.
`uvicorn omniventory.asgi:app --workers 4` or
`gunicorn -k uvicorn.workers.UvicornWorker omniventory.asgi:app`.
With SQLite, keep the worker count small, because SQLite allows only one writer at a time.

### Configuration (environment variables)

| Variable | Default | |
|---|---|---|
| `DATABASE_URL` | `sqlite:///./omniventory.db` | SQLAlchemy URL |
| `API_PREFIX` | `/api/v1` | Base path the API is mounted under |
| `VALIDATE_RESPONSES` | `false` | Validate responses against the spec (on in tests) |
| `SWAGGER_UI` | `true` | Serve `<prefix>/ui/` and `<prefix>/openapi.json` |
| `SQL_ECHO` | `false` | Log SQL |

## Endpoints

| | |
|---|---|
| `GET/POST /skus` | list (`limit`, `offset`, `q`) / create |
| `GET/PATCH/DELETE /skus/{id}` | delete only if nothing is stocked anywhere |
| `GET /skus/by-identifier/{sku_identifier}` | |
| `GET /skus/{id}/locations` | where it is, with a total |
| `GET/POST /containers` | list (`parent_id`, `root`, `q`, paging) / create |
| `GET/PATCH/DELETE /containers/{id}` | `PATCH` renames or moves (cycles rejected); `DELETE` only if empty |
| `GET /containers/{id}/children`, `/tree`, `/path` | direct children, full subtree, path from the top-level container |
| `GET /containers/{id}/contents?recursive=` | recursive adds up counts over the whole subtree |
| `GET/PUT/DELETE /containers/{id}/contents/{sku_id}` | `PUT {count}` sets the count and creates the row if needed |
| `POST /containers/{id}/contents/{sku_id}/adjust` | `{delta}`, applied in one atomic update |
| `POST /transfers` | move stock between containers in one transaction |

## Domain rules

- **A count of 0 keeps the row**, so the SKU's slot in the container stays
  ready for restocking. A row is only removed by an explicit `DELETE`, and only
  when its count is 0.
- **A container can be deleted only when it's empty:** no child containers and
  no SKU with a count above 0. Rows with a count of 0 are removed along with it.
  Otherwise the API returns `409`, listing `child_container_ids` and
  `non_empty_sku_ids` so you know what to move first. The database enforces the
  same rule: `container_sku_contents.container_id` is `ON DELETE RESTRICT`.
- **A SKU can be deleted only when no container holds any of it** (same
  zero-count shortcut).
- **Transfers:**
  - `{from_container_id, to_container_id, sku_id, count}` moves `count` of one SKU.
  - Leaving out `count` moves all of that SKU.
  - Leaving out `sku_id` too moves all stock in the source container.

  The source rows stay, with a count of 0. If any part fails, nothing changes.
- **No cycles in the container tree:** a container can't be moved into itself
  or into one of its own descendants (`422`).

### Errors

All errors are [RFC 7807](https://www.rfc-editor.org/rfc/rfc7807)
`application/problem+json`, sometimes with extra fields (e.g. `available`,
`child_container_ids`).

| Status | Meaning |
|---|---|
| `400` | Request doesn't match the spec (Connexion validation) |
| `404` | Resource in the path doesn't exist |
| `409` | Conflicts with the current data: duplicate `sku_identifier`, container not empty, not enough stock |
| `422` | Well-formed request that breaks a domain rule: a cycle, or the body references something that doesn't exist |

## Code layout

```
omniventory/
  __init__.py        create_app() -> connexion.FlaskApp
  asgi.py            uvicorn entry point
  config.py          Settings from env
  db.py              engine, per-request session, SQLite FK pragma, schema bootstrap
  errors.py          domain exceptions -> problem+json
  models.py          ORM mirror of the schema
  handlers/          thin view functions, bound by operationId
  services/          domain logic over a Session; no Flask imports
  openapi/omniventory.yaml
scripts/init_db.py
tests/
```

Handlers validate nothing themselves; Connexion does that from the spec. They
call a service function, commit, and serialize the result. The services don't
import Flask, so they could be reused from a CLI, or in a future async version
(Connexion's `AsyncApp` + SQLAlchemy's async session).

## Tests

```sh
.venv-server/bin/pytest                    # SQLite, a fresh DB file per test
TEST_DATABASE_URL=postgresql+psycopg://user:pw@localhost/omniventory_test .venv-server/bin/pytest
```

The Postgres run drops and recreates the tables for every test, so use a throwaway database.

## Deployment with containers (Caddy + basic auth)

`compose.yaml` runs the API (image from `Containerfile`, based on
`debian:trixie-slim`) behind Caddy. Caddy terminates TLS and requires
HTTP basic auth on every request, Swagger UI and `openapi.json` included.
The API container is only on an `internal` network with no published
ports, so the proxy is the only way in. There is a single user and no roles.

```sh
cp .env.example .env                 # set OMNIVENTORY_HOST, ports, TLS mode
scripts/set-basic-auth.sh admin      # prompts; writes caddy/basic_auth_users
scripts/setup.sh                     # checks packages and config, says what's missing
podman compose up -d --build         # docker compose works the same way
```

Caddy won't start while `caddy/basic_auth_users` is missing. If the file is
empty, every request gets `401`. To change the password, run the script again,
then `podman compose restart caddy`.

**Rootless podman** can't bind ports below 1024. Either set
`HTTP_PORT=8080` / `HTTPS_PORT=8443` in `.env`, or run
`sysctl net.ipv4.ip_unprivileged_port_start=80`. Caddy listens inside the
container on the same ports it publishes, so redirects and HTTP/3 keep the
right port.

### TLS (`TLS_MODE` in `.env`)

- **`internal`** (default): Caddy creates its own CA on first start and keeps
  it in the `caddy-data` volume. It uses that CA to issue and renew
  certificates for `OMNIVENTORY_HOST`; names and IPs both work. Clients have
  to trust the root once:
  ```sh
  podman compose exec caddy cat /data/caddy/pki/authorities/local/root.crt > omniventory-root.crt
  curl --cacert omniventory-root.crt -u admin https://inventory.lan/api/v1/skus
  ```
  The certificate only covers the names in `OMNIVENTORY_HOST`. Connecting
  via any other name or IP fails the TLS handshake. Clients connecting by IP
  send no server name, so also set `TLS_DEFAULT_SNI` to that IP (only one
  IP is possible).
- **`acme`**: certificates from an ACME CA. Set `ACME_EMAIL`, which is
  required. Without other settings this uses Let's Encrypt, which needs a
  public DNS name, with ports 80/443 reachable from the internet or a host
  port forwarding to `HTTP_PORT`/`HTTPS_PORT`. For a private CA (step-ca,
  Caddy's `acme_server`, ...), set `ACME_CA` to its directory URL. If the
  CA's HTTPS endpoint uses a certificate from a private root, save that root
  as `caddy/acme-ca-root.pem` and set `ACME_CA_ROOT=/etc/caddy/acme-ca-root.pem`.
- **`acme_eab`**: like `acme`, plus `ACME_EAB_KEY_ID` / `ACME_EAB_HMAC_KEY`
  for CAs that require External Account Binding (ZeroSSL, commercial CAs).
  `ACME_CA` has no default here.

To adjust the TLS settings further, edit the `tls_*` snippets in `caddy/Caddyfile`.

### Data

SQLite is stored in the `api-data` volume at `/data/omniventory.db`. The
schema is created on first start (turn this off with `OMNIVENTORY_INIT_DB=false`).
Consistent backup while running:

```sh
podman compose exec -T api python3 -c "import sqlite3,sys; d=sqlite3.connect('/tmp/b.db'); sqlite3.connect('/data/omniventory.db').backup(d); d.close(); sys.stdout.buffer.write(open('/tmp/b.db','rb').read())" > omniventory-backup.db
```

For Postgres, set `OMNIVENTORY_DATABASE_URL=postgresql+psycopg://...` in
`.env`; the driver is already in the image. API settings in `.env` carry an
`OMNIVENTORY_` prefix, and compose maps them to the app's variable names
(see the comment in `compose.yaml`).
If the database runs in another container, add it to the `backend` network.

## Running behind a reverse proxy

The app has no auth of its own. The containerized setup above puts it at
the proxy. For other setups, the app works behind a proxy without code changes:

- **Bind to localhost** (`--host 127.0.0.1`) and let the proxy be the only public entry point.
- **Client IP and scheme:** uvicorn reads `X-Forwarded-For`/`-Proto` only from
  addresses listed in `--forwarded-allow-ips` (default `127.0.0.1`). Set it to
  the proxy's address if the proxy runs elsewhere.
- **Path prefix:** if the proxy publishes the API under another path,
  - and it strips the prefix before forwarding: use `uvicorn --root-path /omniventory`;
  - and it forwards the full path: set `API_PREFIX=/omniventory/api/v1`.
- **Auth:** either at the proxy (basic auth, OIDC, mTLS), or in the app later by
  adding `securitySchemes` to the spec. Connexion then calls a verification
  function per operation, and the handlers stay unchanged.
