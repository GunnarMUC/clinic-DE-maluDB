# Datenmodell: Klinik-Spezifische MaluDB-Schemata

## 1. Überblick: Von Source zu Episode

```
Source Package (Rohdaten aus Fremdsystem)
    ↓ Extraction Worker (LLM / Parser)
Claim (unbestätigte Extraktion)
    ↓ Kurator / Zweitmodell / Regel-Engine
Fact (bestätigtes Faktum)
    ↓ Aggregation + Temporalität
Episode Object (Patientenfall als semantische Einheit)
    ↓ Retrieval + Active Pool
Clinical Decision Support / OP-Planung / Forschung
```

---

## 2. Tenant-Struktur (Fachabteilungen = Schemas)

```sql
-- Jede Fachabteilung ist ein PostgreSQL-Schema + eigener Role
CREATE SCHEMA notaufnahme AUTHORIZATION klinik_notaufnahme;
CREATE SCHEMA radiologie AUTHORIZATION klinik_radiologie;
CREATE SCHEMA chirurgie AUTHORIZATION klinik_chirurgie;
CREATE SCHEMA labor AUTHORIZATION klinik_labor;
CREATE SCHEMA op_management AUTHORIZATION klinik_op;
CREATE SCHEMA pflege AUTHORIZATION klinik_pflege;

-- Jede Role bekommt search_path
ALTER ROLE klinik_notaufnahme SET search_path TO notaufnahme, maludb_core, public;

-- Memory Facades aktivieren
SELECT * FROM maludb_core.enable_memory_schema('notaufnahme');
SELECT * FROM maludb_core.enable_memory_schema('radiologie');
-- ... etc
```

**Wichtig:** Cross-Tenant-Queries sind über `MALU_ALL_*` Views möglich, wenn `malu$object_grant` existiert. Standard: Jede Abteilung sieht nur ihre eigenen Daten.

---

## 3. Source Packages (Verbatim Source Archive)

| Feld | Typ | Beschreibung |
|------|-----|--------------|
| `source_package_id` | UUID (PK) | Stabile ID |
| `source_system` | VARCHAR | `kis_oracle`, `pacs_postgres`, `lis_db2`, `notaufnahme_pg`, `op_mssql` |
| `source_type` | VARCHAR | `hl7_fhir`, `dicom_metadata`, `astm`, `freitext`, `checklist_json` |
| `source_time` | TIMESTAMPTZ | Zeitstempel des Quellsystems |
| `capture_time` | TIMESTAMPTZ | Zeitstempel der Ingestion |
| `content_hash` | BYTEA | SHA-256 über Inhalt (Deduplizierung) |
| `content_bytes` | BYTEA | Rohinhalt (JSON, XML, Text), maximiert durch Retention Policy |
| `retention_class` | VARCHAR | `clinical_30y`, `research_10y`, `audit_50y` |
| `legal_hold` | BOOLEAN | Sperrt Löschung |
| `security_labels` | JSONB | `{"department": "notaufnahme", "visibility": "trauma_team"}` |
| `partition_membership` | VARCHAR[] | `{"trauma", "emergency", "radiology"}` |
| `source_reference` | JSONB | `{"fall_nr": "M20260702001", "dicom_study_uid": "...", "page": 3}` |

**Beispiel-Insert (Notaufnahme-Triage):**
```sql
INSERT INTO malu$source_package (
  source_system, source_type, source_time, capture_time,
  content_hash, content_bytes, retention_class, security_labels,
  partition_membership, source_reference
) VALUES (
  'notaufnahme_pg', 'freitext', '2026-07-02 15:25:00+02', NOW(),
  '\xabc123...', -- SHA-256
  '{"triage_level": "red", "chief_complaint": "Polytrauma Motorrad", "vitals": {"bp": "90/60", "hr": 120}}'::bytea,
  'clinical_30y',
  '{"department": "notaufnahme", "visibility": "trauma_team"}',
  ARRAY['trauma', 'emergency'],
  '{"fall_nr": "M20260702001", "bay": "3"}'
);
```

---

## 4. SVPOR-Organisation (Subject-Verb-Predicate-Object-Relationship)

### 4.1 Subjects (Entitäten)

```sql
-- Automatisch aus Source Packages extrahiert oder manuell kuratiert
INSERT INTO malu$subject (subject_name, subject_type, canonical_id, aliases)
VALUES 
  ('Patient_M20260702001', 'patient', 'M20260702001', '["Unbekannt", "Notfall M20260702001"]'),
  ('Dr_Mueller_Radiologie', 'physician', 'mueller_r', NULL),
  ('CT_Thorax_Abdomen_042', 'imaging_study', '1.2.840.113619.2.55.3...', NULL),
  ('Milz', 'anatomy', 'SNOMED-CT-18105007', NULL);
```

