-- MaluDB Klinik: Episode Summary Function
-- Returns a structured summary of a clinical episode with facts, sources, and confidence.
-- Security: SECURITY INVOKER ensures RLS applies. Explicit search_path prevents injection.

CREATE OR REPLACE FUNCTION maludb_klinik_episode_summary(
    p_fall_nr TEXT,
    p_time_mode TEXT DEFAULT 'current_valid',
    p_detail_depth INT DEFAULT 1
)
RETURNS TABLE (
    episode_id BIGINT,
    episode_name TEXT,
    event_time TIMESTAMPTZ,
    episode_type TEXT,
    facts JSONB,
    sources JSONB,
    claims JSONB,
    confidence NUMERIC,
    security_labels JSONB
)
LANGUAGE plpgsql
STABLE
SECURITY INVOKER
SET search_path TO maludb_core, public
AS $$
DECLARE
    v_episode alias for $0;
    v_now TIMESTAMPTZ := NOW();
BEGIN
    IF NOT EXISTS (
        SELECT 1 FROM malu$object_grant
        WHERE to_schema = current_user
          AND (object_id IS NULL OR object_id = (
              SELECT episode_id FROM malu$episode_object
              WHERE episode_name = 'Polytrauma_' || p_fall_nr
              LIMIT 1
          ))
    ) THEN
        RAISE EXCEPTION 'Unauthorized: User % cannot access episode %', current_user, p_fall_nr;
    END IF;

    RETURN QUERY
    WITH episode AS (
        SELECT
            eo.episode_id,
            eo.episode_name,
            eo.event_time,
            eo.episode_type,
            eo.fact_ids,
            eo.source_package_ids,
            eo.claim_ids,
            eo.security_labels
        FROM malu$episode_object eo
        WHERE eo.episode_name = 'Polytrauma_' || p_fall_nr
          AND (
              p_time_mode = 'current_valid' AND eo.valid_time_start <= v_now
              AND (eo.valid_time_end IS NULL OR eo.valid_time_end > v_now)
              OR p_time_mode = 'all'
          )
        ORDER BY eo.transaction_time_start DESC
        LIMIT 1
    )
    SELECT
        e.episode_id,
        e.episode_name,
        e.event_time,
        e.episode_type,
        (
            SELECT jsonb_agg(
                jsonb_build_object(
                    'fact_id', f.fact_id,
                    'subject', f.subject_id,
                    'verb', f.verb_id,
                    'predicate', f.predicate_jsonb,
                    'object', f.object_id,
                    'confidence', f.confidence_jsonb,
                    'verified_by', f.verified_by,
                    'valid_time_start', f.valid_time_start,
                    'valid_time_end', f.valid_time_end
                )
            )
            FROM malu$fact f
            WHERE f.fact_id = ANY(e.fact_ids)
              AND (
                  p_time_mode = 'current_valid' AND f.valid_time_start <= v_now
                  AND (f.valid_time_end IS NULL OR f.valid_time_end > v_now)
                  OR p_time_mode = 'all'
              )
        ) AS facts,
        (
            SELECT jsonb_agg(
                jsonb_build_object(
                    'source_package_id', sp.source_package_id,
                    'source_system', sp.source_system,
                    'source_type', sp.source_type,
                    'source_time', sp.source_time,
                    'source_reference', sp.source_reference
                )
            )
            FROM malu$source_package sp
            WHERE sp.source_package_id = ANY(e.source_package_ids)
        ) AS sources,
        (
            SELECT jsonb_agg(
                jsonb_build_object(
                    'claim_id', c.claim_id,
                    'subject', c.subject_id,
                    'verb', c.verb_id,
                    'predicate', c.predicate_jsonb,
                    'review_status', c.review_status,
                    'confidence', c.confidence_jsonb
                )
            )
            FROM malu$claim c
            WHERE c.claim_id = ANY(e.claim_ids)
        ) AS claims,
        (
            SELECT COALESCE(
                AVG((f.confidence_jsonb->>'aggregate')::NUMERIC), 0.0
            )
            FROM malu$fact f
            WHERE f.fact_id = ANY(e.fact_ids)
        ) AS confidence,
        e.security_labels
    FROM episode e;
END;
$$;

COMMENT ON FUNCTION maludb_klinik_episode_summary(TEXT, TEXT, INT) IS
'Returns a structured clinical episode summary with facts, sources, and claims.
Parameters:
  p_fall_nr     - Clinical case number (e.g. M20260702001)
  p_time_mode   - current_valid (default) or all
  p_detail_depth - 1=summary, 2=with provenance';
