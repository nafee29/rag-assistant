# Operations

## Running a public server

You need a Linux server with 8 GB of memory (Intel, AMD or ARM), [Docker](https://docs.docker.com/engine/install/), and a domain name that points to it. [DuckDNS](https://www.duckdns.org) offers free names.

1. Open ports 80 and 443 in the server's firewall, and in your provider's firewall if it has one.
2. In the [Google Cloud console](https://console.cloud.google.com/auth), create an OAuth client of the type "Web application". Add `https://YOUR-DOMAIN/api/auth/callback/google` as a redirect address, and publish the app so that everyone can sign in.
3. Copy `.env.example` to `.env` and fill in everything, including the lines for a public server at the end.
4. Start the app and load the sample documents:

```bash
docker compose up --build --detach --wait
docker compose exec api python -m app.seed_demo
docker compose exec api python -m app.make_admin you@gmail.com   # after signing in once
```

[`compose.online.yaml`](../compose.online.yaml) adds HTTPS with an automatic certificate, security headers, restarts and log limits. Google sign-in replaces passwords. To update, run `git pull` and the first command again.

All uploads together may take up to 5 GB. Change this with `MAX_TOTAL_UPLOAD_MB` in `.env`. The other settings in [`config.py`](../backend/app/config.py) work the same way.

## Backups

The `backup` service saves the database and all PDFs to `backups/` every day and keeps the last 7.

- Copy the folder to another place too, because it is on the same disk as the originals.
- Keep it private, because it holds everyone's documents.
- Keep `BETTER_AUTH_SECRET` from `.env` as well. It is not in the backup, and sign-in does not work without it.

```bash
docker compose run --rm --no-deps backup once                         # back up now

docker compose stop web api worker                                    # restore
docker compose run --rm --no-deps backup restore 2026-12-27T100807Z   # a folder in backups/
docker compose up --detach --wait
docker compose exec api python -m app.reindex                         # rebuild the search index
```

The previous database is kept under another name, so a restore can be undone. CI deletes and restores documents this way on every pull request.
