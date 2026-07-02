# MaluDB Klinik-Integration — Projektübersicht

**Projekt:** Enterprise Memory Core für Uniklinikum  
**Ziel:** Semantische Integration heterogener klinischer Systeme (KIS, PACS, LIS, OP-Management, Notaufnahme, Wearables) unter einer bitemporalen, provenance-gesicherten Wissensschicht.

**Status:** Phase 8 abgeschlossen — alle Transformer, Extraktoren, MC2DB-Clients und SQL-Funktionen implementiert  
**MaluDB-Version:** v4.0.0+ (Submodule: [GunnarMUC/maludb-core-gm](https://github.com/GunnarMUC/maludb-core-gm))  
**PostgreSQL:** 17 (PGDG)  
**OS:** Ubuntu 24.04 LTS / macOS (Entwicklung)  
**Tests:** 161 Unit-Tests, alle bestehend

---

## Warum dieses Projekt einzigartig ist

### Das Problem: Klinische Datensilos

In deutschen Unikliniken existieren **5–8 unabhängige IT-Systeme** nebeneinander — KIS (Oracle), PACS (PostgreSQL + DICOM), LIS (IBM DB2), OP-Management (MSSQL), Notaufnahme (PostgreSQL), Pathologie (proprietär), Wearables (InfluxDB). Jedes System führt eigene Patienten-IDs, eigene Datenmodelle und eigene Zeitleisten. Im Notfall (Polytrauma) muss ein Arzt **händisch 5 Systeme konsultieren**, um ein vollständiges Bild zu erhalten.

### Was existierende Lösungen nicht leisten

| Anforderung | Herkömmliche Data Warehouse / FHIR-Server | MaluDB Klinik-Integration |
|---|---|---|
| **Atomare Transaktionen** über relationale + Graph + Vektor + Dokument-Modelle | Nein — getrennte Stores | Ja — alles in PostgreSQL 17 + maludb_core |
| **Bitemporale Korrekturen** (Supersession statt Löschen) | Nein — Update/Delete | Ja — valid_time + transaction_time |
| **Automatischer Herkunftsnachweis** jedes Datenpunkts (Derivation Ledger) | Nein | Ja — jede Extraction, Kuratierung, Korrektur |
| **KI-Extraktion + menschliche Kuratierung** im selben Audit-Trail | Nein — getrennte Tools | Ja — Claim → Fact Promotion mit Audit |
| **DSGVO-konforme Redaktion** (Löschung = Redaktion + Tombstone) | Teilweise | Ja — lifecycle_state + legal_hold |
| **Open-Source LLMs** (lokal, keine Cloud-Abhängigkeit) | Meist Cloud-only | Ja — llama.cpp + Qwen-2.5 lokal |
| **3-Stage Authorization** (Planning → Expansion → Assembly) | Nein — meist nur Endpunkt-AuthZ | Ja — jede Abfragestufe wird autorisiert |
| **Read-only** zu operativen Systemen (kein Risiko für KIS/PACS) | Variiert | Ja — niemals Schreibzugriffe auf Fremdsysteme |

### Warum PostgreSQL und nicht MongoDB / Elasticsearch / Neo4j?

PostgreSQL 17 mit den Extensions `maludb_core`, `pgvector`, `pg_trgm`, `btree_gist`, `pg_partman`, `pgaudit` und `pgcrypto` vereint **alle vier Datenmodelle in einer Engine**:

- **Relational** (PostgreSQL nativ) — Patienten, Fälle, Laborwerte
- **Graph** (SVPOR: Subject-Verb-Predicate-Object-Relationship) — Klinische Zusammenhänge
- **Vector** (pgvector HNSW) — Embedding-Suche in Befundtexten
- **Document** (JSONB) — Freitext-Befunde, OP-Protokolle, HL7 FHIR

Eine einzige `SELECT`-Anfrage kann FTS (pg_trgm), Vektor-Ähnlichkeit (pgvector) und Graph-Traversal (SVPOR) kombinieren — mit **Row-Level Security** und **bitemporaler Filterung** in derselben atomaren Transaktion.

### Marktpositionierung

Es gibt kein vergleichbares System, das:

1. **Alle vier Datenmodelle** unter ACID in einer PostgreSQL-Instanz vereint
2. **Bitemporalität + Provenance** auf Datenbankebene erzwingt (nicht als App-Layer)
3. **Open-Source-LLMs lokal** für Extraktion nutzt (keine Cloud, keine Patientendaten-Exfiltration)
4. **Read-only** gegen operative Systeme agiert (zero risk deployment)
5. **96 Quellsystem-Transformationen** in einer einheitlichen Python-Codebasis bereitstellt

---

## Architekturüberblick

```
┌──────────────────────────────────────────────────────────────────────────┐
│                    KLINISCHE PRÄSENTATION                                 │
│  Notarzt-Dashboard  │  Chirurgie-OP-Planung  │  QM/Forschung (anonym.)  │
└──────────────────────────┬───────────────────────────────────────────────┘
                           │  MC2DB JSON-RPC (Port 5329) / REST
┌──────────────────────────▼───────────────────────────────────────────────┐
│                    MaluDB ENTERPRISE MEMORY CORE                          │
│  PostgreSQL 17 + maludb_core + pgvector + pg_trgm + btree_gist + pgaudit │
│                                                                          │
│  SVPOR-Graph  │  Bitemporal Engine  │  Retrieval Planner  │  Embeddings  │
│  (Subj/Verb/  │  (Supersession)     │  (FTS+Vector+Graph) │  (HNSW)      │
│   Obj/Rel)    │                     │                     │              │
└──────────────────────────┬───────────────────────────────────────────────┘
                           │  libpq (nur lesend)
┌──────────────────────────▼───────────────────────────────────────────────┐
│              INGESTION WORKERS (Python 3.10+)                             │
│                                                                          │
│  KIS Transformer    PACS Transformer   LIS Transformer   OP Transformer  │
│  (Oracle/HL7 FHIR)  (PostgreSQL/DICOM)  (DB2/ASTM)       (MSSQL/Text)   │
│                                                                          │
│  Notaufnahme Trans.  Wearables Adapter  Pathologie Trans.                │
│  (PostgreSQL)        (InfluxDB)         (REST API)                       │
│                                                                          │
│  CLAIM EXTRACTORS (LLM-basiert)                                          │
│  PACS Extractor (Radiologie)  │  LIS Extractor (Labor + Trend)          │
└──────────────────────────┬───────────────────────────────────────────────┘
                           │  CDC / Streaming / API-Polling
┌──────────────────────────▼───────────────────────────────────────────────┐
│  KIS (Oracle) │ PACS (PG) │ LIS (DB2) │ OP (MSSQL) │ NA (PG) │ InfluxDB │
└──────────────────────────────────────────────────────────────────────────┘
```

---

## Installation

### Voraussetzungen

| Komponente | Minimum | Empfohlen |
|---|---|---|
| Python | 3.10+ | 3.12 |
| PostgreSQL | 17 (mit maludb_core Extension) | 17 PGDG |
| RAM | 8 GB | 32 GB (für 14B-LLM-Modelle) |
| Disk | 100 GB SSD | 1 TB NVMe |
| GPU | Optional | NVIDIA A100 / RTX 4090 |

### Entwicklungsumgebung (lokal, ohne MaluDB-Server)

```bash
# 1. Repository klonen
git clone https://github.com/GunnarMUC/clinic-DE-maluDB.git
cd clinic-DE-maluDB/maludb-klinik-integration

# 2. Virtual Environment
python3 -m venv .venv
source .venv/bin/activate

# 3. Abhängigkeiten installieren
pip install -e ".[test]"

# 4. Tests ausführen (keine Datenbank nötig — alles gemockt)
PYTHONPATH=src pytest tests/unit/ -v

# Erwartet: 161 passed
```

### Produktivumgebung (mit MaluDB-Server)

Siehe [`docs/setup-guide.md`](setup-guide.md) für die vollständige Bootstrap-Prozedur auf Ubuntu 24.04 mit PostgreSQL 17, maludb_core, llama.cpp und allen Systemd-Services.

```bash
# MaluDB-Core Bootstrap
cd ../
sudo ./scripts/maludb-bootstrap
./scripts/maludb-validate

# Tenant-Schemas anlegen
sudo -u postgres psql -d maludb -f maludb-klinik-integration/configs/maludb/tenant_roles.sql

# RLS + Indexes aktivieren
sudo -u postgres psql -d maludb -f maludb-klinik-integration/src/sql/rls_policies.sql
sudo -u postgres psql -d maludb -f maludb-klinik-integration/src/sql/indexes.sql

# SQL-Funktionen deployen
sudo -u postgres psql -d maludb -f maludb-klinik-integration/src/sql/functions/episode_summary.sql
sudo -u postgres psql -d maludb -f maludb-klinik-integration/src/sql/functions/retrieval_planner.sql
```

### Debezium-Connectors (Produktion)

```bash
# Konfigurationen anpassen (Passwörter ersetzen!) und deployen:
curl -X POST http://kafka-connect.klinik.local:8083/connectors \
  -H "Content-Type: application/json" \
  -d @configs/debezium/kis_oracle_connector.json

# Analog für: pacs_postgres, notaufnahme, lis_db2, op_mssql
```

---

## LLM-Integration

### Strategie: Open-Source, lokal, kein Datenabfluss

Sämtliche LLM-gestützte Extraktion läuft **lokal auf dem Klinik-Server** via `llama.cpp`. Keine Patientendaten verlassen das Kliniknetz. Die Architektur unterstützt:

| Komponente | Modell | Aufgabe | Deployment |
|---|---|---|---|
| **Extraktion** | Qwen-2.5-7B-Instruct (Q4_K_M) | Befundtext → Claims, Freitext-Parsing | llama.cpp (CPU/GPU) |
| **Komplexe Planung** | Qwen-2.5-14B-Instruct (Q4_K_M) | Retrieval-Routenplanung, Multi-Hop-Queries | llama.cpp (GPU empfohlen) |
| **Entwicklung/CI** | Qwen-2.5-0.5B-Instruct | Smoke-Tests | llama.cpp (CPU) |
| **Unit-Tests** | DeterministicMockProvider | Keyword-basierte Deterministik | Kein Modell nötig |

### Verwendete Modelle

```
/var/lib/maludb/models/
├── qwen2.5-0.5b-instruct-q4_k_m.gguf   (ca. 500 MB, 32K Context)
├── qwen2.5-7b-instruct-q4_k_m.gguf     (ca. 4.7 GB, 32K Context)
└── qwen2.5-14b-instruct-q4_k_m.gguf    (ca. 8.5 GB, 32K Context)
```

### Provider-Abstraktion

```python
from llm_gateway.provider import LlamaCppQwenProvider, DeterministicMockProvider

# Produktion: llama.cpp mit lokalem Qwen-Modell
provider = LlamaCppQwenProvider(
    model_alias="qwen-2.5-7b-instruct",
    model_path="/var/lib/maludb/models/qwen2.5-7b-instruct-q4_k_m.gguf",
)

# Test/CI: Deterministischer Mock (kein Modell nötig)
mock_provider = DeterministicMockProvider()

# Extraktion von Claims aus einem Source Package
claims = provider.extract_claims(source_package)
```

### Erweiterung auf andere Open-Source-Modelle

Der `LLMProvider`-Protocol ermöglicht einfachen Austausch:

```python
# Ollama (Mistral, Llama 3, DeepSeek)
class OllamaProvider:
    model_alias = "mistral-7b"
    def extract_claims(self, source_package):
        response = requests.post("http://localhost:11434/api/generate", ...)
        ...

# vLLM (Multi-GPU, production scale)
class VLLMProvider:
    model_alias = "deepseek-v2-7b"
    ...
```

### Prompt-Design für Klinik

Der Extraction-Prompt ist für **deutschsprachige medizinische Terminologie** optimiert:

```
Extrahiere aus dem folgenden klinischen Freitext-Befund alle medizinischen
Aussagen als SVO-Tripel (Subject-Verb-Object).
Gib die Antwort ALS NUR EIN JSON-ARRAY ohne erklärenden Text zurück.

Format:
[{"subject": "Patient_X", "verb": "indicates", "object": "Diagnose_Y",
  "confidence": {"extraction": 0.95}}]
```

Das Confidence-Feld ermöglicht die spätere Priorisierung durch menschliche Kuratoren: Claims mit `confidence < 0.7` werden als `unverified` markiert, Claims mit `confidence >= 0.95` erhalten `auto_verified`.

---

## Projektstruktur

```
maludb-klinik-integration/
├── docs/                              # Alle Planungs- & Design-Dokumente
│   ├── README.md                      # Diese Datei
│   ├── architecture.md                # Systemarchitektur & Datenflüsse
│   ├── data-model.md                  # Klinisches MaluDB-Datenmodell
│   ├── tech-stack.md                  # Technologie-Stack & Lizenzen
│   ├── integration.md                 # Schnittstellen zu Fremdsystemen
│   ├── migration-plan.md              # Phasenplan 0–8
│   ├── security-authz.md              # 3-Stage AuthZ, RLS, DSGVO
│   ├── setup-guide.md                 # Installation auf Ubuntu 24.04
│   └── development-instructions.md    # Coding-Guidelines & VS Code
│
├── src/
│   ├── models/                        # Datenmodelle (dataclasses)
│   │   ├── source_package.py          # SourcePackage mit SHA-256 Hash
│   │   ├── claim.py                   # Claim (unbestätigte Extraktion)
│   │   ├── fact.py                    # Fact (kuratierter Fakt)
│   │   ├── episode.py                 # EpisodeObject (Patientenfall)
│   │   └── retrieval_envelope.py      # Retrieval-Abfragestruktur
│   │
│   ├── ingestion_workers/             # Transformer pro Quellsystem
│   │   ├── base_transformer.py        # ABC BaseTransformer
│   │   ├── notaufnahme_transformer.py # Notaufnahme (PostgreSQL)
│   │   ├── pacs_transformer.py        # PACS (DICOM + PostgreSQL)
│   │   ├── kis_transformer.py         # KIS (Oracle / HL7 FHIR)
│   │   ├── lis_transformer.py         # LIS (IBM DB2 / ASTM)
│   │   ├── op_transformer.py          # OP-Management (MSSQL)
│   │   ├── wearables_adapter.py       # Wearables (InfluxDB)
│   │   ├── pathologie_transformer.py  # Pathologie (REST API)
│   │   └── idempotency.py             # SHA-256 Deduplizierung
│   │
│   ├── claim_extractors/              # LLM-basierte Claim-Extraktion
│   │   ├── base_extractor.py          # ABC BaseClaimExtractor
│   │   ├── pacs_extractor.py          # Radiologie: Regel + LLM-Fallback
│   │   └── lis_extractor.py           # Labor: Abnormal + Trend + Kritisch
│   │
│   ├── llm_gateway/                   # LLM-Provider-Abstraktion
│   │   └── provider.py                # LlamaCppQwenProvider + Mock
│   │
│   ├── mc2db_clients/                 # Dashboard-Clients
│   │   ├── notarzt_dashboard.py       # Notarzt: Traumata, Vitals
│   │   ├── chirurgie_dashboard.py     # Chirurgie: OP-Plan, Skill-Packages
│   │   └── qm_reporting.py            # QM: Anonymisierte Aggregate, OMOP
│   │
│   └── sql/                           # PostgreSQL-Funktionen & Policies
│       ├── functions/
│       │   ├── episode_summary.sql     # Patientenfall-Zusammenfassung
│       │   └── retrieval_planner.sql   # Hybride Suche (FTS+Temporal)
│       ├── rls_policies.sql           # Row-Level Security (Mandantenfähig)
│       └── indexes.sql                # Performance-Indizes (HNSW, GIN)
│
├── tests/
│   ├── unit/                          # 161 Unit-Tests
│   │   ├── test_source_package.py     # Hash, Deduplizierung, Serialisierung
│   │   ├── test_notaufnahme_transformer.py
│   │   ├── test_pacs_transformer.py
│   │   ├── test_kis_transformer.py
│   │   ├── test_lis_transformer.py
│   │   ├── test_op_transformer.py
│   │   ├── test_wearables_adapter.py
│   │   ├── test_pathologie_transformer.py
│   │   ├── test_pacs_extractor.py
│   │   ├── test_lis_extractor.py
│   │   ├── test_llm_provider.py
│   │   ├── test_idempotency.py
│   │   └── test_mc2db_clients.py
│   └── fixtures/                      # Synthetische Testdaten
│       ├── sample_triage.json         # Polytrauma M20260702001
│       ├── sample_pacs_befund.json    # CT Thorax/Abdomen
│       └── sample_laborwert.json      # Haemoglobin abnormal
│
├── configs/
│   ├── debezium/                      # CDC-Connector-Konfigurationen
│   │   ├── kis_oracle_connector.json
│   │   ├── pacs_postgres_connector.json
│   │   ├── notaufnahme_connector.json
│   │   ├── lis_db2_connector.json
│   │   └── op_mssql_connector.json
│   ├── maludb/
│   │   └── tenant_roles.sql           # 8 Fachabteilungen + Grants
│   └── nginx/
│       └── maludb_reverse_proxy.conf  # TLS 1.3 + Rate Limiting
│
├── pyproject.toml                     # Build + Dependencies + Test-Konfig
└── .gitignore
```

---

## Schnellstart: Erste Ingestion

```python
import asyncio
from models.source_package import SourcePackage
from ingestion_workers import NotaufnahmeTransformer, IdempotencyChecker
from ingestion_workers.idempotency import InMemoryIdempotencyStore

# 1. Rohdaten aus Quelle (z.B. Debezium CDC)
raw_triage = {
    "fall_nr": "M20260702001",
    "triage_time": "2026-07-02T15:25:00+02:00",
    "triage_level": "red",
    "chief_complaint": "Polytrauma Motorrad",
    "bp": "90/60", "hr": 120, "spo2": 88, "rr": 24,
    "suspected_diagnoses": ["Verdacht_Milzruptur", "Verdacht_Beckenringfraktur"],
}

# 2. Transformieren → SourcePackage
transformer = NotaufnahmeTransformer()
package = transformer.transform(raw_triage)

# 3. Auf Duplikate prüfen
store = InMemoryIdempotencyStore()
checker = IdempotencyChecker(store)
is_dup = asyncio.run(checker.check_and_mark(package))

# 4. In MaluDB schreiben (via MaluDBClient)
# client.register_source_package(...)

# 5. Claims extrahieren (LLM oder regelbasiert)
from llm_gateway.provider import DeterministicMockProvider
provider = DeterministicMockProvider()
claims = provider.extract_claims(package)

print(f"Package hash: {package.content_hash.hex()}")
print(f"Duplicate: {is_dup}")
print(f"Claims: {len(claims)}")
for c in claims:
    print(f"  {c.subject} {c.verb} {c.object_value} (conf={c.aggregate_confidence:.2f})")
```

---

## Kontext: Der Polytrauma-Fall

**Szenario:** 15:23 Uhr, Motorradunfall. Bewusstlose Patientin, keine Ausweispapiere. 5 operative Systeme mit unterschiedlichen Patienten-IDs. Der behandelnde Notarzt muss innerhalb von **10 Minuten** entscheiden: Not-OP oder konservativ?

**MaluDB-Datenfluss:**

```
15:23  KIS: Anonyme Fall-Anlage "M20260702001"
15:25  Notaufnahme: Triage "red", Verdacht Milzruptur + Beckenringfraktur
15:30  PACS: CT Thorax/Abdomen — Milzruptur bestätigt
15:46  Radiologe: Befund bestätigt → Claim promoted zu Fact
16:00  Radiologe: Korrektur! Keine Milzruptur, sondern subkapsuläres Hämatom
       → Temporal Supersession: alter Fact geschlossen, neuer Claim angelegt
16:01  Active Memory Pool "Trauma_Bay_3" aktualisiert via SSE
16:01  Chirurgie-Dashboard zeigt automatisch die korrigierte Diagnose
```

**Ohne MaluDB:** Der Chirurg operiert aufgrund des initialen (falschen) CT-Befunds eine nicht existierende Milzruptur.

**Mit MaluDB:** Der Chirurg sieht die supersedierte Diagnose in Echtzeit und behandelt das Hämatom konservativ. Der ursprüngliche Befund ist nicht gelöscht — er ist im Derivation Ledger dokumentiert als _"Korrektur durch dr_mueller, 16:00:00, Grund: radiologist_correction"_.

---

## Lizenz & Compliance

Dieses Projekt (`maludb-klinik-integration`) ist unter der **Apache License 2.0** lizenziert.

### Lizenz-Matrix

| Komponente | Lizenz | Verwendung |
|---|---|---|
| `maludb-klinik-integration/src/` (dieser Code) | **Apache 2.0** | Ingestion-Worker, Extraktoren, Dashboards |
| `maludb-klinik-integration/tests/` | **Apache 2.0** | Unit-Tests und Fixtures |
| `maludb-klinik-integration/configs/` | **Apache 2.0** | Debezium, NGINX, Tenant-Konfiguration |
| `maludb-core/` (Git-Submodule) | PostgreSQL License | MaluDB Core Extension |
| llama.cpp (in maludb-core) | MIT License | Lokale LLM-Inference |
| Qwen-2.5 Modelle | Qwen License | Befund-Text-Extraktion |
| psycopg 3.x | LGPL 3.0 | PostgreSQL-Client |
| pgvector, pg_trgm, pg_partman, pgaudit | PostgreSQL License | DB-Extensions |

**Wichtig:** Das `maludb-core/`-Submodul ([GunnarMUC/maludb-core-gm](https://github.com/GunnarMUC/maludb-core-gm)) ist ein Fork des ursprünglichen [edwardhonour/maludb-core](https://github.com/edwardhonour/maludb-core) und behält dessen ursprüngliche PostgreSQL-Lizenz. Der Integrationscode in diesem Repository ist eigenständig unter Apache 2.0 lizenziert und greift via libpq/psycopg auf die MaluDB-Core-Extension zu.

**Verbotene Dependencies:** Keine AGPL (TimescaleDB TSL, Citus, ParadeDB), keine GPL. Vollständige Liste siehe [`tech-stack.md`](tech-stack.md) §8.

### Copyright

```
Copyright 2026 Gunnar Mueller

Licensed under the Apache License, Version 2.0.
See LICENSE file in the project root for the full license text.
```

---

## Git & Mitwirkung

### Repository

```bash
# Klonen inkl. Submodul
git clone --recurse-submodules https://github.com/GunnarMUC/clinic-DE-maluDB.git

# Submodul aktualisieren
git submodule update --init --recursive
```

### Branch-Strategie

```
main
  ├── phase-1/notaufnahme-ingestion
  ├── phase-2/pacs-integration
  ├── phase-3-4/kis-lis
  ├── phase-5-7/op-wearables-pathologie
  └── phase-8/retrieval-dashboards
```

### Commit-Konventionen

Commits folgen [Conventional Commits](https://www.conventionalcommits.org/) mit **DCO-Sign-off**:

```bash
git commit -s -m "feat(ingestion): add PACS DICOM metadata transformer

- Extracts Study UID, Series UID, Modality from WADO-RS
- Generates SourcePackage with SHA-256 content deduplication

Signed-off-by: Name <email@klinik.local>"
```

### Pull-Request-Checkliste

- [ ] `pytest tests/unit/ -v` besteht (161 Tests)
- [ ] Keine AGPL/GPL Dependencies hinzugefügt
- [ ] DCO-Sign-off vorhanden
- [ ] Dokumentation aktualisiert (docs/*.md)

Siehe [`docs/development-instructions.md`](development-instructions.md) für vollständige Guidelines:
- VS Code Setup & Extensions
- Coding-Guidelines (Python, C, SQL)
- Test-Strategie (Unit, Integration, Performance)
- Acceptance Criteria pro Phase

---

*Dokumente basieren auf MaluDB-Core v4.0.0, PostgreSQL 17, Designing Data-Intensive Applications (Kleppmann).*
