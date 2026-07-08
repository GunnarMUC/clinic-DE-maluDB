# MaluDB Klinik-Integration

**Enterprise Memory Core für Uniklinikum — semantische Integration klinischer Systeme unter bitemporaler Provenance-Schicht.**

[![License](https://img.shields.io/badge/License-Apache%202.0-blue.svg)](LICENSE)
[![CI](https://github.com/GunnarMUC/clinic-DE-maluDB/actions/workflows/ci.yml/badge.svg)](https://github.com/GunnarMUC/clinic-DE-maluDB/actions)
[![Python](https://img.shields.io/badge/python-3.10%2B-blue)](maludb-klinik-integration/pyproject.toml)
[![Tests](https://img.shields.io/badge/tests-161%20passed-brightgreen)](maludb-klinik-integration/)
[![Phase](https://img.shields.io/badge/phase-8%2F8%20complete-blue)](maludb-klinik-integration/)
[![PostgreSQL](https://img.shields.io/badge/PostgreSQL-17-336791?logo=postgresql)](https://www.postgresql.org/)
[![MaluDB](https://img.shields.io/badge/maludb--core-v4.0.0%2B-blue)](maludb-core/)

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

## Lizenz

Dieses Projekt ist unter der **Apache License 2.0** lizenziert — siehe [LICENSE](LICENSE).

**Wichtiger Hinweis zur Lizenzierung:**

| Komponente | Lizenz | Details |
|---|---|---|
| `maludb-klinik-integration/` (dieser Code) | **Apache 2.0** | [LICENSE](LICENSE) |
| `maludb-core/` (Git-Submodule) | PostgreSQL License | Siehe `maludb-core/LICENSE` |
| llama.cpp | MIT License | `maludb-core/third_party/llama.cpp/` |
| Qwen-2.5 Modelle | Qwen License (Apache-2.0-ähnlich) | [HuggingFace/Qwen](https://huggingface.co/Qwen) |
| PostgreSQL, pgvector, pg_partman | PostgreSQL License | PostgreSQL Global Development Group |

Das `maludb-core/`-Submodul ist ein Fork von [edwardhonour/maludb-core](https://github.com/edwardhonour/maludb-core) und behält dessen ursprüngliche PostgreSQL-Lizenz. Der Integrationscode in diesem Repository ist eigenständig unter Apache 2.0 lizenziert und greift via libpq/psycopg (LGPL) auf die MaluDB-Core-Extension zu.

## Git-Repository

```bash
# Klonen inkl. Submodul
git clone --recurse-submodules https://github.com/GunnarMUC/clinic-DE-maluDB.git

# Bei existierendem Klon: Submodul nachladen
git submodule update --init --recursive

# Submodul auf aktuellen Stand bringen
cd maludb-core && git pull origin main && cd ..
git add maludb-core && git commit -m "chore: update maludb-core submodule"
```

### Branch-Strategie

```
main
  ├── phase-1/notaufnahme-ingestion
  ├── phase-2/pacs-integration
  ├── phase-3-4/kis-lis
  ├── phase-5-7/op-wearables-pathologie
  ├── phase-8/retrieval-dashboards
  └── docs/readme-rewrite
```

### Commit-Konventionen

Commits folgen [Conventional Commits](https://www.conventionalcommits.org/) mit **DCO-Sign-off** (`git commit -s`):

```bash
git commit -s -m "feat(ingestion): add PACS DICOM metadata transformer

- Extracts Study UID, Series UID, Modality from WADO-RS
- Generates SourcePackage with SHA-256 content deduplication

Signed-off-by: Name <email@klinik.local>"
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
├── LICENSE                       # Haupt-Lizenzdatei (Apache 2.0)
└── *.md                          # Design-Dokumente (Kopie in docs/)
```
