# Migrationsplan: Phasenweiser Einsatz in der Klinik

## 1. Philosophie: Read-Only zuerst, niemals Big-Bang

Jede Phase ist **produktiv nutzbar** bevor die nächste beginnt.  
Keine Phase darf operative Systeme (KIS, PACS, LIS) verändern.

---

## 2. Phase 0: Infrastruktur & Bootstrap (Woche 1-2)

### Ziel
MaluDB läuft auf einer dedizierten Ubuntu 24.04 VM/Server in der Klinik-IT.

### Tasks
- [ ] Ubuntu 24.04 LTS Server provisionieren (4 Cores, 16GB RAM, 200GB SSD)
- [ ] Netzwerk-Segmentierung: MaluDB-Server im Klinik-LAN, Zugriff auf KIS/PACS/LIS-Netze via Firewall-Regeln
- [ ] PostgreSQL 17 + maludb_core Bootstrap (`sudo ./scripts/maludb-bootstrap`)
- [ ] Validierung: `./scripts/maludb-validate` (13 PASS / 2 WARN akzeptabel)
- [ ] MC2DB Listener starten: `sudo systemctl enable --now maludb-mc2dbd`
- [ ] TLS + Bearer Token aktivieren (siehe security-authz.md)
- [ ] Erstes Tenant-Schema anlegen: `notaufnahme`
- [ ] Backup-Job einrichten: `pg_basebackup` nightly + `pg_dump -Fc` hourly

### Deliverables
- `PASS` auf allen Bootstrap-Checks
- Health-Endpoint: `curl -fsSk https://maludb.klinik.local:5329/healthz`
- Erste Tenant-Schema mit `enable_memory_schema('notaufnahme')`

### Risiken
- **Firewall-Regeln:** Klinik-IT muss Ports 5432 (PG) und 5329 (MC2DB) öffnen
- **Backup-Speicher:** Verbatim Source Archive kann schnell wachsen (10GB/Monat geschätzt)

---

## 3. Phase 1: Read-Only Ingestion — Notaufnahme (Monat 1-3)

### Ziel
Notaufnahme-Daten fließen in MaluDB. Keine Rückkopplung. Nur Beobachtung.

### Scope
- **Nur:** Notaufnahme-PostgreSQL (Triage, Verdachtsdiagnosen, Arztbriefe)
- **Nicht:** KIS, PACS, LIS, OP-Management

### Tasks
- [ ] Debezium PostgreSQL Connector auf Notaufnahme-DB installieren
- [ ] Ingestion-Worker (Python) auf MaluDB-Server deployen
- [ ] Transformer für Notaufnahme-Triage implementieren
- [ ] Idempotenz-Checker (SHA-256 über normalisierten JSON)
- [ ] Erste Source Packages in MaluDB sichtbar
- [ ] Extraction Worker (Qwen-2.5-7B) für Freitext-Claims
- [ ] Manuelle Kurator-Review-UI (minimal: SQL-Update auf `review_status`)
- [ ] Erste Episode Objects manuell zusammenstellen (Test-Patienten)

### Deliverables
- > 10.000 Source Packages aus Notaufnahme
- > 5.000 Claims (unbestätigt)
- > 500 Facts (manuell kuratiert)
- 50 Episode Objects (Testfälle)

### Akzeptanzkriterien
- `SELECT COUNT(*) FROM malu$source_package WHERE source_system = 'notaufnahme_pg'` > 10.000
- Keine Duplikate: `SELECT content_hash, COUNT(*) FROM malu$source_package GROUP BY content_hash HAVING COUNT(*) > 1` = 0
- Keine Schreibzugriffe auf Notaufnahme-DB

### Risiken
- **Performance:** Debezium-Connector belastet Notaufnahme-DB. Lösung: Logical Replication Slot + WAL-Monitoring
- **Datenschutz:** Triage-Daten sind hochsensibel. Lösung: `security_labels` + RLS + TLS

---

## 4. Phase 2: PACS-Integration — Befund-Extraktion (Monat 3-5)

### Ziel
Radiologie-Befunde werden semantisch extrahiert und mit Notaufnahme-Daten verknüpft.

### Scope
- PACS-PostgreSQL-Befund-DB (CDC)
- DICOM-WADO-RS für Metadaten (keine Bilder!)

### Tasks
- [ ] Debezium auf PACS-Befund-DB
- [ ] WADO-RS-Adapter für DICOM-Metadaten (Study-UID, Series-UID, Modalität)
- [ ] PACS-Transformer + Extraction Worker (Radiologie-Befundtext → Claims)
- [ ] SVPOR-Graph: Verknüpfung von Notaufnahme-Triage → PACS-Befund
- [ ] Erste Episode Objects mit multiplen Sources (Triage + CT)
- [ ] Embedding-Generation für Befundtexte (Qwen-2.5-7B-embed)

