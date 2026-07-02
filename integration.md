# Integrationsplan: MaluDB ↔ Klinische Fremdsysteme

## 1. Grundregel: Niemals direkt in Fremdsysteme schreiben

MaluDB ist **read-only** gegenueber KIS, PACS, LIS, OP-Management.
Schreibwege existieren nur: **Fremdsystem → MaluDB** (via CDC/Streaming/API).

---

## 2. System-uebersicht & Connector-Matrix

```
┌─────────────────────────────────────────────────────────────────────┐
│                         MaluDB ENTERPRISE MEMORY CORE               │
│                         (PostgreSQL 17 + maludb_core)             │
│                                                                     │
│  ┌─────────────────┐  ┌─────────────────┐  ┌─────────────────────┐  │
│  │ Source Ingestion│  │  Model Gateway  │  │   MC2DB Listener    │  │
│  │   Workers       │  │ (maludb_modeld) │  │   (Port 5329)       │  │
│  │  (Python/Go)    │  │  (llama.cpp)    │  │  (MCP/REST/CLI)     │  │
│  └────────┬────────┘  └─────────────────┘  └─────────────────────┘  │
└───────────┼─────────────────────────────────────────────────────────┘
            │
    ┌───────┴───────┬───────────────┬───────────────┬───────────────┐
    │               │               │               │               │
┌───▼───┐     ┌────▼────┐    ┌────▼────┐    ┌────▼────┐    ┌───▼───┐
│Debezium│     │Debezium │    │Debezium │    │Debezium │    │Custom │
│Oracle  │     │MSSQL    │    │PostgreSQL│    │DB2      │    │Adapter│
│Connector│    │Connector│    │Connector│    │Connector│    │       │
└───┬───┘     └────┬────┘    └────┬────┘    └────┬────┘    └───┬───┘
    │               │               │               │               │
┌───▼───┐     ┌────▼────┐    ┌────▼────┐    ┌────▼────┐    ┌───▼───┐
│  KIS  │     │OP-Mgmt  │    │Notaufnahme│   │   LIS   │    │Wearables│
│(Oracle)│    │(MSSQL)  │    │(PostgreSQL)│   │ (DB2)   │    │(InfluxDB)│
└───────┘     └─────────┘    └─────────┘    └─────────┘    └───────┘
    │
    │ DICOM WADO-RS (separat, nicht CDC)
┌───▼───┐
│  PACS │
│(PostgreSQL│
│+ DICOM)  │
└───────┘
```

---

## 3. KIS (Oracle) — HL7 FHIR

### 3.1 Datenquellen
- Patientenstammdaten (anonymisiert fuer Notfaelle)
- Fallnummern, Bewegungsdaten, Ueberweisungen
- Diagnosen (ICD-10), Prozeduren (OPS)

### 3.2 Connector: Debezium Oracle Connector
```yaml
connector.class: io.debezium.connector.oracle.OracleConnector
database.hostname: kis-oracle.klinik.local
database.port: 1521
database.user: debezium_capture
database.dbname: KISPROD
table.include.list: KIS.FALL,KIS.PATIENT,KIS.BEWEGUNG
snapshot.mode: schema_only_recovery
```

### 3.3 Transformation
```python
class KISTransformer:
    def transform_fall(self, oracle_row):
        return {
            "source_system": "kis_oracle",
            "source_type": "hl7_fhir_adt",
            "source_time": oracle_row["aufnahmezeit"],
            "content_bytes": json.dumps({
                "resourceType": "Encounter",
                "id": oracle_row["fall_nr"],
                "status": "in-progress",
                "class": {"code": "EMER"},
                "subject": {"reference": f"Patient/{oracle_row['patient_id']}"},
                "period": {"start": oracle_row["aufnahmezeit"].isoformat()}
            }).encode(),
            "source_reference": {
                "fall_nr": oracle_row["fall_nr"],
                "patient_id": oracle_row["patient_id"]
            },
            "security_labels": {
                "department": "notaufnahme" if oracle_row["station"] == "NA" else oracle_row["station"]
            }
        }
```

