# MaluDB Klinik-Integration — Projektübersicht

**Projekt:** Enterprise Memory Core für Uniklinikum  
**Ziel:** Semantische Integration heterogener klinischer Systeme (KIS, PACS, LIS, OP-Management, Notaufnahme, Wearables) unter einer bitemporalen, provenance-gesicherten Wissensschicht.

**Status:** Planung / Setup-Phase  
**MaluDB-Version:** v4.0.0+  
**PostgreSQL:** 17 (PGDG)  
**OS:** Ubuntu 24.04 LTS

---

## Dokumentenstruktur

| Datei | Zweck |
|-------|-------|
| `architecture.md` | Systemarchitektur, Komponentendiagramm, Datenflüsse |
| `data-model.md` | Klinik-spezifisches MaluDB-Datenmodell (Episodes, SVPOR, Claims, Facts) |
| `tech-stack.md` | Technologie-Stack, Dependencies, Lizenz-Compliance |
| `integration.md` | Schnittstellen zu Fremdsystemen (KIS, PACS, LIS, OP, Notaufnahme) |
| `migration-plan.md` | Phasenplan: Ingestion → Echtzeit → Workflow → Cross-Domain |
| `security-authz.md` | 3-Stage AuthZ, RLS, Tenant-Partitionierung, Datenschutz |
| `setup-guide.md` | Bootstrap, Installation, Validierung auf Ubuntu 24.04 |
| `development-instructions.md` | Coding-Guidelines, VS Code-Setup, Git-Workflow, Acceptance Criteria |

---

## Schnellstart (nach Setup)

```bash
# Bootstrap (siehe setup-guide.md)
sudo ./scripts/maludb-bootstrap

# Validierung
./scripts/maludb-validate

# Erstes klinisches Tenant-Schema anlegen
sudo -u postgres psql -d maludb -c "CREATE USER klinik_notaufnahme"
sudo -u postgres psql -d maludb -c "GRANT maludb_user TO klinik_notaufnahme"
sudo -u postgres psql -d maludb -c "CREATE SCHEMA notaufnahme AUTHORIZATION klinik_notaufnahme"
sudo -u postgres psql -d maludb -c "ALTER ROLE klinik_notaufnahme SET search_path TO notaufnahme, maludb_core, public"
sudo -u postgres psql -d maludb -c "SELECT * FROM maludb_core.enable_memory_schema('notaufnahme')"
```

---

## Kontext: Der Extremfall

**Szenario:** Polytrauma (Motorradunfall), bewusstlose Patientin, keine Ausweispapiere, 5 operative Systeme, 3 Datenbank-Technologien, unterschiedliche Patienten-IDs.

**MaluDB-Aufgabe:** Ein Episode Object aggregiert in Echtzeit Triage, CT-Befund, Labor, OP-Planung unter einer semantischen, autorisierten, bitemporalen Schicht.

---

*Dokumente basieren auf MaluDB-Core v4.0.0, PostgreSQL 17, Designing Data-Intensive Applications (Kleppmann).*
