# Sicherheit, AuthZ & Datenschutz im Klinik-Kontext

## 1. Design-Prinzipien

1. **3-Stage AuthZ:** Planning → Expansion → Assembly. Niemals nur am Ende.
2. **Tenant-Isolation:** Jede Fachabteilung = eigenes PostgreSQL-Schema + eigene Role.
3. **Provenance = Audit-Pflicht:** Jedes Faktum hat eine Herkunft. Keine anonymen Änderungen.
4. **Bitemporale Korrekturen:** Supersession statt Löschen. Forensische Nachvollziehbarkeit.
5. **Legal Hold:** Gerichtlich angeordnete Sperren überschreiben jede Retention Policy.
6. **DSGVO-Konform:** Löschung nur via Redaktion + Audit, nie Silent-Delete.

---

## 2. 3-Stage Authorization

### Stage 1: Planning (Retrieval-Plan)
- **Wer:** Authentifizierter Benutzer (Arzt, Pflege, KI-Agent)
- **Was:** Query-Envelope mit Intent, Subject, Verb, Partitionen
- **Prüfung:**
  - Token gültig? (JWT, V3-AUTH-01)
  - Role hat Zugriff auf angefragte Partitionen?
  - Zeit-Modus erlaubt? (historische Daten nur für QM/Audit)

```sql
-- Pseudocode: Planning-AuthZ
SELECT check_retrieval_planning_authz(
  p_account_id := current_user,
  p_requested_partitions := ARRAY['trauma', 'emergency'],
  p_time_mode := 'current_valid',
  p_intent := 'specific_recall'
);
-- Ergebnis: ALLOW oder DENY mit Grund
```

### Stage 2: Expansion (Kandidaten-Suche)
- **Wer:** Retrieval Planner
- **Was:** Suche in Vector, Graph, FTS, Temporal
- **Prüfung:**
  - Jeder Kandidat hat `security_labels` kompatibel mit User-Role?
  - `partition_membership` überlappt mit erlaubten Partitionen?
  - `valid_time` aktuell (falls `time_mode = current_valid`)?

```sql
-- Pseudocode: Expansion-AuthZ (in jeder Index-Abfrage)
SELECT * FROM malu$embedding e
WHERE e.embedding_vector <-> query_vector < 0.3
  AND e.partition_membership && allowed_partitions(current_user)
  AND e.security_labels->>'visibility' IN (
      SELECT visibility FROM user_visibility_grants WHERE role = current_user
  )
  AND e.valid_time @> NOW();  -- current_valid
```

### Stage 3: Assembly (Ergebnis-Zusammenstellung)
- **Wer:** Retrieval Assembly Engine
- **Was:** Zusammenstellung des finalen Response
- **Prüfung:**
  - Redaktion: Patienten-Identifikation in anonymisierten Queries maskieren
  - Provenance: Jeder Faktum hat sichtbaren `derivation_ledger_id`
  - Legal Hold: Gesperrte Daten werden durch `[REDACTED - Legal Hold]` ersetzt

---

## 3. Tenant-Struktur & RLS

### 3.1 Schemas & Roles

```sql
-- Fachabteilungen als Tenants
CREATE SCHEMA notaufnahme AUTHORIZATION klinik_notaufnahme;
CREATE SCHEMA radiologie AUTHORIZATION klinik_radiologie;
CREATE SCHEMA chirurgie AUTHORIZATION klinik_chirurgie;
CREATE SCHEMA labor AUTHORIZATION klinik_labor;
CREATE SCHEMA op_management AUTHORIZATION klinik_op;
CREATE SCHEMA pflege AUTHORIZATION klinik_pflege;
CREATE SCHEMA qm_forschung AUTHORIZATION klinik_qm;  -- Anonymisierte Daten!

-- Memory Facades aktivieren
SELECT * FROM maludb_core.enable_memory_schema('notaufnahme');
SELECT * FROM maludb_core.enable_memory_schema('radiologie');
-- ... etc

-- search_path setzen (wichtig!)
ALTER ROLE klinik_notaufnahme SET search_path TO notaufnahme, maludb_core, public;
```

### 3.2 Row-Level Security (RLS) auf Basis-Tabellen

