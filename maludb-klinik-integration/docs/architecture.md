# Systemarchitektur: MaluDB als Enterprise Memory Core im Klinikum

## 1. Design-Prinzipien (Boar Book / DDIA-konform)

1. **ACID über heterogene Modelle:** Relational + Graph + Vector + Document in einer atomaren Transaktion.
2. **Provenance ist Pflicht:** Jedes Faktum hat eine Herkunft (Derivation Ledger).
3. **Bitemporalität:** event_time, valid_time, transaction_time, verification_time, stale_after.
4. **Supersession statt Überschreiben:** Korrekturen schließen Zeitfenster, sie löschen nicht.
5. **3-Stage AuthZ:** Planning → Expansion → Assembly. Niemals nur am Ende.
6. **Nodes sind nie autoritativ:** Lokale Systeme (KIS, PACS) submiten Proposals; MaluDB applied unter Governance.

---

## 2. High-Level-Architektur

```
┌──────────────────────────────────────────────────────────────────────┐
│                        KLINISCHE PRESENTATION LAYER                  │
│  ┌──────────────┐  ┌──────────────┐  ┌──────────────────────────┐  │
│  │  Notarzt-    │  │  Chirurgie-  │  │  Qualitätsmanagement /   │  │
│  │  Dashboard   │  │  OP-Planung  │  │  Forschung (anonymisiert)│  │
│  │  (MC2DB/REST)│  │  (MC2DB/REST)│  │  (REST/CLI)              │  │
│  └──────┬───────┘  └──────┬───────┘  └────────────┬─────────────┘  │
└─────────┼─────────────────┼──────────────────────┼────────────────┘
          │                 │                      │
          └─────────────────┼──────────────────────┘
                            │
┌───────────────────────────▼──────────────────────────────────────────┐
│                    MaluDB ENTERPRISE MEMORY CORE                       │
│  ┌────────────────────────────────────────────────────────────────┐  │
│  │  PostgreSQL 17 + maludb_core Extension (C + PL/pgSQL)        │  │
│  │  ┌────────────┐ ┌────────────┐ ┌────────────┐ ┌────────────┐  │  │
│  │  │  Episode   │ │  Source    │ │ Derivation │ │  SVPOR     │  │  │
│  │  │  Objects   │ │  Packages  │ │  Ledger    │ │  Graph     │  │  │
│  │  │  (bitemp.) │ │  (verbatim)│ │ (provenance│ │(Subj/Verb/│  │  │
│  │  │            │ │            │ │   audit)   │ │  Obj/Rel)  │  │  │
│  │  └────────────┘ └────────────┘ └────────────┘ └────────────┘  │  │
│  │  ┌────────────┐ ┌────────────┐ ┌────────────┐ ┌────────────┐  │  │
│  │  │  Temporal  │ │  Retrieval │ │  Active    │ │  Workflow  │  │  │
│  │  │  Super-    │ │  Planner   │ │  Memory    │ │  Extraction│  │  │
│  │  │  session   │ │(Hybrid:    │ │  Pools     │ │  Engine    │  │  │
│  │  │  Engine    │ │ Vector+FTS+│ │            │ │            │  │  │
│  │  │            │ │ Graph+Temp)│ │            │ │            │  │  │
│  │  └────────────┘ └────────────┘ └────────────┘ └────────────┘  │  │
│  └────────────────────────────────────────────────────────────────┘  │
│  ┌────────────────────────────────────────────────────────────────┐  │
│  │  MC2DB Listener (Port 5329)  │  REST Gateway (V3)  │  CLI      │  │
│  │  MCP-compatible              │  OpenAPI             │  maludb   │  │
│  └────────────────────────────────────────────────────────────────┘  │
└──────────────────────────────────────────────────────────────────────┘
          │
          │  CDC / Streaming / FDW / API-Polling
          │  (NUR LESEND, nie schreibend in Fremdsysteme)
┌─────────▼────────────────────────────────────────────────────────────┐
│                     OPERATIVE SYSTEME (Source of Record)             │
│  ┌──────────┐  ┌──────────┐  ┌──────────┐  ┌──────────┐  ┌────────┐ │
│  │ KIS      │  │ PACS     │  │ LIS      │  │ OP-Mgmt  │  │ Not-   │ │
│  │ (Oracle) │  │(PostgreSQL│  │ (DB2)    │  │ (MSSQL)  │  │ aufnahme│ │
│  │ HL7 FHIR │  │ DICOM    │  │ ASTM     │  │ Freitext │  │ (PG)   │ │
│  └──────────┘  └──────────┘  └──────────┘  └──────────┘  └────────┘ │
│  ┌──────────┐  ┌──────────┐                                          │
│  │ Wearables│  │ Pathologie│                                          │
│  │(InfluxDB)│  │ (proprietär)                                        │
│  └──────────┘  └──────────┘                                          │
└──────────────────────────────────────────────────────────────────────┘
```

---

## 3. Komponenten-Detail

### 3.1 Enterprise Memory Core (PostgreSQL 17)
- **maludb_core Extension:** C-Extension (PGXS) mit bitemporalen Typen, SVPOR-Funktionen, Retrieval-Planner-Hooks.
- **pgvector:** HNSW/IVFFlat für Embedding-Suche innerhalb autorisierter Partitionen.
- **pg_trgm + tsvector:** FTS für Freitext-Befunde.
- **pg_partman:** Partitionierung nach Zeit (bitemporale Windows) und Fachabteilung.
- **pgaudit:** Compliance-Grade Audit-Trail.