### 4.2 Verbs (Aktionen / Zustände)

```sql
INSERT INTO malu$verb (verb_name, verb_category, requires_object)
VALUES
  ('underwent', 'procedure', true),
  ('indicates', 'finding', true),
  ('requires', 'recommendation', true),
  ('administered', 'medication', true),
  ('documented', 'observation', true),
  ('corrected', 'revision', true);
```

### 4.3 Claims (unbestätigte SVO-Statements)

```sql
INSERT INTO malu$claim (
  subject_id, verb_id, predicate_jsonb, object_id,
  source_package_id, confidence_jsonb, review_status,
  valid_time_start, valid_time_end, transaction_time_start
) VALUES (
  (SELECT subject_id FROM malu$subject WHERE canonical_id = 'M20260702001'),
  (SELECT verb_id FROM malu$verb WHERE verb_name = 'underwent'),
  '{"procedure_type": "CT", "body_region": "thorax_abdomen", "contrast": true, "urgency": "emergency"}',
  (SELECT subject_id FROM malu$subject WHERE canonical_id = '1.2.840.113619.2.55.3...'),
  (SELECT source_package_id FROM malu$source_package WHERE source_reference->>'fall_nr' = 'M20260702001'),
  '{"extraction": 0.92, "source": 0.88, "aggregate": 0.90}',
  'unverified',
  '2026-07-02 15:30:00+02', NULL, NOW()
);
```

### 4.4 Facts (bestätigte Claims)

```sql
-- Nach Kurator-Review (Radiologe bestätigt)
UPDATE malu$claim SET review_status = 'promoted_to_fact' WHERE claim_id = 42;

-- Fact wird neu angelegt (nicht Claim mutieren!)
INSERT INTO malu$fact (
  claim_id, subject_id, verb_id, predicate_jsonb, object_id,
  confidence_jsonb, verification_time, verified_by,
  valid_time_start, valid_time_end, transaction_time_start
) VALUES (
  42, ... , ... , ... , ... ,
  '{"verification": 1.0, "human": 1.0, "aggregate": 1.0}',
  '2026-07-02 15:52:00+02', 'dr_mueller_radiologie',
  '2026-07-02 15:46:00+02', NULL, NOW()
);
```

---

## 5. Episode Objects (Patientenfälle)

```sql
INSERT INTO malu$episode_object (
  episode_name, episode_type,
  event_time, valid_time_start, valid_time_end,
  transaction_time_start, transaction_time_end,
  source_package_ids, claim_ids, fact_ids,
  active_pool_id, security_labels, partition_membership,
  stale_after
) VALUES (
  'Polytrauma_M20260702001', 'emergency_trauma',
  '2026-07-02 15:23:00+02',
  '2026-07-02 15:23:00+02', NULL,
  NOW(), NULL,
  ARRAY[src_id_1, src_id_2, src_id_3],
  ARRAY[claim_id_1, claim_id_2, claim_id_3],
  ARRAY[fact_id_1],
  'pool_trauma_bay_3',
  '{"department": "notaufnahme", "visibility": "trauma_team", "severity": "red"}',
  ARRAY['trauma', 'emergency', 'surgery'],
  '2026-07-03 15:23:00+02' -- 24h Review
);
```

---

## 6. Bitemporale Supersession (Korrektur-Beispiel)

**Szenario:** Radiologe korrigiert Milzruptur → Hämatom um 16:00.

