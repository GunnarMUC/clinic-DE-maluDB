# MaluDB Klinik-Integration

**Enterprise Memory Core für Uniklinikum — semantische Integration klinischer Systeme unter bitemporaler Provenance-Schicht.**

[![Tests](https://img.shields.io/badge/tests-161%20passed-brightgreen)](maludb-klinik-integration/)
[![Phase](https://img.shields.io/badge/phase-8%2F8%20complete-blue)](maludb-klinik-integration/)
[![License](https://img.shields.io/badge/license-PostgreSQL-blue)](LICENSE)

---

## Auf einen Blick

Dieses Repository enthält den vollständigen Code für die Integration von **MaluDB v4.0.0** als zentralen Enterprise Memory Core in einer deutschen Uniklinik: **8 Transformers für 7 Quellsysteme**, LLM-basierte Claim-Extraktion (lokal, Open-Source), Dashboard-Clients und alle SQL-Funktionen.

| Thema | Link |
|-------|------|
| **Vollständige README** | [maludb-klinik-integration/docs/README.md](maludb-klinik-integration/docs/README.md) |
| **Architektur** | [maludb-klinik-integration/docs/architecture.md](maludb-klinik-integration/docs/architecture.md) |
| **Datenmodell** | [maludb-klinik-integration/docs/data-model.md](maludb-klinik-integration/docs/data-model.md) |
| **LLM-Integration** | [maludb-klinik-integration/docs/README.md#llm-integration](maludb-klinik-integration/docs/README.md#llm-integration) |
| **Installation** | [maludb-klinik-integration/docs/setup-guide.md](maludb-klinik-integration/docs/setup-guide.md) |
| **Security & DSGVO** | [maludb-klinik-integration/docs/security-authz.md](maludb-klinik-integration/docs/security-authz.md) |
| **Entwicklung** | [maludb-klinik-integration/docs/development-instructions.md](maludb-klinik-integration/docs/development-instructions.md) |
| **Migrationsplan** | [maludb-klinik-integration/docs/migration-plan.md](maludb-klinik-integration/docs/migration-plan.md) |

## Schnellstart

```bash
cd maludb-klinik-integration
python3 -m venv .venv && source .venv/bin/activate
pip install -e ".[test]"
PYTHONPATH=src pytest tests/unit/ -v   # 161 passed
```

## Struktur

```
├── maludb-core/                  # MaluDB v4.0.0 PostgreSQL Extension (Submodule)
├── maludb-klinik-integration/    # Klinik-Ingestion, Extraktoren, Dashboards
│   ├── src/
│   │   ├── models/               # SourcePackage, Claim, Fact, Episode
│   │   ├── ingestion_workers/    # 8 Transformer (KIS bis Pathologie)
│   │   ├── claim_extractors/     # LLM/Rule-basierte Extraktoren
│   │   ├── llm_gateway/          # llama.cpp Qwen Provider
│   │   ├── mc2db_clients/        # Notarzt, Chirurgie, QM Dashboards
│   │   └── sql/                  # PL/pgSQL, RLS, Indexes
│   ├── tests/                    # 161 Unit-Tests
│   ├── configs/                  # Debezium, NGINX, Tenant Roles
│   └── docs/                     # Architektur, Security, Migration
└── *.md                          # Design-Dokumente (Kopie in docs/)
```