### 3.2 MC2DB Listener (Port 5329)
- MCP-compatible JSON-RPC über HTTPS.
- Exposed Tools: `maludb.sessions.create`, `maludb.prompts.render`, `maludb.models.submit`, `maludb.retrieval.search`, `maludb.episodes.get`.
- AuthZ: Bearer Token (V3-AUTH-01) + 3-Stage AuthZ im Retrieval.
- **Wichtig:** Schreibt niemals direkt in KIS/PACS. Liest nur aus MaluDB, schreibt nur in MaluDB.

### 3.3 Model Gateway (maludb_modeld)
- Lokal: llama.cpp (Qwen-2.5-7B-Instruct für Extraktion, 14B für komplexe Retrieval-Planung).
- Cloud: Adapter für OpenAI/Anthropic/Mistral (nur für nicht-kritische Forschungs-Queries).
- Prompt Templates versioniert in PostgreSQL.
- Session Context mit Token-Budget und Context-Window-Policy.

### 3.4 Source Ingestion Service (externe Worker)
- **Nicht** in PostgreSQL-Backend-Prozessen (keine `malloc`, keine Netzwerk-Calls im Backend).
- Separate Python/Go-Worker-Prozesse, die via libpq in MaluDB schreiben.
- Idempotenz-Keys verhindern doppelte Ingestion bei Retry.

### 3.5 Active Memory Pool Manager
- WebSocket/SSE für Echtzeit-Updates im Trauma-Bay.
- Scoped Working Sets: Nur Notaufnahme-Daten für Notaufnahme-Pool, nur Chirurgie-Daten für OP-Pool.
- Promotion Path: Observation → Claim → Fact → Episode Object.

---

## 4. Datenflüsse (Extremfall: Polytrauma)

```
15:23  Rettungsdienst meldet Polytrauma
       ↓
       KIS (Oracle): Anonyme Fall-Anlage "M-2026-07-02-001"
       ↓ (CDC / Debezium)
       MaluDB Source Ingestion Worker
       ↓
       Source Package: src_kis_fall_m20260702001
       ↓
       Claim: Patient_unknown_identity, Trauma_mechanism_motorcycle
       ↓
15:25  Notaufnahme-System (PostgreSQL): Triage-Dokumentation
       ↓ (pglogical / Debezium)
       Source Package: src_notaufnahme_triage_001
       ↓
       Claims: Verdacht_Milzruptur, Verdacht_Beckenringfraktur, Verdacht_Thoraxprellung
       ↓
15:30  PACS: CT Thorax/Abdomen
       ↓ (DICOM WADO-RS + Befund-DB CDC)
       Source Package: src_pacs_ct_thorax_042
       ↓
       Extraction Worker (Qwen-2.5-7B) parsed Befundtext
       ↓
       Claim: Milzruptur (confidence: extraction=0.92, source=0.88)
       ↓
15:46  Radiologe bestätigt Befund in PACS-Frontend
       ↓ (manueller Kurator-Workflow via MaluDB-UI)
       Claim → Fact: Milzruptur (confidence: verification=1.0, human=1.0)
       ↓
       Temporal Supersession Engine: valid_time_start=15:46, transaction_time=15:46:12
       ↓
15:52  Oberarzt bestätigt in MaluDB-Kurator-UI
       Fact: Milzruptur (verification_time=15:52:00)
       ↓
16:00  Radiologe korrigiert: "Keine Milzruptur, subkapsuläres Hämatom"
       ↓
       Neuer Source Package: src_pacs_ct_korrektur_001
       ↓
       Temporal Supersession:
         - Alte Fact_Milzruptur: valid_time_end=16:00, supersession_edge → neue Claim
         - Neue Claim: Subkapsuläres_Hämatom
       ↓
       Active Memory Pool "Trauma_Bay_3" aktualisiert via SSE
       ↓
       Chirurgie-Dashboard zeigt ab 16:01 automatisch korrigierte Diagnose
```

---

## 5. Resilienz & Ausfallkonzept (DR, nicht HA)

| Ebene | Strategie | Verantwortlich |
|-------|-----------|----------------|
| **PostgreSQL-Backup** | `pg_basebackup` + WAL-Streaming (nightly) + `pg_dump -Fc` (hourly logical) | Operator / Klinik-IT |
| **PITR** | WAL-Archivierung auf S3-kompatiblen Storage | Operator |
| **Source Archive** | Immutable Hash-Verified Objects (lokal + S3) | MaluDB Verbatim Archive Service |
| **Replica (Lesen)** | PostgreSQL Streaming Replica für Reporting/Forschung | Operator (V3-REPL-01) |
| **HA/Failover** | **Out-of-Scope für MaluDB.** Operator nutzt Patroni + etcd + HAProxy. | Klinik-IT |
| **Extension-Upgrade** | Versioned `ALTER EXTENSION UPDATE` + `enable_memory_schema` Refresh | MaluDB-Operator |

**Wichtig:** MaluDB ist kein Active-Active-Cluster. Für OP-Echtzeit-Notfälle muss die Klinik-IT Patroni oder pg_auto_failover unterhalb von MaluDB betreiben.

---

## 6. Skalierungsgrenzen (V4-Stand)

| Metrik | Ziel | Realität |
|--------|------|----------|
| Single-Subject Scoped Search (10^7 Memories) | p95 < 200ms | HNSW + Partitionierung |
| Active Memory Pool Load (5.000 Objekte) | p95 < 1s | Materialized + RLS-Filter |
| Episode Replay (current_valid) | p95 < 500ms | Recursive CTE + Index |
| Workflow Extraction | Batch | Asynchron via V3-Queue |
| CT-Befund-Embedding (1 Dokument) | < 5s | Qwen-2.5-7B lokal CPU |

---

*Architektur basiert auf: MaluDB requirements.md §6, DDIA (Kleppmann) Kapitel 1-11.*