```sql
-- 1. Alte Fact schließen (Supersession)
UPDATE malu$fact SET
  valid_time_end = '2026-07-02 16:00:00+02',
  transaction_time_end = NOW()
WHERE fact_id = 1 AND valid_time_end IS NULL;

-- 2. Supersession-Edge anlegen
INSERT INTO malu$supersession_edge (
  from_fact_id, to_claim_id, supersession_reason,
  superseded_by_source_package_id, transaction_time
) VALUES (
  1, 99, 'radiologist_correction',
  (SELECT source_package_id FROM malu$source_package WHERE ...),
  NOW()
);

-- 3. Neue Claim aus Korrektur-Befund
INSERT INTO malu$claim (...) VALUES (...); -- claim_id = 99

-- 4. Neue Fact nach Kurator-Review
INSERT INTO malu$fact (...) VALUES (...); -- fact_id = 2

-- 5. Derivation Ledger für alles
INSERT INTO malu$derivation_ledger (
  derived_object_type, derived_object_id,
  source_object_type, source_object_id,
  derivation_agent, derivation_agent_version,
  input_hash, output_hash, transaction_time
) VALUES
  ('fact', 1, 'source_package', src_pacs_ct_042, 'extraction_worker', 'qwen-2.5-7b-v1.2', 'hash_input', 'hash_output', '2026-07-02 15:46:00+02'),
  ('fact', 1, 'claim', 42, 'human_curator', 'dr_mueller', NULL, NULL, '2026-07-02 15:52:00+02'),
  ('supersession_edge', 1, 'fact', 1, 'temporal_supersession_engine', 'v4.0.0', NULL, NULL, '2026-07-02 16:00:00+02'),
  ('claim', 99, 'source_package', src_pacs_ct_korrektur_001, 'extraction_worker', 'qwen-2.5-7b-v1.2', 'hash_input', 'hash_output', '2026-07-02 16:00:00+02');
```

---

## 7. Active Memory Pools (Echtzeit-Arbeitsbereiche)

```sql
-- Pool für Trauma-Bay 3
INSERT INTO malu$active_memory_pool (
  pool_name, pool_scope, owner_schema,
  authorized_roles, partition_filter,
  confidence_threshold, staleness_policy,
  created_at
) VALUES (
  'Trauma_Bay_3', 'emergency_trauma', 'notaufnahme',
  ARRAY['klinik_notaufnahme', 'klinik_chirurgie', 'klinik_radiologie'],
  ARRAY['trauma', 'emergency'],
  0.85, -- Mindest-Confidence
  '{"max_age_hours": 2, "refresh_on_new_source": true}',
  NOW()
);

-- Objekte in Pool laden (automatisch via Trigger oder Worker)
INSERT INTO malu$active_memory_pool_entry (
  pool_id, object_type, object_id,
  entry_reason, entry_time, salience_score
) VALUES (
  (SELECT pool_id FROM malu$active_memory_pool WHERE pool_name = 'Trauma_Bay_3'),
  'episode_object', (SELECT episode_id FROM malu$episode_object WHERE episode_name = 'Polytrauma_M20260702001'),
  'new_emergency_admission',
  NOW(),
  1.0
);
```

---

## 8. Embeddings & Vektoren (pgvector)

```sql
-- Embedding für Befundtext (Chunk-Level)
INSERT INTO malu$embedding (
  source_object_type, source_object_id,
  chunk_text, embedding_vector,  -- vector(768) oder vector(1024)
  embedding_model_alias, embedding_space,
  svpor_frame_text, -- Subjekt+Verb+Objekt als Text für bessere Retrieval-Qualität
  derivation_ledger_id
) VALUES (
  'source_package', src_pacs_ct_042,
  'CT Thorax/Abdomen: Milzruptur mit perisplenischem Hämatom...',
  '[0.023, -0.145, ...]'::vector(768),
  'qwen-2.5-7b-embed', 'clinical_german_v1',
  'Patient_M20260702001 underwent CT Thorax Abdomen. CT indicates Milzruptur.',
  (SELECT ledger_id FROM malu$derivation_ledger WHERE ...)
);

-- HNSW-Index (autorisierte Partitionen!)
CREATE INDEX idx_embedding_hnsw ON malu$embedding
  USING hnsw (embedding_vector vector_cosine_ops)
  WITH (m = 16, ef_construction = 64);

-- Query mit AuthZ-Filter (Metadata-Filter vor ANN!)
SELECT * FROM malu$embedding
WHERE embedding_vector <-> query_vector < 0.3
  AND partition_membership && ARRAY['trauma']
  AND security_labels->>'visibility' = 'trauma_team'
ORDER BY embedding_vector <-> query_vector
LIMIT 10;
```

---

## 9. Retrieval Envelope (Query-Struktur)

```json
{
  "intent": "specific_recall",
  "subject": "Patient_M20260702001",
  "verb": "underwent",
  "predicate": {"procedure_type": "CT", "body_region": "thorax_abdomen"},
  "time_mode": "current_valid",
  "detail_depth": 2,
  "evidence_requirement": "derivation_ledger",
  "confidence_threshold": 0.85,
  "partitions": ["trauma", "emergency", "radiology"],
  "query_hints": {
    "preferred_paths": ["graph", "temporal"],
    "minimum_precision": {"temporal": 0.9, "entity": 0.8}
  }
}
```

---

*Datenmodell basiert auf: MaluDB requirements.md §3.1-3.4, §4.1-4.5, §5.2.*
