-- MaluDB Klinik: Performance Indexes
-- Optimized indexes for clinical multi-modal retrieval patterns.

-- Bitemporal indexes for episode objects
CREATE INDEX IF NOT EXISTS idx_episode_valid_time
    ON malu$episode_object USING btree (valid_time_start, valid_time_end)
    WHERE valid_time_end IS NULL;

CREATE INDEX IF NOT EXISTS idx_episode_name
    ON malu$episode_object USING btree (episode_name);

CREATE INDEX IF NOT EXISTS idx_episode_partition
    ON malu$episode_object USING gin (partition_membership);

-- Source package indexes
CREATE INDEX IF NOT EXISTS idx_source_hash
    ON malu$source_package USING hash (content_hash);

CREATE INDEX IF NOT EXISTS idx_source_system_time
    ON malu$source_package USING btree (source_system, source_time DESC);

CREATE INDEX IF NOT EXISTS idx_source_reference_fall_nr
    ON malu$source_package USING btree ((source_reference->>'fall_nr'));

-- Fact indexes
CREATE INDEX IF NOT EXISTS idx_fact_subject
    ON malu$fact USING btree (subject_id);

CREATE INDEX IF NOT EXISTS idx_fact_valid_time
    ON malu$fact USING btree (valid_time_start, valid_time_end)
    WHERE valid_time_end IS NULL;

CREATE INDEX IF NOT EXISTS idx_fact_confidence
    ON malu$fact USING btree (((confidence_jsonb->>'aggregate')::NUMERIC));

-- Claim indexes
CREATE INDEX IF NOT EXISTS idx_claim_review_status
    ON malu$claim USING btree (review_status);

-- Embedding indexes (pgvector HNSW)
CREATE INDEX IF NOT EXISTS idx_embedding_hnsw
    ON malu$embedding USING hnsw (embedding_vector vector_cosine_ops)
    WITH (m = 16, ef_construction = 64);

-- Full-text search indexes (German)
CREATE INDEX IF NOT EXISTS idx_fact_statement_fts
    ON malu$fact USING gin (
        to_tsvector('german', COALESCE(statement_text, subject_id || ' ' || verb_id))
    );

CREATE INDEX IF NOT EXISTS idx_claim_statement_fts
    ON malu$claim USING gin (
        to_tsvector('german', COALESCE(statement_text, subject_id || ' ' || verb_id))
    );

-- Derivation ledger index
CREATE INDEX IF NOT EXISTS idx_derivation_derived_object
    ON malu$derivation_ledger USING btree (derived_object_type, derived_object_id);
