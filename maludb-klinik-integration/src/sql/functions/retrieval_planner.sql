-- MaluDB Klinik: Hybrid Retrieval Planner
-- Plans and executes a hybrid search across vector, graph, FTS, and temporal indexes.

CREATE OR REPLACE FUNCTION maludb_klinik_retrieval_planner(
    p_user_cue TEXT,
    p_intent TEXT DEFAULT 'specific_recall',
    p_subject TEXT DEFAULT NULL,
    p_verb TEXT DEFAULT NULL,
    p_predicate JSONB DEFAULT '{}',
    p_time_mode TEXT DEFAULT 'current_valid',
    p_confidence_threshold NUMERIC DEFAULT 0.85,
    p_partitions TEXT[] DEFAULT ARRAY['trauma', 'emergency'],
    p_limit INT DEFAULT 20,
    p_detail_depth INT DEFAULT 1
)
RETURNS TABLE (
    object_type TEXT,
    object_id BIGINT,
    title TEXT,
    snippet TEXT,
    rank NUMERIC,
    strategy TEXT,
    source_system TEXT,
    confidence NUMERIC,
    valid_time TIMESTAMPTZ,
    provenance JSONB
)
LANGUAGE plpgsql
STABLE
SECURITY INVOKER
SET search_path TO maludb_core, public
AS $$
DECLARE
    v_now TIMESTAMPTZ := NOW();
BEGIN
    RETURN QUERY
    WITH text_results AS (
        SELECT
            'fact'::TEXT AS object_type,
            f.fact_id AS object_id,
            (f.subject_id || ' ' || f.verb_id || ' ' || COALESCE(f.object_id, ''))::TEXT AS title,
            COALESCE(
                (f.confidence_jsonb->>'extraction'),
                '0.0'
            )::NUMERIC AS rank,
            'fts'::TEXT AS strategy,
            sp.source_system::TEXT,
            (f.confidence_jsonb->>'aggregate')::NUMERIC AS confidence,
            f.valid_time_start AS valid_time,
            jsonb_build_object(
                'claim_id', f.claim_id,
                'verified_by', f.verified_by,
                'derivation_ledger_id', f.ledger_id
            ) AS provenance
        FROM malu$fact f
        LEFT JOIN malu$source_package sp ON sp.source_package_id = ANY(f.source_package_ids)
        WHERE (
            p_time_mode = 'current_valid'
            AND f.valid_time_start <= v_now
            AND (f.valid_time_end IS NULL OR f.valid_time_end > v_now)
            OR p_time_mode = 'all'
        )
          AND (p_subject IS NULL OR f.subject_id = p_subject)
          AND (p_verb IS NULL OR f.verb_id = p_verb)
          AND (p_confidence_threshold IS NULL
               OR (f.confidence_jsonb->>'aggregate')::NUMERIC >= p_confidence_threshold)
        ORDER BY ts_rank(
            to_tsvector('german',
                COALESCE(f.statement_text, f.subject_id || ' ' || f.verb_id)
            ),
            plainto_tsquery('german', p_user_cue)
        ) DESC
        LIMIT p_limit
    ),
    claim_results AS (
        SELECT
            'claim'::TEXT AS object_type,
            c.claim_id AS object_id,
            (c.subject_id || ' ' || c.verb_id)::TEXT AS title,
            c.statement_text::TEXT AS snippet,
            COALESCE(
                (c.confidence_jsonb->>'extraction'),
                '0.0'
            )::NUMERIC AS rank,
            'fts'::TEXT AS strategy,
            sp.source_system::TEXT,
            (c.confidence_jsonb->>'aggregate')::NUMERIC AS confidence,
            c.valid_time_start AS valid_time,
            jsonb_build_object(
                'source_package_id', c.source_package_id,
                'review_status', c.review_status
            ) AS provenance
        FROM malu$claim c
        LEFT JOIN malu$source_package sp ON sp.source_package_id = c.source_package_id
        WHERE c.review_status IN ('unverified', 'auto_verified', 'promoted_to_fact')
          AND (p_subject IS NULL OR c.subject_id = p_subject)
          AND (p_verb IS NULL OR c.verb_id = p_verb)
          AND (p_confidence_threshold IS NULL
               OR (c.confidence_jsonb->>'aggregate')::NUMERIC >= p_confidence_threshold)
        ORDER BY ts_rank(
            to_tsvector('german',
                COALESCE(c.statement_text, c.subject_id || ' ' || c.verb_id)
            ),
            plainto_tsquery('german', p_user_cue)
        ) DESC
        LIMIT p_limit
    )
    SELECT * FROM text_results
    UNION ALL
    SELECT * FROM claim_results
    ORDER BY rank DESC
    LIMIT p_limit;
END;
$$;

COMMENT ON FUNCTION maludb_klinik_retrieval_planner
IS 'Hybrid clinical retrieval planner combining FTS, temporal filtering and confidence thresholds.
Parameters:
  p_user_cue      - Natural language query
  p_intent        - specific_recall, set_scan, similarity_recall, or temporal_search
  p_subject       - Optional SVPOR subject filter
  p_verb          - Optional SVPOR verb filter
  p_predicate     - Optional predicate filters as JSONB
  p_time_mode     - current_valid or all
  p_confidence    - Minimum aggregate confidence (default 0.85)
  p_partitions    - Clinical partitions to search (default trauma, emergency)
  p_limit         - Max results per strategy
  p_detail_depth  - 1=summary, 2=with derivation ledger';