### 3.4 Idempotenz
- content_hash ueber normalisierten JSON-Inhalt
- source_reference als natuerlicher Schluessel
- INSERT-ON-CONFLICT-DO-NOTHING in MaluDB

---

## 4. PACS — DICOM + PostgreSQL-Befund-DB

### 4.1 Zwei-Wege-Strategie
1. Befundtexte: Debezium CDC auf PostgreSQL-Befund-DB
2. DICOM-Metadaten: WADO-RS-Polling fuer neue Studies (nicht die Pixel-Data!)

### 4.2 Was landet in MaluDB
- **Nicht:** DICOM-Bilder (500MB+ CT)
- **Ja:** Befundtext, Series-UID, Study-UID, Modalitaet, Koerperregion, Kontrastmittel, Hash-Verweis auf PACS-Archiv

### 4.3 Source Package
```json
{
  "source_system": "pacs_postgres",
  "source_type": "dicom_metadata",
  "source_time": "2026-07-02T15:30:00+02:00",
  "content_bytes": {
    "study_uid": "1.2.840.113619.2.55.3.2831164357....",
    "series_uid": "1.2.840.113619.2.55.3.2831164358....",
    "modality": "CT",
    "body_part": "CHEST,ABDOMEN",
    "contrast": true,
    "befund_text": "CT Thorax/Abdomen: Milzruptur mit perisplenischem Haematom...",
    "befund_status": "vorlaeufig",
    "radiologe": "dr_mueller",
    "pacs_url": "https://pacs.klinik.local/wado-rs/studies/..."
  },
  "source_reference": {
    "study_uid": "1.2.840.113619.2.55.3.2831164357....",
    "fall_nr": "M20260702001"
  }
}
```

### 4.4 Extraction Worker
```python
class PACSExtractionWorker:
    def extract_claims(self, source_package):
        befund_text = source_package["content_bytes"]["befund_text"]
        prompt = f"Extrahiere aus dem radiologischen Befund: Diagnosen, Koerperregionen, empfohlene Prozeduren. Befund: {befund_text}"
        response = model_gateway.submit(prompt, alias="qwen-7b-extract")
        svos = json.loads(response)
        claims = []
        for svo in svos:
            claims.append(Claim(
                subject=svo["subject"],
                verb=svo["verb"],
                predicate=svo["predicate"],
                object=svo["object"],
                source_package_id=source_package["id"],
                confidence={"extraction": 0.92, "source": 0.88}
            ))
        return claims
```

---

## 5. Notaufnahme-System (PostgreSQL) — Freitext-Triage

### 5.1 Datenquellen
- Triage-Dokumentation (Freitext)
- Vitaldaten (strukturiert)
- Verdachtsdiagnosen
- Arztbriefe

### 5.2 Connector: pglogical / Debezium PostgreSQL
```yaml
connector.class: io.debezium.connector.postgresql.PostgresConnector
database.hostname: notaufnahme-pg.klinik.local
database.port: 5432
database.user: debezium
database.dbname: notaufnahme
publication.name: dbz_publication
slot.name: maludb_notaufnahme_slot
table.include.list: public.triage,public.verdachtsdiagnose,public.arztbrief
```

### 5.3 Besonderheit: Anonyme Notfaelle
```python
class NotaufnahmeTransformer:
    def transform_triage(self, row):
        patient_id = row.get("patient_id") or f"ANONYM_{row['fall_nr']}"
        return {
            "source_system": "notaufnahme_pg",
            "source_type": "freitext",
            "source_time": row["triage_zeit"],
            "content_bytes": {
                "triage_level": row["triage_level"],
                "chief_complaint": row["hauptbeschwerde"],
                "vitals": {
                    "bp": row["blutdruck"],
                    "hr": row["herzfrequenz"],
                    "spo2": row["sauerstoffsaettigung"],
                    "rr": row["atemfrequenz"]
                },
                "verdachtsdiagnosen": row["verdachtsdiagnosen"],
                "anamnese": row["anamnese"]
            },
            "security_labels": {
                "department": "notaufnahme",
                "visibility": "trauma_team" if row["triage_level"] == "red" else "emergency_staff"
            }
        }
```