```sql
-- RLS auf malu$source_package
ALTER TABLE malu$source_package ENABLE ROW LEVEL SECURITY;

CREATE POLICY tenant_isolation ON malu$source_package
  USING (owner_schema = current_user);

-- Cross-Tenant-Grants (explizit!)
-- Notaufnahme darf Radiologie-Befunde sehen (für Trauma-Team)
INSERT INTO malu$object_grant (
  from_schema, to_schema, object_type, object_id,
  grant_type, granted_by, granted_at
) VALUES (
  'radiologie', 'notaufnahme', 'source_package', NULL,  -- NULL = alle
  'read', 'klinik_admin', NOW()
);
```

### 3.3 Role-Hierarchie

```
klinik_admin (maludb_memory_admin)
  ├── klinik_notaufnahme (maludb_user)
  │     └── klinik_notaufnahme_read (maludb_read)
  ├── klinik_radiologie (maludb_user)
  │     └── klinik_radiologie_read (maludb_read)
  ├── klinik_chirurgie (maludb_user)
  │     └── klinik_chirurgie_read (maludb_read)
  ├── klinik_labor (maludb_user)
  ├── klinik_op (maludb_user)
  ├── klinik_pflege (maludb_user)
  └── klinik_qm (maludb_memory_auditor)  -- Read-only, anonymisiert
```

---

## 4. Datenschutz & DSGVO

### 4.1 Anonymisierung für Forschung (QM)

```sql
-- Anonymisierungs-View (nur für klinik_qm)
CREATE VIEW qm_forschung.anonymized_episodes AS
SELECT
  md5(episode_id::text) AS pseudonym_id,  -- Irreversibel
  date_trunc('year', event_time) AS jahr,   -- Keine exakten Daten
  episode_type,
  -- Keine Patienten-IDs, keine Namen, keine Geburtsdaten
  -- Diagnosen aggregiert (ICD-10-Kapitel statt voller Code)
  left(icd10_code, 3) AS icd10_kapitel,
  -- Keine Einzel-Fallnummern
  -- Keine Arzt-Namen
  -- Keine Zeitstempel (nur Jahres-Quartal)
  date_trunc('quarter', event_time) AS quartal
FROM malu$episode_object
WHERE partition_membership @> ARRAY['forschung']
  AND security_labels->>'anonymized' = 'true';
```

### 4.2 Löschung (DSGVO-Art. 17)

**Wichtig:** MaluDB löscht nicht. Es redaktioniert.

```sql
-- DSGVO-Löschung = Redaktion + Audit
SELECT apply_lifecycle_state(
  p_object_type := 'source_package',
  p_object_id := 12345,
  p_target_state := 'retired',
  p_reason := 'dsgvo_art17_patient_request',
  p_legal_hold := false  -- Nur möglich wenn kein Legal Hold!
);

-- Derivation Ledger zeigt: "Redaktion durch klinik_admin, Grund: DSGVO Art. 17"
-- Source Package bleibt als Tombstone (hash, transaction_time, reason)
-- Verbatim Content wird auf NULL gesetzt (Redaktion)
```

### 4.3 Legal Hold

```sql
-- Gerichtliche Sperre
SELECT legal_hold_apply(
  p_object_type := 'episode_object',
  p_object_id := 67890,
  p_hold_reason := 'strafrechtliche Ermittlung',
  p_hold_authority := 'Staatsanwaltschaft Muenchen',
  p_hold_until := '2028-01-01'
);

-- Legal Hold verhindert:
-- - Löschung (DSGVO-Art. 17 wird abgelehnt)
-- - Retention-Policy-Pruning
-- - Anonymisierung
-- - Änderung von security_labels
```

---

## 5. TLS & Netzwerk-Sicherheit

### 5.1 MC2DB Listener (Port 5329)

```bash
# TLS 1.3 + selbstsigniertes Zertifikat (Development)
# ODER: CA-signiertes Zertifikat (Production)

# /etc/maludb/maludb-mc2dbd.conf
TLS=true
TLS_CERT=/etc/maludb/tls/server.crt
TLS_KEY=/etc/maludb/tls/server.key
BEARER_TOKEN=<openssl rand -base64 48>

# Host-Bindung
HOST=127.0.0.1  # Development (nur localhost)
# HOST=0.0.0.0   # Production (nur mit TLS + Bearer!)
```

### 5.2 NGINX als Reverse Proxy (Production)

