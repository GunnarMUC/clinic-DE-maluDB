# Development Instructions: MaluDB Klinik-Integration

## 1. VS Code Setup

### 1.1 Extensions

```json
// .vscode/extensions.json
{
  "recommendations": [
    "ms-vscode.cpptools",
    "ms-python.python",
    "ms-python.vscode-pylance",
    "ckolkman.vscode-postgres",
    "bradymholt.pgformatter",
    "redhat.vscode-yaml",
    "ms-vscode-remote.remote-ssh",
    "github.copilot",
    "eamodio.gitlens"
  ]
}
```

### 1.2 Workspace-Settings

```json
// .vscode/settings.json
{
  "editor.formatOnSave": true,
  "editor.rulers": [80, 120],
  "files.insertFinalNewline": true,
  "files.trimTrailingWhitespace": true,
  "[c]": {
    "editor.tabSize": 4,
    "editor.insertSpaces": false,
    "editor.formatOnSave": false
  },
  "[python]": {
    "editor.tabSize": 4,
    "editor.insertSpaces": true,
    "editor.formatOnSave": true,
    "editor.defaultFormatter": "ms-python.black-formatter"
  },
  "[sql]": {
    "editor.tabSize": 2,
    "editor.insertSpaces": true,
    "editor.formatOnSave": true,
    "editor.defaultFormatter": "bradymholt.pgformatter"
  },
  "python.analysis.typeCheckingMode": "strict",
  "python.linting.enabled": true,
  "python.linting.pylintEnabled": true,
  "python.linting.mypyEnabled": true
}
```

### 1.3 Remote-SSH auf MaluDB-Server

```json
// .vscode/ssh-config
Host maludb-klinik-dev
  HostName 192.168.100.163
  User dev-user
  ForwardAgent yes
  RemoteCommand /bin/bash
```

---

## 2. Projektstruktur

```
maludb-klinik-integration/
├── .vscode/
│   ├── extensions.json
│   ├── settings.json
│   └── launch.json
├── docs/
│   ├── README.md
│   ├── architecture.md
│   ├── data-model.md
│   ├── tech-stack.md
│   ├── integration.md
│   ├── migration-plan.md
│   ├── security-authz.md
│   └── setup-guide.md
├── src/
│   ├── ingestion_workers/
│   │   ├── __init__.py
│   │   ├── base_transformer.py
│   │   ├── kis_transformer.py
│   │   ├── pacs_transformer.py
│   │   ├── notaufnahme_transformer.py
│   │   ├── lis_transformer.py
│   │   ├── op_transformer.py
│   │   ├── wearables_adapter.py
│   │   ├── pathologie_transformer.py
│   │   └── idempotency.py
│   ├── claim_extractors/
│   │   ├── __init__.py
│   │   ├── base_extractor.py
│   │   ├── pacs_extractor.py
│   │   ├── notaufnahme_extractor.py
│   │   └── lis_extractor.py
│   ├── mc2db_clients/
│   │   ├── notarzt_dashboard.py
│   │   ├── chirurgie_dashboard.py
│   │   └── qm_reporting.py
│   ├── models/
│   │   ├── source_package.py
│   │   ├── claim.py
│   │   ├── fact.py
│   │   ├── episode.py
│   │   └── retrieval_envelope.py
│   └── sql/
│       ├── tenant_schemas.sql
│       ├── rls_policies.sql
│       ├── indexes.sql
│       └── functions/
│           ├── episode_summary.sql
│           └── retrieval_planner.sql
├── tests/
│   ├── unit/
│   │   ├── test_transformers.py
│   │   ├── test_idempotency.py
│   │   └── test_claim_extractors.py
│   ├── integration/
│   │   ├── test_debezium_connectors.py
│   │   ├── test_maludb_ingestion.py
│   │   └── test_retrieval.py
│   └── fixtures/
│       ├── sample_triage.json
│       ├── sample_pacs_befund.json
│       └── sample_laborwert.json
├── configs/
│   ├── debezium/
│   │   ├── kis_oracle_connector.json
│   │   ├── pacs_postgres_connector.json
│   │   ├── notaufnahme_connector.json
│   │   ├── lis_db2_connector.json
│   │   └── op_mssql_connector.json
│   ├── maludb/
│   │   └── tenant_roles.sql
│   └── nginx/
│       └── maludb_reverse_proxy.conf
├── scripts/
│   ├── bootstrap_klinik.sh
│   ├── validate_klinik.sh
│   └── deploy_workers.sh
├── requirements.txt
├── pyproject.toml
├── Makefile
└── .gitignore
```

