# OCMS — Installation Guide

**Officers Courses Management System (OCMS) — version 1.0**

This folder contains:

| File | What it is |
|---|---|
| `ocms_production_bundle_v1.0.zip` | The application: source code, Docker files, nginx config, install and update scripts |
| `OCMS_Setup_Guide.md` | This guide |

Keep the two files together. The ZIP is opened **on the server**, not on a personal
computer.

---

## 1. What you need

- An Ubuntu Server (22.04 or 24.04 recommended), or any Linux with Docker.
- A **sudo** (administrator) account on that server.
- 4 GB of RAM and 20 GB of free disk space.
- The server's LAN address, for example `192.168.1.100`.
- Internet on the server **for the first installation only** (Docker images and
  packages are downloaded once). For a server with no internet, see section 7.

The only ports opened are **80 (HTTP)** and **443 (HTTPS)**. The database and cache
are never reachable from the network — they run inside Docker.

---

## 2. Install on the Ubuntu server (3 steps)

Copy the ZIP to the server (USB or `scp`), then run:

```bash
unzip ocms_production_bundle_v1.0.zip
cd ocms_production_bundle_v1.0
chmod +x deploy/*.sh
cd deploy && sudo ./install_wizard.sh
```

The wizard asks a few questions, then installs Docker, creates all passwords
automatically, builds the system, prepares the database, and creates the
administrator account. The first run takes **5–15 minutes**.

> If `sudo ./install_wizard.sh` says *permission denied*, run
> `chmod +x deploy/*.sh` first (this happens when the ZIP was built on Windows).

### Questions the wizard asks

| Question | Recommended answer |
|---|---|
| Server LAN IP address | The server's own address, e.g. `192.168.1.100` |
| Serve HTTPS with a self-signed certificate? | **Yes** (use No only for an isolated test) |
| Super Admin e-mail address | e.g. `admin@ocms.lan` — do **not** use `.local` |
| Generate a strong Super Admin password? | **Yes** (it is printed at the end) |
| Generate the PostgreSQL password? | **Yes** |
| Configure ufw firewall for this LAN only? | **Yes** — keep your SSH session open until you confirm it still works |
| Pre-built images found — load them? | Only appears when `deploy/images/` is present |

Write down the e-mail and password shown in the **SYSTEM READY** block at the end.

---

## 3. First sign-in

1. On a computer on the same LAN, open `https://192.168.1.100` (use your IP).
2. The browser warns about the certificate — choose **Advanced → Proceed**. The
   certificate is self-signed because the server is not on the internet.
3. Sign in with the Super Admin e-mail and password from the wizard.
4. Immediately change the password from the Administration screens.

To remove the browser warning on staff computers, install
`deploy/certs/server.crt` in their trust store (Windows: double-click the file →
Install Certificate → Local Machine → Trusted Root Certification Authorities).

---

## 4. Day-to-day commands

Run these from the `deploy` folder on the server.

```bash
# Is everything running?
sudo docker compose ps

# Live logs (Ctrl+C to stop watching)
sudo docker compose logs -f backend celery_worker

# Stop / start (data is kept)
sudo docker compose stop
sudo docker compose up -d

# Backup the database (run nightly; copy the file off the server)
sudo docker compose exec -T postgres pg_dump -U ocms ocms | gzip > ocms-$(date +%F).sql.gz
```

**Restore a backup** (only if needed):

```bash
gunzip -c ocms-2026-11-15.sql.gz | sudo docker compose exec -T postgres psql -U ocms -d ocms
```

---

## 5. Updating the system later

Code updates use the second script. It backs up the database, rebuilds, applies any
database changes, and removes old images.

```bash
cd deploy && sudo ./update_ocms.sh
```

- If the server was installed from a **git clone**, the script pulls the latest code.
- If it was installed from a **ZIP**, unpack the new release over the same folders
  first, then run the script (it rebuilds the files on disk).
- Use `--skip-backup` only if you have taken a backup yourself.

The previous version is kept as `ocms-backend:rollback` / `ocms-frontend:rollback`
in case you need to go back.

---

## 6. Optional: preview on Windows first

Windows is **not** the deployment target. To preview the system on a Windows PC,
use Docker Desktop with the Ubuntu app (WSL 2):

1. Install Docker Desktop and enable the WSL 2 integration for Ubuntu.
2. Open the Ubuntu terminal, copy the ZIP into it, and unzip it.
3. Run `cd <folder>/deploy && sudo ./install_wizard.sh`.
4. When asked for the LAN IP, enter `127.0.0.1` for a local-only preview, and answer
   **No** to the firewall question.
5. Open `https://localhost` and sign in with the credentials the wizard prints.

This is only for reviewing the screens; real use is on the Ubuntu server.

---

## 7. Server without internet (air-gapped)

On a computer **with** internet, from the project folder:

```bash
./deploy/make-bundle.sh
```

This creates `deploy/images/ocms-images-latest.tar.gz`. Copy the whole `deploy/`
folder (including `images/`) plus the ZIP contents to the server, then run the
wizard — it detects the images and offers to load them instead of downloading.

Docker itself must be installed on the server beforehand when there is no internet.

---

## 8. Troubleshooting

| Symptom | What to do |
|---|---|
| Page does not load | `sudo docker compose ps` — every service should say `Up`/`healthy`. Then `sudo docker compose logs --tail 50 frontend backend` |
| "Invalid e-mail or password" | Use exactly the e-mail chosen in the wizard. The password is in `deploy/.env` (`SEED_SUPER_ADMIN_PASSWORD`) |
| Browser certificate warning | Expected with a self-signed certificate — proceed, or install `deploy/certs/server.crt` as described in section 3 |
| A container keeps restarting | `sudo docker compose logs --tail 80 <name>`. Most often the disk is full (`df -h`) or `deploy/.env` was edited incorrectly |
| Port 80 or 443 already in use | Stop whatever uses it, or set `HTTP_PORT`/`HTTPS_PORT` in `deploy/.env` and restart with `sudo ./install_wizard.sh` |
| Disk filling up | `sudo docker image prune -f` and `sudo docker system df` |
| `ufw` locked out SSH | Connect from the console and run `sudo ufw allow from <your-LAN> to any port 22 proto tcp` |
| Locked out of the admin account | Contact the developer; the account password is changed from the Administration screens, not the database |

---

## 9. Security checklist

- [ ] Change the Super Admin password after the first sign-in.
- [ ] Keep `deploy/.env` and `deploy/certs/` private (`chmod 600 .env`). They contain
      all passwords and the private TLS key.
- [ ] Never publish ports 5432 (PostgreSQL) or 6379 (Redis). The supplied
      configuration does not, so do not edit that part.
- [ ] Use HTTPS. HTTP mode (`--http`) sends passwords in clear text and is for
      isolated testing only.
- [ ] Take a nightly database backup and store a copy **off** the server.
- [ ] Keep the Ubuntu system updated: `sudo apt update && sudo apt upgrade`.

---

*OCMS version 1.0 — handover package. For support, contact the developer who
provided this archive.*
