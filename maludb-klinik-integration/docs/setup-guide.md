# Setup-Guide: MaluDB in Klinik-Umgebung

## 1. Host-Voraussetzungen

| Ressource | Minimum | Empfohlen (Production) |
|-----------|---------|------------------------|
| CPU | 4 Cores | 8 Cores (x86_64 oder arm64) |
| RAM | 8 GB | 32 GB (für 14B-Modell + DB) |
| Disk | 100 GB SSD | 1 TB NVMe (Verbatim Archive) |
| GPU | Optional | NVIDIA A100 / RTX 4090 (für 14B-Modelle) |
| OS | Ubuntu 24.04 LTS | Ubuntu 24.04 LTS (Noble Numbat) |
| Netzwerk | Klinik-LAN | Klinik-LAN + VPN für Remote-Admin |

---

## 2. Bootstrap (Frische Installation)

### 2.1 OS vorbereiten

```bash
# OS prüfen
lsb_release -a
# Erwartet: Release: 24.04, Codename: noble

# Update
sudo apt-get update
sudo apt-get -y upgrade

# Basis-Tools
sudo apt-get install -y git curl ca-certificates
```

### 2.2 Repository klonen

```bash
git clone https://github.com/maludb/maludb-core.git ~/maludb-core
cd ~/maludb-core

# Submodule initialisieren (llama.cpp)
git submodule update --init --recursive

# Prüfen
ls third_party/llama.cpp/CMakeLists.txt
```

### 2.3 Bootstrap ausführen

```bash
# Dry-Run (empfohlen)
./scripts/maludb-bootstrap --dry-run

# Ausführen (2-5 Minuten)
sudo ./scripts/maludb-bootstrap
```

**Erwartete Ausgabe (gekürzt):**
```
==> Preflight
 ✓ Ubuntu 24.04 detected
 ✓ Repo root: /home/$USER/maludb-core

==> Installing apt dependencies
 ✓ PGDG repo configured
 ✓ Installed: postgresql-17 postgresql-server-dev-17 postgresql-17-pgvector ...

==> Building maludb_core (PGXS) and maludb_mc2dbd
 ✓ maludb_core built
 ✓ maludb_mc2dbd built

==> Installing maludb_core into PostgreSQL
 ✓ maludb_core installed

==> Creating OS service users
 ✓ Created OS group maludb
 ✓ Created OS user maludb_mc2dbd
 ✓ Created OS user maludb_modeld

==> Configuring PostgreSQL roles and database
 ✓ Created database maludb
 ✓ Extension active in maludb

==> Installing config files
 ✓ Installed /etc/maludb/maludb.conf
 ✓ Installed /etc/maludb/maludb-modeld.conf
 ✓ Installed /etc/maludb/maludb-mc2dbd.conf

==> TLS bootstrap
 ✓ Generated self-signed TLS cert at /etc/maludb/tls/server.crt

==> Installing service binaries
 ✓ Installed: /usr/local/sbin/maludb_mc2dbd, /usr/local/sbin/maludb_modeld

==> systemd units
 ✓ Installed maludb-mc2dbd.service and maludb-modeld.service

==> Bootstrap complete
```

**Pass-Kriterium:** Jede Sektion endet mit ✓, Script exit 0.

---

## 3. Validierung

```bash
./scripts/maludb-validate
```

**Erwartet:**
```
PASS PostgreSQL reachable (PostgreSQL 17.x ...)
PASS maludb_core 0.100.0 installed
PASS pgvector demo table reachable
WARN pgvector demo table empty (ok if no rows inserted yet)
PASS pgaudit present in shared_preload_libraries
PASS pgaudit.log = 'read, write, ddl, role, function'
WARN no GPU detected (CPU-only install — dev OK; production benchmarks want a GPU)
PASS model runtime stub mode functional
PASS 14 maludb.r10 tools registered
PASS stage boundary clean
PASS end-to-end stub pipeline
WARN listener not running at http://127.0.0.1:5329

Validation OK: 9 pass / 3 warn / 0 fail (12 checks)
```

**Pass-Kriterium:** Keine FAIL-Lines. WARN ist akzeptabel für CPU-only und leere Demo-Tabelle.

---

## 4. Listener starten

