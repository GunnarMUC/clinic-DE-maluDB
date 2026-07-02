# Technologie-Stack & Dependencies

## 1. Core Platform

| Komponente | Version | Lizenz | Zweck |
|-----------|---------|--------|-------|
| **Ubuntu** | 24.04 LTS (Noble) | - | Host-OS (x86_64 + arm64) |
| **PostgreSQL** | 17 (PGDG) | PostgreSQL License | Datenbank-Kern |
| **pgvector** | >= 0.8 | MIT | Vektor-Speicher + HNSW/IVFFlat |
| **pg_trgm** | Built-in | PostgreSQL | Fuzzy-Text-Matching |
| **pg_partman** | >= 5.x | PostgreSQL | Zeit-Partitionierung |
| **pgaudit** | >= 1.7 | PostgreSQL | Compliance-Audit-Trail |
| **btree_gist** | Built-in | PostgreSQL | GIST-Index für Bitemporal-Exclusion |
| **pgcrypto** | Built-in | PostgreSQL | Hashing, Verschlüsselung |

## 2. MaluDB-Eigenentwicklung

| Komponente | Sprache | Build-System | Lizenz |
|-----------|---------|-------------|--------|
| **maludb_core** | C11 | PGXS Makefile | PostgreSQL License |
| **maludb_mc2dbd** | C | PGXS + CMake | PostgreSQL License |
| **maludb_modeld** | Bash + C | Makefile | PostgreSQL License |
| **maludb-pageindexd** | Python 3.12 | pip + setuptools | PostgreSQL License |
| **SDKs** | C / Python / Node.js / PHP | jeweils nativ | PostgreSQL License |

## 3. Model Runtime (Lokal)

| Komponente | Version | Lizenz | Zweck |
|-----------|---------|--------|-------|
| **llama.cpp** | b9165 (pin) | MIT | Lokale Inference (CPU/GPU) |
| **Qwen-2.5-7B-Instruct** | GGUF Q4_K_M | Qwen License (Apache-2.0-ähnlich) | Extraktion, Embedding, Triage |
| **Qwen-2.5-14B-Instruct** | GGUF Q4_K_M | Qwen License | Komplexe Retrieval-Planung |
| **Qwen-2.5-0.5B-Instruct** | GGUF Q4_K_M | Qwen License | Smoke-Tests, Entwicklung |

**GPU (optional):** NVIDIA + CUDA 12.x. CPU-Fallback ist Standard.

## 4. Ingestion & Integration (externe Worker)

| Komponente | Version | Lizenz | Zweck |
|-----------|---------|--------|-------|
| **Python** | 3.12 | PSF | Ingestion-Worker, PageIndex-Builder |
| **psycopg2 / asyncpg** | 3.x | LGPL | PostgreSQL-Client |
| **Debezium** | 2.7 | Apache 2.0 | CDC aus Oracle, MSSQL, PostgreSQL |
| **Kafka Connect** | 3.8 | Apache 2.0 | Streaming-Hub (optional, statt direktem Debezium) |
| **pypdf** | 5.x | BSD-3-Clause | PDF-Parsing für PageIndex (V4) |
| **pydantic** | 2.x | MIT | Schema-Validierung |
| **httpx** | 0.27 | BSD | HTTP-Client für APIs |

## 5. Klinik-Fremdsysteme (Source of Record)

| System | DB-Typ | Protokoll | Connector-Strategie |
|--------|--------|-----------|---------------------|
| **KIS** | Oracle 19c | HL7 FHIR R4 | Debezium CDC + FHIR-API-Polling |
| **PACS** | PostgreSQL + DICOM-Store | DICOM WADO-RS + SQL-CDC | Debezium auf Befund-DB + WADO-RS für Metadaten |
| **LIS** | IBM DB2 | ASTM E1381 / HL7 | Debezium (DB2-Connector) + Message-Queue |
| **OP-Management** | MSSQL 2022 | Freitext + JSON-Checklisten | Debezium CDC + SQL-Query-Polling |
| **Notaufnahme** | PostgreSQL 16 | Freitext + HL7 FHIR | pglogical / Debezium |
| **Wearables** | InfluxDB 2.x | Line Protocol | Telegraf / Custom Adapter |
| **Pathologie** | Proprietär + PostgreSQL | API + SQL | FDW oder REST-Polling |

## 6. Sicherheit & Netzwerk

| Komponente | Zweck |
|-----------|-------|
| **OpenSSL** | TLS 1.3 für MC2DB-Listener |
| **SCRAM-SHA-256** | PostgreSQL-Authentifizierung |
| **JWT** | V3-Token-Modell (V3-AUTH-01) |
| **ufw / iptables** | Host-Firewall (Port 5329, 5432) |
| **NGINX** | Reverse Proxy + TLS-Terminierung (optional, statt nativem TLS) |

## 7. Monitoring & Observability

| Komponente | Zweck |
|-----------|-------|
| **Prometheus** | Metrics-Scraping (MaluDB-Exporter via MC2DB) |
| **Grafana** | Dashboards |
| **OpenTelemetry (OTLP)** | Log-Drains (V3-LOG-01) |
| **pg_stat_statements** | Query-Performance |

## 8. Lizenz-Compliance (Verbotene Dependencies)

**Dürfen NICHT in den Redistributable-Build:**
- TimescaleDB TSL (License-Inkompatibilität)
- Citus (AGPL)
- ParadeDB / pg_search (AGPL)
- temporal_tables (unmaintained)
- pg_embedding (archived)

**Dürfen als Operator-Plugin, nicht als Default:**
- PyMuPDF (AGPL) -> pypdf als Default
- Apache AGE (Apache 2.0) -> nur wenn Cypher benötigt

---

*Stack basiert auf: MaluDB requirements.md §8, install.md §0, §7.*
