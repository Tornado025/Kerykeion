# Run the demo on your own laptop

These steps give you the same app and the same data as the main demo machine. You need Docker Desktop, Python 3.12, Node 24 and about 15 GB of free disk space. Do this at least a day before the demo.

The data is not in Git. It comes from the restore bundle of 22 November 2026 (`RESTORE.txt`, `restore.list`, `artifacts/`). Copy it to `artifacts/restore-bundle/` in this repository, so that `artifacts/restore-bundle/RESTORE.txt` exists. Git ignores that folder.

Run everything from the repository folder.

**1. Check the bundle.** Every line should say OK.

```bash
(cd artifacts/restore-bundle && shasum -a 256 -c SHA256SUMS | grep -v ': OK$' ; echo done)
```

**2. Install the app.**

```bash
cp .env.example .env
python3.12 -m venv .venv
.venv/bin/pip install -r requirements.lock
npm --prefix frontend ci
npm --prefix frontend run build
```

**3. Start the databases.**

```bash
docker compose up -d --wait
```

**4. Load the data into the new, empty database.** Do not run this on a database that already has data.

```bash
docker compose exec -T postgres psql -U kerykeion -d kerykeion -v ON_ERROR_STOP=1 -c "CREATE EXTENSION IF NOT EXISTS btree_gist;"
docker compose cp artifacts/restore-bundle/restore.list postgres:/tmp/restore.list
docker compose exec -T postgres pg_restore -U kerykeion --use-list=/tmp/restore.list --no-owner --no-acl --exit-on-error -d kerykeion < artifacts/restore-bundle/artifacts/kerykeion.dump
.venv/bin/python -m backend.cli migrate
```

**5. Fill MongoDB and Neo4j from PostgreSQL.** This is the slow step.

```bash
.venv/bin/python -m scripts.reconcile --consumer both
```

**6. Check the counts.**

```bash
docker compose exec -T postgres psql -U kerykeion -d kerykeion -c "SELECT (SELECT count(*) FROM release) releases, (SELECT count(*) FROM variant) variants, (SELECT count(*) FROM assertion_version) versions"
```

Expect 23 releases, 41,138 variants and 173,721 versions. `mongosh "mongodb://localhost:27018/kerykeion" --eval "db.scv_evidence.countDocuments()"` should also give 173,721.

**7. Start the app.** From now on this is the only command you need.

```bash
scripts/start_demo.sh
```

Open http://127.0.0.1:8001 and create an account. Accounts are local to your laptop.

After pulling new code, rebuild the pages with `npm --prefix frontend run build`; the start script does not do it for you.

Then follow the [demo runbook](demo-runbook.md).