### Deliverables
- > 5.000 PACS-Source Packages
- > 3.000 radiologische Claims
- Episode Objects mit Triage + CT + Befund
- Erste Vektor-Indizes (HNSW) für Befund-Embeddings

### Akzeptanzkriterien
- Episode Object `Polytrauma_M20260702001` enthält Sources aus Notaufnahme + PACS
- Retrieval: `SELECT * FROM maludb_retrieval(...)` findet Befund zu Fallnummer
- Embedding-Dimension: 768, Index: HNSW, p95 < 200ms für 10^6 Vektoren

---

## 5. Phase 3: KIS-Integration — Patienten- & Falldaten (Monat 5-7)

### Ziel
KIS-Daten (Oracle) fließen als Kontext zu Episodes.

### Scope
- KIS Oracle: Patientenstammdaten, Fallnummern, Bewegungen, ICD-10/OPS
- **Nicht:** KIS-Schreibzugriffe, keine Patienten-UI-Änderungen

### Tasks
- [ ] Debezium Oracle Connector (oder FHIR-Bridge als Fallback)
- [ ] Oracle-Transformer: Encounter → Source Package
- [ ] Patienten-Matching: KIS-Patient-ID ↔ Notaufnahme-Fallnummer ↔ PACS-Study-UID
- [ ] Episode Objects erweitern: Patientenstammdaten, Vorgeschichte, Allergien
- [ ] Bitemporale Verknüpfung: `valid_time` für Diagnosen, `transaction_time` für KIS-Änderungen

### Deliverables
- > 50.000 KIS-Source Packages
- Patienten-Matching-Accuracy > 95% (manuelle Stichprobe)
- Episode Objects mit vollständiger Patienten-Vorgeschichte

### Akzeptanzkriterien
- `SELECT * FROM maludb_episode_summary(p_fall_nr => 'M20260702001')` zeigt:
  - Patientenstammdaten (KIS)
  - Triage (Notaufnahme)
  - CT-Befund (PACS)
- Keine Oracle-Deadlocks, keine KIS-Performance-Degradation

---

## 6. Phase 4: LIS-Integration — Laborwerte (Monat 7-9)

### Ziel
Laborwerte strukturiert in MaluDB, Claims nur bei Abnormalität.

### Scope
- LIS DB2: Laborwerte, Grenzwerte, Verlaufskurven
- **Nicht:** Alle Laborwerte (nur abnormal + Trend-Claims)