---

## 3. Coding Guidelines

### 3.1 Python (Ingestion-Worker)

```python
# src/ingestion_workers/base_transformer.py
from abc import ABC, abstractmethod
from typing import Dict, Any, List
from pydantic import BaseModel, Field
import hashlib
import json
from datetime import datetime

class SourcePackage(BaseModel):
    source_system: str = Field(..., regex=r"^[a-z_]+$")
    source_type: str = Field(..., regex=r"^[a-z_]+$")
    source_time: datetime
    capture_time: datetime = Field(default_factory=datetime.utcnow)
    content_bytes: bytes
    content_hash: bytes = Field(default=None)
    retention_class: str = Field(default="clinical_30y")
    legal_hold: bool = Field(default=False)
    security_labels: Dict[str, str] = Field(default_factory=dict)
    partition_membership: List[str] = Field(default_factory=list)
    source_reference: Dict[str, Any] = Field(default_factory=dict)
    
    def compute_hash(self) -> bytes:
        normalized = json.dumps(
            json.loads(self.content_bytes.decode()),
            sort_keys=True,
            separators=(',', ':')
        )
        return hashlib.sha256(normalized.encode()).digest()
    
    def model_post_init(self, __context):
        if self.content_hash is None:
            self.content_hash = self.compute_hash()

class BaseTransformer(ABC):
    @abstractmethod
    def transform(self, raw_row: Dict[str, Any]) -> SourcePackage:
        pass
    
    @abstractmethod
    def get_source_system(self) -> str:
        pass
```

### 3.2 C (PostgreSQL-Extension)

```c
// src/c/maludb_klinik_extensions.c
/* Regeln:
 * 1. Kein malloc/free in Backend! Nutze palloc/pfree.
 * 2. Keine Netzwerk-Calls im Backend! Externe Worker machen das.
 * 3. Keine mutable global state! PostgreSQL Shared Memory.
 * 4. PG_FUNCTION_INFO_V1 fuer jede Funktion.
 * 5. SPI fuer SQL-Calls im C-Code.
 */
#include "postgres.h"
#include "fmgr.h"
#include "executor/spi.h"
#include "utils/builtins.h"

PG_MODULE_MAGIC;

PG_FUNCTION_INFO_V1(maludb_klinik_episode_summary);

Datum maludb_klinik_episode_summary(PG_FUNCTION_ARGS) {
    text *fall_nr = PG_GETARG_TEXT_PP(0);
    SPI_connect();
    char *query = "SELECT * FROM maludb_episode_summary($1)";
    SPI_execute_with_args(
        query, 1, (Oid[]){ TEXTOID },
        (Datum[]){ PointerGetDatum(fall_nr) },
        (char[]){ ' ' }, true, 0
    );
    SPI_finish();
    PG_RETURN_NULL();
}
```

### 3.3 SQL (PL/pgSQL)