```nginx
# /etc/nginx/sites-available/maludb
server {
    listen 443 ssl http2;
    server_name maludb.klinik.local;

    ssl_certificate /etc/ssl/certs/klinik-wildcard.crt;
    ssl_certificate_key /etc/ssl/private/klinik-wildcard.key;
    ssl_protocols TLSv1.3;
    ssl_ciphers 'TLS_AES_256_GCM_SHA384:TLS_CHACHA20_POLY1305_SHA256';

    location / {
        proxy_pass https://127.0.0.1:5329;
        proxy_http_version 1.1;
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header Authorization $http_authorization;
    }
}
```

### 5.3 Firewall (ufw)

```bash
# PostgreSQL (nur intern)
sudo ufw allow from 192.168.100.0/24 to any port 5432 proto tcp

# MC2DB (nur intern + VPN)
sudo ufw allow from 192.168.100.0/24 to any port 5329 proto tcp
sudo ufw allow from 10.8.0.0/24 to any port 5329 proto tcp  # VPN

# Alles andere blockieren
sudo ufw default deny incoming
sudo ufw default allow outgoing
```

---

## 6. Audit & Compliance

### 6.1 pgaudit

```sql
-- pgaudit muss in shared_preload_libraries sein
SHOW shared_preload_libraries;
-- Soll enthalten: pgaudit

-- Konfiguration
ALTER SYSTEM SET pgaudit.log = 'read, write, ddl, role, function';
ALTER SYSTEM SET pgaudit.log_catalog = off;  -- Reduziere Noise
ALTER SYSTEM SET pgaudit.log_parameter = on;  -- Logge Parameter

-- Audit-Query: Wer hat wann was gelesen?
SELECT 
  session_user_name,
  action,
  object_type,
  object_name,
  query,
  parameter,
  audit_time
FROM pgaudit.log
WHERE object_name LIKE 'malu$%'
  AND audit_time > NOW() - INTERVAL '7 days'
ORDER BY audit_time DESC;
```

### 6.2 MaluDB-eigenes Audit (malu$audit_event)

```sql
-- Governance-Aktionen (nicht nur SQL!)
SELECT 
  occurred_at,
  owner_schema,
  target_object_id,
  event_kind,
  event_jsonb
FROM malu$audit_event
WHERE event_kind IN ('correct_fact', 'promote_claim', 'supersede_fact', 'legal_hold_apply')
  AND occurred_at > NOW() - INTERVAL '30 days'
ORDER BY occurred_at DESC;
```

### 6.3 Derivation Ledger (Provenance-Audit)

```sql
-- Nachvollziehbarkeit: Wer hat den Befund extrahiert?
SELECT 
  dl.derivation_agent,
  dl.derivation_agent_version,
  dl.input_hash,
  dl.output_hash,
  dl.transaction_time,
  sp.source_system,
  sp.source_reference
FROM malu$derivation_ledger dl
JOIN malu$source_package sp ON dl.source_object_id = sp.source_package_id
WHERE dl.derived_object_type = 'fact'
  AND dl.derived_object_id = 12345
ORDER BY dl.transaction_time;

-- Ergebnis:
-- 1. extraction_worker, qwen-2.5-7b-v1.2, hash_abc, hash_def, 15:46:00
-- 2. human_curator, dr_mueller, NULL, NULL, 15:52:00
-- 3. temporal_supersession_engine, v4.0.0, NULL, NULL, 16:00:00
```

---

## 7. Incident Response

### 7.1 Verdacht auf Datenleck

1. **Sofort:** MC2DB Listener stoppen (`sudo systemctl stop maludb-mc2dbd`)
2. **Audit:** `pgaudit.log` und `malu$audit_event` nach unautorisierten Zugriffen durchsuchen
3. **Isolierung:** Betroffene Tenant-Schema sperren (`REVOKE CONNECT ON SCHEMA ...`)
4. **Beweissicherung:** `pg_dump` der Audit-Tabellen
5. **Meldung:** Datenschutzbeauftragter + ggf. Landesdatenschutzbehörde

### 7.2 Kompromittierter Token

```sql
-- Token sofort revoken
UPDATE malu$token SET revoked_at = NOW(), revoked_reason = 'suspected_compromise'
WHERE token_hash = '...';

-- Alle Sessions dieses Tokens invalidieren
UPDATE malu$session SET lifecycle_state = 'revoked' WHERE token_id = ...;
```

---

*Sicherheit basiert auf: MaluDB requirements.md §5, admin-guide.md §2, §4, §5, security-review.md.*
