-- MaluDB Klinik: Tenant Roles Configuration
-- Creates clinical tenant schemas, roles, and cross-tenant grants.

-- Create clinical department roles
DO $$
BEGIN
    IF NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'klinik_notaufnahme') THEN
        CREATE ROLE klinik_notaufnahme LOGIN;
    END IF;
    IF NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'klinik_radiologie') THEN
        CREATE ROLE klinik_radiologie LOGIN;
    END IF;
    IF NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'klinik_chirurgie') THEN
        CREATE ROLE klinik_chirurgie LOGIN;
    END IF;
    IF NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'klinik_labor') THEN
        CREATE ROLE klinik_labor LOGIN;
    END IF;
    IF NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'klinik_op') THEN
        CREATE ROLE klinik_op LOGIN;
    END IF;
    IF NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'klinik_pflege') THEN
        CREATE ROLE klinik_pflege LOGIN;
    END IF;
    IF NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'klinik_qm') THEN
        CREATE ROLE klinik_qm LOGIN;
    END IF;
    IF NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'klinik_pathologie') THEN
        CREATE ROLE klinik_pathologie LOGIN;
    END IF;
END $$;

-- Grant base MaluDB privileges
GRANT maludb_user TO klinik_notaufnahme;
GRANT maludb_user TO klinik_radiologie;
GRANT maludb_user TO klinik_chirurgie;
GRANT maludb_user TO klinik_labor;
GRANT maludb_user TO klinik_op;
GRANT maludb_user TO klinik_pflege;
GRANT maludb_user TO klinik_pathologie;
GRANT maludb_memory_auditor TO klinik_qm;

-- Create tenant schemas
CREATE SCHEMA IF NOT EXISTS notaufnahme AUTHORIZATION klinik_notaufnahme;
CREATE SCHEMA IF NOT EXISTS radiologie AUTHORIZATION klinik_radiologie;
CREATE SCHEMA IF NOT EXISTS chirurgie AUTHORIZATION klinik_chirurgie;
CREATE SCHEMA IF NOT EXISTS labor AUTHORIZATION klinik_labor;
CREATE SCHEMA IF NOT EXISTS op_management AUTHORIZATION klinik_op;
CREATE SCHEMA IF NOT EXISTS pflege AUTHORIZATION klinik_pflege;
CREATE SCHEMA IF NOT EXISTS pathologie AUTHORIZATION klinik_pathologie;
CREATE SCHEMA IF NOT EXISTS qm_forschung AUTHORIZATION klinik_qm;

-- Set search paths
ALTER ROLE klinik_notaufnahme SET search_path TO notaufnahme, maludb_core, public;
ALTER ROLE klinik_radiologie SET search_path TO radiologie, maludb_core, public;
ALTER ROLE klinik_chirurgie SET search_path TO chirurgie, maludb_core, public;
ALTER ROLE klinik_labor SET search_path TO labor, maludb_core, public;
ALTER ROLE klinik_op SET search_path TO op_management, maludb_core, public;
ALTER ROLE klinik_pflege SET search_path TO pflege, maludb_core, public;
ALTER ROLE klinik_pathologie SET search_path TO pathologie, maludb_core, public;
ALTER ROLE klinik_qm SET search_path TO qm_forschung, maludb_core, public;

-- Enable memory facades for each tenant
SELECT * FROM maludb_core.enable_memory_schema('notaufnahme');
SELECT * FROM maludb_core.enable_memory_schema('radiologie');
SELECT * FROM maludb_core.enable_memory_schema('chirurgie');
SELECT * FROM maludb_core.enable_memory_schema('labor');
SELECT * FROM maludb_core.enable_memory_schema('op_management');
SELECT * FROM maludb_core.enable_memory_schema('pflege');
SELECT * FROM maludb_core.enable_memory_schema('pathologie');
SELECT * FROM maludb_core.enable_memory_schema('qm_forschung');

-- Cross-tenant grants for clinical collaboration
-- Trauma team in ER needs radiology findings
INSERT INTO malu$object_grant (from_schema, to_schema, object_type, grant_type, granted_by, granted_at)
VALUES
    ('radiologie', 'notaufnahme', 'source_package', 'read', 'klinik_admin', NOW()),
    ('radiologie', 'chirurgie', 'source_package', 'read', 'klinik_admin', NOW()),
    ('radiologie', 'chirurgie', 'fact', 'read', 'klinik_admin', NOW()),
    ('labor', 'notaufnahme', 'fact', 'read', 'klinik_admin', NOW()),
    ('labor', 'chirurgie', 'fact', 'read', 'klinik_admin', NOW()),
    ('labor', 'op_management', 'fact', 'read', 'klinik_admin', NOW()),
    ('pathologie', 'chirurgie', 'source_package', 'read', 'klinik_admin', NOW()),
    ('chirurgie', 'notaufnahme', 'fact', 'read', 'klinik_admin', NOW())
ON CONFLICT DO NOTHING;