```sql
-- src/sql/functions/episode_summary.sql
/* Regeln:
 * 1. SECURITY DEFINER nur wenn unbedingt noetig!
 * 2. search_path explizit setzen!
 * 3. Keine unqualifizierten Tabellennamen!
 * 4. RLS wird automatisch angewendet (wenn auf Tabelle aktiviert).
 */

CREATE OR REPLACE FUNCTION maludb_klinik_episode_summary(
    p_fall_nr TEXT,
    p_time_mode TEXT DEFAULT 'current_valid',
    p_detail_depth INT DEFAULT 1
)
RETURNS TABLE (
    episode_id BIGINT,
    episode_name TEXT,
    event_time TIMESTAMPTZ,
    facts JSONB,
    sources JSONB,
    confidence NUMERIC
)
LANGUAGE plpgsql
STABLE
SECURITY INVOKER
SET search_path TO maludb_core, public
AS $$
BEGIN
    IF NOT EXISTS (
        SELECT 1 FROM malu$object_grant
        WHERE to_schema = current_user
          AND (object_id IS NULL OR object_id = p_fall_nr)
    ) THEN
        RAISE EXCEPTION 'Unauthorized: User % cannot access episode %', current_user, p_fall_nr;
    END IF;
    
    RETURN QUERY
    SELECT 
        eo.episode_id,
        eo.episode_name,
        eo.event_time,
        (SELECT jsonb_agg(jsonb_build_object('fact_id', f.fact_id, 'subject', f.subject_id,
            'verb', f.verb_id, 'confidence', f.confidence_jsonb, 'valid_time', f.valid_time_start))
         FROM malu$fact f WHERE f.fact_id = ANY(eo.fact_ids) AND f.valid_time @> NOW()) AS facts,
        (SELECT jsonb_agg(jsonb_build_object('source_id', sp.source_package_id,
            'system', sp.source_system, 'reference', sp.source_reference))
         FROM malu$source_package sp WHERE sp.source_package_id = ANY(eo.source_package_ids)) AS sources,
        (SELECT AVG((f.confidence_jsonb->>'aggregate')::numeric) FROM malu$fact f WHERE f.fact_id = ANY(eo.fact_ids)) AS confidence
    FROM malu$episode_object eo
    WHERE eo.episode_name = 'Polytrauma_' || p_fall_nr
      AND eo.valid_time @> NOW();
END;
$$;
```

---

## 4. Git-Workflow

### 4.1 Branch-Strategie

```
main
  ├── phase-1/notaufnahme-ingestion
  ├── phase-2/pacs-integration
  ├── phase-3/kis-integration
  ├── phase-4/lis-integration
  ├── phase-5/op-workflows
  ├── phase-6/wearables
  ├── phase-7/retrieval-dashboards
  ├── phase-8/forschung-anonymisierung
  ├── fix/debezium-connector-timeout
  ├── fix/rls-policy-performance
  └── spike/vector-index-tuning
```

### 4.2 Commit-Konventionen (DCO erforderlich!)

```bash
git commit -s -m "feat(ingestion): add PACS DICOM metadata transformer

- Extracts Study-UID, Series-UID, Modality from WADO-RS
- Generates SourcePackage with content_hash deduplication
- Adds security_labels for radiology department

Relates to requirements.md §3.15
Signed-off-by: Max Mustermann <max.mustermann@klinik.local>"
```

### 4.3 Pull-Request-Checkliste