### Tasks
- [ ] Debezium DB2 Connector
- [ ] LIS-Transformer + Claim-Extractor (nur H/L/* + Trends)
- [ ] Trend-Analyse: Delta zu vorherigem Wert
- [ ] Episode Objects erweitern: Labor-Verlauf, Alarm-Claims
- [ ] Active Memory Pool: "Trauma_Bay_3" mit Labor-Alerts

### Deliverables
- > 100.000 Labor-Source Packages (nur abnormal)
- > 10.000 Labor-Claims
- Active Memory Pool mit Echtzeit-Labor-Updates

### Akzeptanzkriterien
- Labor-Alarm erscheint in Active Memory Pool < 60s nach LIS-Eintrag
- Trend-Claim: "Hb fallend von 12.3 → 8.2 über 4h" mit Confidence > 0.9

---

## 7. Phase 5: OP-Management — Workflows & Protokolle (Monat 9-12)

### Ziel
OP-Protokolle und Checklisten werden zu Workflow Traces und Generalized Workflows.

### Scope
- OP-Management MSSQL: OP-Protokolle, Checklisten, Komplikationen
- **Nicht:** OP-Planung-System (bleibt in MSSQL)

### Tasks
- [ ] Debezium SQL Server Connector
- [ ] OP-Transformer: Protokoll → Source Package
- [ ] Workflow Extraction Engine: OP-Traces → Candidate Workflows
- [ ] Skill Packages: "Notfall-Laparotomie bei Milzruptur" (nach Kurator-Review)
- [ ] Episode Objects erweitern: OP-Protokoll, Komplikationen, Outcome

### Deliverables
- > 2.000 OP-Source Packages
- > 100 Workflow Traces
- > 10 Generalized Workflows (Skill Packages)
- Erste Skill-Runtime-Tests

### Akzeptanzkriterien
- Workflow Trace für "Polytrauma_M20260702001" enthält:
  - OP-Protokoll, Schritte, Instrumentierung, Dauer
  - Komplikationen (falls vorhanden)
  - Outcome (Entlassung, Verlegung, Verstorben)
- Skill Package "Notfall-Laparotomie" hat MAUT-Confidence > 0.85

---

## 8. Phase 6: Wearables — Alarm-Events (Monat 12-14)

### Ziel
Kritische Wearables-Alarme in MaluDB für Kontext.

### Scope
- InfluxDB: Nur Alarm-Events (nicht Raw-Vitaldaten!)
- **Nicht:** Echtzeit-Monitoring (bleibt in InfluxDB/Grafana)

### Tasks
- [ ] InfluxDB-Adapter: Alarm-Polling
- [ ] Wearables-Transformer: Alarm → Source Package
- [ ] Episode Objects erweitern: Alarm-Chronologie
- [ ] Active Memory Pool: "ICU_Bed_5" mit Alarm-History

### Deliverables
- > 10.000 Wearables-Alarm-Source Packages
- Episode Objects mit Alarm-Chronologie

### Akzeptanzkriterien
- Alarm-Event in MaluDB < 30s nach InfluxDB-Trigger
- Episode Object zeigt Alarm-Chronologie mit Provenance

---

## 9. Phase 7: Cross-Domain Retrieval & KI-Entscheidungshilfe (Monat 14-18)

### Ziel
Ärzte können über MaluDB semantisch alle Systeme abfragen.

### Scope
- MC2DB/REST für klinische Dashboards
- Retrieval Planner: Hybrid (Graph + Vector + FTS + Temporal)
- Active Memory Pools für alle relevanten Stationen

### Tasks
- [ ] Notarzt-Dashboard (MC2DB-Client)
- [ ] Chirurgie-OP-Planung (MC2DB-Client)
- [ ] Qualitätsmanagement-Reporting (REST + anonymisiert)
- [ ] Retrieval-Planner-Tuning: p95 < 200ms für 10^7 Memories
- [ ] 3-Stage AuthZ: Jede Abfrage auf Berechtigung prüfen
- [ ] Episode Replay: Historische Sichten rekonstruieren

### Deliverables
- Produktive Dashboards für Notaufnahme, Chirurgie, Radiologie
- < 200ms Retrieval p95
- 100% AuthZ-Coverage (kein Leak in Stichproben)

### Akzeptanzkriterien
- Notarzt-Query: "Was wissen wir über Patienten in Bay 3?" → Antwort in < 1s
- Chirurgie-Query: "Wie wurde die letzte Milzruptur versorgt?" → Anonymisierte Vergleichsfälle mit Provenance
- QM-Query: "Wie viele Polytraumen hatten Sepsis-Verdacht?" → Aggregat ohne Patienten-Identifikation

---

## 10. Phase 8: Forschung & Anonymisierung (Monat 18-24)

### Ziel
Forschungsdaten aus MaluDB extrahieren, vollständig anonymisiert.

### Scope
- Anonymisierungs-Pipeline (Pseudonymisierung + K-Anonymity)
- Forschungs-Replica (PostgreSQL Streaming Replica, read-only)
- Export für externe Forschung (CSV/JSON/OMOP-CDM)

### Tasks
- [ ] Anonymisierungs-Worker: Patienten-IDs → Pseudonyme, Geburtsdaten → Altersgruppen
- [ ] Forschungs-Replica auf separates Netzsegment
- [ ] OMOP-CDM-Export für klinische Studien
- [ ] Legal Hold für Forschungsdaten (50 Jahre)

### Deliverables
- Anonymisierte Forschungsdatenbank
- OMOP-CDM-Export
- > 10 externe Forschungsprojekte mit Daten

---

## 11. Rollback-Strategie pro Phase

| Phase | Rollback | Datenverlust |
|-------|----------|--------------|
| 0 | VM-Snapshot | Keine (nur Bootstrap) |
| 1 | Debezium-Connector stoppen | Keine (read-only) |
| 2 | PACS-Connector stoppen | Keine (read-only) |
| 3 | KIS-Connector stoppen | Keine (read-only) |
| 4 | LIS-Connector stoppen | Keine (read-only) |
| 5 | OP-Connector stoppen | Keine (read-only) |
| 6 | Wearables-Adapter stoppen | Keine (read-only) |
| 7 | Dashboards deaktivieren | Keine (nur Lesen) |
| 8 | Replica löschen | Keine (nur Kopie) |

**Wichtig:** In keiner Phase wird in operative Systeme geschrieben. Rollback = Connector stoppen.

---

*Migrationsplan basiert auf: MaluDB requirements.md §9, install.md, admin-guide.md.*