```bash
# Enable + Start
sudo systemctl enable --now maludb-mc2dbd

# Status prüfen
systemctl status maludb-mc2dbd --no-pager
# Erwartet: Active: active (running)

# Health-Check
curl -fsS http://127.0.0.1:5329/healthz
# Erwartet: ok

# MCP Initialize
curl -fsS -X POST http://127.0.0.1:5329/   -H 'Content-Type: application/json'   -d '{"jsonrpc":"2.0","id":1,"method":"initialize"}' | jq .

# Erwartet:
# {
#   "jsonrpc": "2.0",
#   "id": 1,
#   "result": {
#     "protocolVersion": "2025-11-25",
#     "capabilities": {"tools": {"listChanged": false}},
#     "serverInfo": {"name": "maludb_mc2dbd", "version": "0.1.0"}
#   }
# }
```

---

## 5. Klinische Tenant-Schemas anlegen

```bash
# Notaufnahme
sudo -u postgres psql -d maludb -c "CREATE USER klinik_notaufnahme"
sudo -u postgres psql -d maludb -c "GRANT maludb_user TO klinik_notaufnahme"
sudo -u postgres psql -d maludb -c "CREATE SCHEMA notaufnahme AUTHORIZATION klinik_notaufnahme"
sudo -u postgres psql -d maludb -c "ALTER ROLE klinik_notaufnahme SET search_path TO notaufnahme, maludb_core, public"
sudo -u postgres psql -d maludb -c "SELECT * FROM maludb_core.enable_memory_schema('notaufnahme')"

# Radiologie
sudo -u postgres psql -d maludb -c "CREATE USER klinik_radiologie"
sudo -u postgres psql -d maludb -c "GRANT maludb_user TO klinik_radiologie"
sudo -u postgres psql -d maludb -c "CREATE SCHEMA radiologie AUTHORIZATION klinik_radiologie"
sudo -u postgres psql -d maludb -c "ALTER ROLE klinik_radiologie SET search_path TO radiologie, maludb_core, public"
sudo -u postgres psql -d maludb -c "SELECT * FROM maludb_core.enable_memory_schema('radiologie')"

# Chirurgie
sudo -u postgres psql -d maludb -c "CREATE USER klinik_chirurgie"
sudo -u postgres psql -d maludb -c "GRANT maludb_user TO klinik_chirurgie"
sudo -u postgres psql -d maludb -c "CREATE SCHEMA chirurgie AUTHORIZATION klinik_chirurgie"
sudo -u postgres psql -d maludb -c "ALTER ROLE klinik_chirurgie SET search_path TO chirurgie, maludb_core, public"
sudo -u postgres psql -d maludb -c "SELECT * FROM maludb_core.enable_memory_schema('chirurgie')"

# Weitere: labor, op_management, pflege, qm_forschung
```

---

## 6. Lokales Modell registrieren (optional, für Tests)

```bash
# llama.cpp bauen (CPU)
make -C runtime

# Binary installieren
sudo install -m 0755 $(pwd)/third_party/llama.cpp/build/bin/llama-cli /usr/local/bin/llama-cli
sudo install -m 0644 $(pwd)/third_party/llama.cpp/build/bin/lib*.so /usr/local/lib/
sudo ldconfig

# Modell herunterladen (Qwen-2.5-0.5B für Smoke-Tests)
sudo install -d -o maludb_modeld -g maludb /var/lib/maludb/models
sudo curl -fsSL -o /var/lib/maludb/models/qwen2.5-0.5b.q4_k_m.gguf   https://huggingface.co/Qwen/Qwen2.5-0.5B-Instruct-GGUF/resolve/main/qwen2.5-0.5b-instruct-q4_k_m.gguf
sudo chown maludb_modeld:maludb /var/lib/maludb/models/*.gguf

# Modell in MaluDB registrieren
sudo -u postgres psql -d maludb <<'SQL'
SET search_path TO maludb_core, public;
SELECT register_model_provider('local-llama', 'local_runtime', 'llama-cli', NULL, 'internal');
SELECT register_model_alias(
  'tiny', 'local-llama', 'qwen2.5-0.5b-instruct',
  '/var/lib/maludb/models/qwen2.5-0.5b.q4_k_m.gguf',
  NULL, 'Q4_K_M', 32768,
  '{"temperature":0,"max_tokens":256}'::jsonb
);
SELECT register_prompt_template('r10-greet', 'Say hi to :name, briefly.');
SQL

# Model Gateway starten
sudo systemctl enable --now maludb-modeld
systemctl status maludb-modeld --no-pager
```

---

## 7. TLS & Bearer Token (Production-Härtung)