- [ ] `pg_regress` Tests passen (`make installcheck`)
- [ ] Python-Unit-Tests passen (`pytest tests/unit/`)
- [ ] Integration-Tests passen (gegen Test-DB)
- [ ] RLS-Policies getestet (kein Cross-Tenant-Leak)
- [ ] Performance-Check: p95 < 200ms fuer 10^6 Vektoren
- [ ] Lizenz-Check: Keine AGPL/GPL Dependencies hinzugefuegt
- [ ] DCO-Sign-off vorhanden
- [ ] Dokumentation aktualisiert (docs/*.md)

---

## 5. Testing

### 5.1 Unit-Tests (Python)

```python
# tests/unit/test_transformers.py
import pytest
from src.ingestion_workers.notaufnahme_transformer import NotaufnahmeTransformer

class TestNotaufnahmeTransformer:
    def test_transform_triage_red(self):
        transformer = NotaufnahmeTransformer()
        raw_row = {
            "fall_nr": "M20260702001",
            "triage_zeit": "2026-07-02T15:25:00+02:00",
            "triage_level": "red",
            "hauptbeschwerde": "Polytrauma Motorrad",
            "blutdruck": "90/60",
            "herzfrequenz": 120,
            "sauerstoffsaettigung": 88,
            "atemfrequenz": 24,
            "verdachtsdiagnosen": "Milzruptur, Beckenringfraktur",
            "anamnese": "Patient bewusstlos, keine Ausweispapiere"
        }
        
        package = transformer.transform(raw_row)
        
        assert package.source_system == "notaufnahme_pg"
        assert package.source_type == "freitext"
        assert package.security_labels["visibility"] == "trauma_team"
        assert "Polytrauma" in package.content_bytes.decode()
        assert package.content_hash is not None
        assert len(package.content_hash) == 32
```

### 5.2 Integration-Tests (PostgreSQL + MaluDB)

```python
# tests/integration/test_maludb_ingestion.py
import pytest
import psycopg2

class TestMaluDBIngestion:
    @pytest.fixture
    def db_conn(self):
        conn = psycopg2.connect(
            host="localhost",
            database="maludb",
            user="klinik_notaufnahme",
            password="..."
        )
        yield conn
        conn.close()
    
    def test_source_package_insert_and_dedup(self, db_conn):
        cur = db_conn.cursor()
        cur.execute("""
            INSERT INTO malu$source_package (
                source_system, source_type, source_time, capture_time,
                content_hash, content_bytes, security_labels, partition_membership
            ) VALUES (
                'test_system', 'test_type', NOW(), NOW(),
                '\\xabc123...', 'test_content'::bytea,
                '{"test": "true"}', ARRAY['test']
            )
            RETURNING source_package_id
        """)
        
        with pytest.raises(psycopg2.IntegrityError):
            cur.execute("""
                INSERT INTO malu$source_package (
                    source_system, source_type, source_time, capture_time,
                    content_hash, content_bytes
                ) VALUES (
                    'test_system', 'test_type', NOW(), NOW(),
                    '\\xabc123...', 'test_content'::bytea
                )
            """)
```

### 5.3 Performance-Tests

```python
# tests/performance/test_retrieval_latency.py
import time
import statistics

class TestRetrievalLatency:
    def test_hnsw_search_p95(self, db_conn):
        latencies = []
        query_vector = [0.0] * 768
        
        for _ in range(100):
            start = time.perf_counter()
            cur = db_conn.cursor()
            cur.execute("""
                SELECT * FROM malu$embedding
                WHERE embedding_vector <-> %s::vector < 0.3
                AND partition_membership && ARRAY['trauma']
                ORDER BY embedding_vector <-> %s::vector
                LIMIT 10
            """, (query_vector, query_vector))
            cur.fetchall()
            latencies.append(time.perf_counter() - start)
        
        p95 = statistics.quantiles(latencies, n=20)[18]
        assert p95 < 0.200
```

---

## 6. Deployment

### 6.1 Worker-Deployment (systemd)

```ini
# /etc/systemd/system/maludb-ingestion-notaufnahme.service
[Unit]
Description=MaluDB Ingestion Worker - Notaufnahme
After=postgresql.service

[Service]
Type=simple
User=maludb_worker
Group=maludb
WorkingDirectory=/opt/maludb-klinik/src/ingestion_workers
Environment=PYTHONPATH=/opt/maludb-klinik/src
Environment=MALUDB_CONNINFO=host=/var/run/postgresql user=maludb_worker dbname=maludb
Environment=NOTAUFNAHME_CONNINFO=host=notaufnahme-pg.klinik.local port=5432 user=debezium dbname=notaufnahme
ExecStart=/opt/maludb-klinik/venv/bin/python -m ingestion_workers.notaufnahme_worker
Restart=always
RestartSec=10

[Install]
WantedBy=multi-user.target
```

### 6.2 Docker (optional, fuer Entwicklung)

```dockerfile
# Dockerfile.dev
FROM ubuntu:24.04

RUN apt-get update && apt-get install -y \
    postgresql-17 postgresql-server-dev-17 \
    postgresql-17-pgvector postgresql-17-pgaudit \
    python3.12 python3.12-venv python3-pip \
    git build-essential cmake

WORKDIR /app
COPY requirements.txt .
RUN python3.12 -m venv venv && \
    . venv/bin/activate && \
    pip install -r requirements.txt

COPY . .
CMD ["./scripts/bootstrap_klinik.sh"]
```

---

## 7. Debugging

### 7.1 PostgreSQL-Logs

```bash
sudo tail -f /var/log/postgresql/postgresql-17-main.log

sudo -u postgres psql -d maludb -c "
SELECT query, mean_exec_time, calls
FROM pg_stat_statements
ORDER BY mean_exec_time DESC
LIMIT 10;
"
```

### 7.2 MC2DB-Logs

```bash
sudo journalctl -u maludb-mc2dbd -f
```

### 7.3 Python-Worker-Logs

```python
# logging.conf
[loggers]
keys=root,ingestion_worker

[logger_ingestion_worker]
level=DEBUG
handlers=console,file
qualname=ingestion_worker
propagate=0

[handler_file]
class=FileHandler
args=('/var/log/maludb/ingestion_worker.log', 'a')
formatter=json

[formatter_json]
format={"timestamp": "%(asctime)s", "level": "%(levelname)s", "logger": "%(name)s", "message": "%(message)s", "source": "%(filename)s:%(lineno)d"}
```

---

## 8. Acceptance Criteria (pro Phase)

### Phase 1 (Notaufnahme)
- [ ] > 10.000 Source Packages ingestet
- [ ] 0 Duplikate (Hash-Check)
- [ ] p95 Ingestion-Latenz < 5s
- [ ] Keine Schreibzugriffe auf Notaufnahme-DB
- [ ] RLS-Test: Radiologe sieht keine Notaufnahme-Daten (ohne Grant)

### Phase 2 (PACS)
- [ ] > 5.000 PACS-Source Packages
- [ ] Episode Objects mit Triage + CT verknuepft
- [ ] Embedding-Generation p95 < 5s pro Befund
- [ ] HNSW-Index p95 < 200ms fuer 10^6 Vektoren

### Phase 3 (KIS)
- [ ] > 50.000 KIS-Source Packages
- [ ] Patienten-Matching-Accuracy > 95% (manuelle Stichprobe)
- [ ] Bitemporale Verknuepfung: KIS-Diagnosen haben valid_time
- [ ] Keine Oracle-Deadlocks, keine KIS-Performance-Degradation

### Phase 4 (LIS)
- [ ] > 100.000 Labor-Source Packages (nur abnormal)
- [ ] > 10.000 Labor-Claims
- [ ] Active Memory Pool mit Echtzeit-Labor-Updates
- [ ] Labor-Alarm erscheint in Active Memory Pool < 60s nach LIS-Eintrag

### Phase 5 (OP-Management)
- [ ] > 2.000 OP-Source Packages
- [ ] > 100 Workflow Traces
- [ ] > 10 Generalized Workflows (Skill Packages)
- [ ] Skill Package "Notfall-Laparotomie" hat MAUT-Confidence > 0.85

### Phase 6 (Wearables)
- [ ] > 10.000 Wearables-Alarm-Source Packages
- [ ] Episode Objects mit Alarm-Chronologie
- [ ] Alarm-Event in MaluDB < 30s nach InfluxDB-Trigger

### Phase 7 (Cross-Domain)
- [ ] Notarzt-Dashboard: Query < 1s
- [ ] Chirurgie-Dashboard: Anonymisierte Vergleichsfaelle mit Provenance
- [ ] QM-Reporting: Aggregat ohne Patienten-Identifikation
- [ ] 100% AuthZ-Coverage (kein Leak in Stichproben)

### Phase 8 (Forschung)
- [ ] Anonymisierte Forschungsdatenbank
- [ ] OMOP-CDM-Export
- [ ] > 10 externe Forschungsprojekte mit Daten

---

*Development Instructions basieren auf: MaluDB requirements.md §6.2, §7, install.md, admin-guide.md.*