---

## 6. LIS (IBM DB2) — Laborwerte

### 6.1 Datenquellen
- Laborwerte (strukturiert, numerisch)
- Grenzwert-Flags
- Verlaufskurven
- Material-Informationen

### 6.2 Connector: Debezium DB2 Connector
```yaml
connector.class: io.debezium.connector.db2.Db2Connector
database.hostname: lis-db2.klinik.local
database.port: 50000
database.dbname: LISPROD
table.include.list: LIS.LABORWERT,LIS.MATERIAL,LIS.GRENZWERT
```

### 6.3 Transformation
```python
class LISTransformer:
    def transform_laborwert(self, row):
        return {
            "source_system": "lis_db2",
            "source_type": "astm",
            "source_time": row["messzeit"],
            "content_bytes": {
                "parameter": row["parameter_name"],
                "wert": row["wert"],
                "einheit": row["einheit"],
                "referenzbereich": row["ref_bereich"],
                "flag": row["flag"],
                "material": row["material"],
                "verfahren": row["verfahren"]
            },
            "source_reference": {
                "fall_nr": row["fall_nr"],
                "auftrags_nr": row["auftrags_nr"],
                "probe_id": row["probe_id"]
            }
        }
```

### 6.4 Claims aus Laborwerten
Nicht jeder Laborwert wird ein Claim. Nur bei:
- Grenzwert-Flag (H/L/*)
- Trend-Veraenderung (Delta zu vorherigem Wert)
- Kombinations-Alarm (z.B. Hb fallend + Krea steigend)

```python
class LISClaimExtractor:
    def extract(self, source_package, historical_values):
        content = source_package["content_bytes"]
        claims = []
        if content["flag"] in ["H", "L", "*"]:
            claims.append(Claim(
                subject=f"Patient_{source_package['source_reference']['fall_nr']}",
                verb="indicates",
                predicate={"parameter": content["parameter"], "severity": "abnormal"},
                object=f"{content['parameter']}_{content['flag']}",
                confidence={"extraction": 1.0, "source": 0.95}
            ))
        if historical_values:
            trend = self.calculate_trend(content, historical_values)
            if trend["delta_percent"] > 20:
                claims.append(Claim(...))
        return claims
```

---

## 7. OP-Management (MSSQL) — Checklisten & Protokolle

### 7.1 Datenquellen
- OP-Checklisten (strukturiert, JSON)
- OP-Protokolle (Freitext, diktiert)
- Instrumentierungslisten
- Komplikationen (strukturiert)
- Narkose-Protokolle

### 7.2 Connector: Debezium SQL Server
```yaml
connector.class: io.debezium.connector.sqlserver.SqlServerConnector
database.hostname: op-mssql.klinik.local
database.port: 1433
database.user: sa
database.names: OPDB
table.include.list: dbo.op_protokoll,dbo.op_checkliste,dbo.komplikation
```

### 7.3 Transformation
```python
class OPTransformer:
    def transform_protokoll(self, row):
        return {
            "source_system": "op_mssql",
            "source_type": "freitext",
            "source_time": row["op_ende"],
            "content_bytes": {
                "op_code": row["ops_code"],
                "op_titel": row["ops_titel"],
                "protokoll_text": row["protokoll_text"],
                "durchfuehrung": row["durchfuehrung"],
                "komplikationen": row["komplikationen"],
                "narkose": row["narkose_art"],
                "dauer_min": row["dauer_min"]
            },
            "source_reference": {
                "fall_nr": row["fall_nr"],
                "op_id": row["op_id"],
                "ops_code": row["ops_code"]
            }
        }
```

---

## 8. Wearables / Monitoring (InfluxDB)

### 8.1 Strategie: Nicht alles in MaluDB
**Wichtig:** Wearables-Daten sind Zeitreihen mit hoher Frequenz. MaluDB ist **kein Zeitreihen-DB**.

- **Raw-Zeitreihen:** Bleiben in InfluxDB
- **Alarm-Events:** Werden als Source Packages in MaluDB ingestet
- **Aggregierte Trends:** Stuendliche Mittelwerte, Abweichungen, kritische Events
- **Episode-Links:** Verknuepfung von Alarm-Episodes mit MaluDB-Episode Objects

### 8.3 Adapter
```python
class WearablesAdapter:
    def poll_alarms(self, start_time, end_time):
        query = f'''
        from(bucket: "vitals")
          |> range(start: {start_time}, stop: {end_time})
          |> filter(fn: (r) => r._measurement == "alarm")
          |> filter(fn: (r) => r.severity == "critical" or r.severity == "warning")
        '''
        alarms = self.influx_client.query(query)
        for alarm in alarms:
            yield SourcePackage(
                source_system="wearables_influxdb",
                source_type="alarm_event",
                source_time=alarm["time"],
                content_bytes={
                    "alarm_type": alarm["alarm_type"],
                    "severity": alarm["severity"],
                    "parameter": alarm["parameter"],
                    "wert": alarm["wert"],
                    "threshold": alarm["threshold"],
                    "device_id": alarm["device_id"]
                },
                source_reference={
                    "fall_nr": alarm["fall_nr"],
                    "device_id": alarm["device_id"]
                }
            )
```

---

## 9. Pathologie (Proprietaer + PostgreSQL)

### 9.1 Datenquellen
- Histologie-Befunde (Freitext + strukturiert)
- Molekularpathologie (JSON: Mutationen, FISH, IHC)
- Bild-Analyse (ROI-Metadaten, nicht die Bilder)

### 9.2 Connector
- Primär: REST-API-Polling (proprietaeres System)
- Sekundaer: PostgreSQL-CDC fuer Befund-DB (falls vorhanden)

### 9.3 Transformation
```python
class PathologieTransformer:
    def transform_histologie(self, api_response):
        return {
            "source_system": "pathologie_api",
            "source_type": "freitext",
            "source_time": api_response["befund_datum"],
            "content_bytes": {
                "befundart": "histologie",
                "organ": api_response["organ"],
                "tumor_typ": api_response["tumor_typ"],
                "grading": api_response["grading"],
                "tnm": api_response["tnm"],
                "r_status": api_response["r_status"],
                "lymphknoten": api_response["lymphknoten"],
                "ihc": api_response["ihc_markers"],
                "befund_text": api_response["text"]
            },
            "source_reference": {
                "fall_nr": api_response["fall_nr"],
                "eingangs_nr": api_response["eingangs_nr"]
            }
        }
```

---

## 10. Idempotenz & Deduplizierung

```python
class IdempotencyChecker:
    def __init__(self, db_pool):
        self.db_pool = db_pool

    async def is_duplicate(self, source_package):
        content_hash = hashlib.sha256(
            json.dumps(source_package["content_bytes"], sort_keys=True).encode()
        ).hexdigest()
        async with self.db_pool.acquire() as conn:
            row = await conn.fetchrow(
                "SELECT 1 FROM malu$source_package WHERE content_hash = $1",
                bytes.fromhex(content_hash)
            )
            return row is not None
```

---

## 11. Fehlerbehandlung & Retry

| Fehler | Strategie | Retry |
|--------|-----------|-------|
| Debezium-Connector down | Queue-Backlog, Alert an Operator | Automatisch (exponential backoff) |
| KIS-Oracle nicht erreichbar | Puffer in Kafka/Debezium, Alert | Automatisch |
| MaluDB PostgreSQL down | Worker pausieren, Queue halten | Automatisch, max 24h |
| LLM-Extraktion fehlgeschlagen | Claim mit confidence: extraction=0.0, manuelle Review | Nein, menschlicher Kurator |
| Schema-Drift in Quelle | Alert an Ingestion-Team, Mapping-Update | Nein, manuelle Intervention |

---

*Integration basiert auf: MaluDB requirements.md §3.15, §6.1, §6.2.*