```bash
# 1. Bearer Token generieren
TOKEN=$(openssl rand -base64 48)

# 2. In Config schreiben
sudo cp /etc/maludb/maludb-mc2dbd.conf /etc/maludb/maludb-mc2dbd.conf.bak
sudo awk -v token="$TOKEN" '
BEGIN { done=0 }
/^#?[[:space:]]*BEARER_TOKEN=/ {
  print "BEARER_TOKEN="" token """
  done=1
  next
}
{ print }
END {
  if (!done) print "BEARER_TOKEN="" token """
}
' /etc/maludb/maludb-mc2dbd.conf.bak | sudo tee /etc/maludb/maludb-mc2dbd.conf >/dev/null

sudo chown root:maludb /etc/maludb/maludb-mc2dbd.conf
sudo chmod 0640 /etc/maludb/maludb-mc2dbd.conf

# 3. TLS aktivieren (selbstsigniert für Dev, CA-signiert für Prod)
sudo awk '
BEGIN { seen_tls=0; seen_cert=0; seen_key=0 }
/^#?[[:space:]]*TLS=/ { print "TLS=true"; seen_tls=1; next }
/^#?[[:space:]]*TLS_CERT=/ { print "TLS_CERT=/etc/maludb/tls/server.crt"; seen_cert=1; next }
/^#?[[:space:]]*TLS_KEY=/ { print "TLS_KEY=/etc/maludb/tls/server.key"; seen_key=1; next }
{ print }
END {
  if (!seen_tls) print "TLS=true"
  if (!seen_cert) print "TLS_CERT=/etc/maludb/tls/server.crt"
  if (!seen_key) print "TLS_KEY=/etc/maludb/tls/server.key"
}
' /etc/maludb/maludb-mc2dbd.conf.bak | sudo tee /etc/maludb/maludb-mc2dbd.conf >/dev/null

# 4. Restart
sudo systemctl restart maludb-mc2dbd

# 5. Test (mit TLS + Bearer)
curl -fsSk -X POST https://127.0.0.1:5329/   -H "Authorization: Bearer $TOKEN"   -H 'Content-Type: application/json'   -d '{"jsonrpc":"2.0","id":1,"method":"initialize"}' | jq .
```

---

## 8. Backup einrichten

```bash
# Nightly: pg_basebackup (PITR-fähig)
0 2 * * * sudo -u postgres pg_basebackup -D /backups/maludb/$(date +\%F) -Ft -z -P --wal-method=stream

# Hourly: pg_dump (logical, für einzelne Tenant-Restore)
0 * * * * sudo -u postgres pg_dump -Fc -d maludb -f /backups/maludb/logical/maludb-$(date +\%F-\%H).dump

# WAL-Archivierung (für PITR)
# In postgresql.conf:
# archive_mode = on
# archive_command = 'cp %p /backups/maludb/wal/%f'
# wal_level = replica
# max_wal_senders = 3
```

---

## 9. Häufige Fehler

| Fehler | Ursache | Lösung |
|--------|---------|--------|
| `E: Unable to locate package postgresql-17` | PGDG Repo fehlt | `sudo apt-get update`, prüfe `/etc/apt/sources.list.d/pgdg.list` |
| `Peer authentication failed` | pg_hba.conf | `local all all peer` hinzufügen, reload |
| `make: *** No rule to make target 'install'` | Nicht im Repo-Root | `cd ~/maludb-core && sudo ./scripts/maludb-bootstrap` |
| `MHD_start_daemon failed` | Port 5329 belegt | `ss -tlnp | grep 5329`, Prozess killen |
| `TLS enabled requires tls_cert_path` | TLS=true aber keine Pfade | `TLS=false` oder Pfade setzen |
| `PG connect failed: FATAL: role maludb_mc2dbd does not exist` | Bootstrap unvollständig | `sudo ./scripts/maludb-bootstrap` erneut |

---

## 10. Upgrade

```bash
cd ~/maludb-core && git pull
sudo make install PG_CONFIG=/usr/lib/postgresql/17/bin/pg_config
sudo -u postgres psql -d maludb -c "ALTER EXTENSION maludb_core UPDATE"
sudo -u postgres psql -d maludb -c "SELECT * FROM maludb_core.enable_memory_schema('notaufnahme')"
sudo -u postgres psql -d maludb -c "SELECT * FROM maludb_core.enable_memory_schema('radiologie')"
# ... alle Tenant-Schemas refreshen
```

---

*Setup basiert auf: MaluDB install.md §0-§7, admin-guide.md §6.*
