-- MaluDB Klinik: Row-Level Security Policies for Multi-Tenant Clinical Data

-- Enable RLS on core tables
ALTER TABLE malu$source_package ENABLE ROW LEVEL SECURITY;
ALTER TABLE malu$claim ENABLE ROW LEVEL SECURITY;
ALTER TABLE malu$fact ENABLE ROW LEVEL SECURITY;
ALTER TABLE malu$episode_object ENABLE ROW LEVEL SECURITY;
ALTER TABLE malu$embedding ENABLE ROW LEVEL SECURITY;

-- Tenant Isolation: Users see only their own schema's data
CREATE POLICY tenant_isolation_source
    ON malu$source_package
    USING (owner_schema = current_user);

CREATE POLICY tenant_isolation_claim
    ON malu$claim
    USING (owner_schema = current_user);

CREATE POLICY tenant_isolation_fact
    ON malu$fact
    USING (owner_schema = current_user);

CREATE POLICY tenant_isolation_episode
    ON malu$episode_object
    USING (owner_schema = current_user);

CREATE POLICY tenant_isolation_embedding
    ON malu$embedding
    USING (owner_schema = current_user);

-- Cross-Tenant Access: Explicitly granted reads for clinical collaboration
-- Example: Notaufnahme reads Radiologie reports for trauma team
CREATE POLICY cross_tenant_read_source
    ON malu$source_package
    FOR SELECT
    USING (
        EXISTS (
            SELECT 1 FROM malu$object_grant
            WHERE from_schema = malu$source_package.owner_schema
              AND to_schema = current_user
              AND object_type = 'source_package'
              AND grant_type = 'read'
        )
        OR malu$source_package.owner_schema = current_user
    );

CREATE POLICY cross_tenant_read_fact
    ON malu$fact
    FOR SELECT
    USING (
        EXISTS (
            SELECT 1 FROM malu$object_grant
            WHERE from_schema = malu$fact.owner_schema
              AND to_schema = current_user
              AND object_type = 'fact'
              AND grant_type = 'read'
        )
        OR malu$fact.owner_schema = current_user
    );

-- Active Memory Pool: Only pool owners and authorized roles
CREATE POLICY pool_access_control
    ON malu$active_memory_pool_entry
    USING (
        EXISTS (
            SELECT 1 FROM malu$active_memory_pool
            WHERE malu$active_memory_pool.pool_id = malu$active_memory_pool_entry.pool_id
              AND (
                  malu$active_memory_pool.owner_schema = current_user
                  OR current_user = ANY(malu$active_memory_pool.authorized_roles)
              )
        )
    );

-- Derivation Ledger: Readable by all authenticated users (provenance transparency)
CREATE POLICY derivation_transparency
    ON malu$derivation_ledger
    FOR SELECT
    USING (true);
