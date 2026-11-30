-- Idempotent reference data. Full sample data (zones, rules, sample incidents) is seeded by `python -m app.db.init_db`,
-- which labels every sample row (is_sample = true). Use this file only to bootstrap roles and data-source rows by hand.
INSERT INTO roles (name, permissions, created_at) SELECT 'admin', '["*"]', now() WHERE NOT EXISTS (SELECT 1 FROM roles WHERE name = 'admin');
INSERT INTO roles (name, permissions, created_at) SELECT 'moderator', '["incident:moderate","alert:ack"]', now() WHERE NOT EXISTS (SELECT 1 FROM roles WHERE name = 'moderator');
INSERT INTO roles (name, permissions, created_at) SELECT 'citizen', '["incident:create"]', now() WHERE NOT EXISTS (SELECT 1 FROM roles WHERE name = 'citizen');
INSERT INTO data_sources ("key", name, kind, license, attribution, status, created_at)
SELECT 'official-alerts', 'Official warnings (IMD / KSNDMC)', 'live_api', NULL, 'NOT INTEGRATED', 'not_integrated', now()
WHERE NOT EXISTS (SELECT 1 FROM data_sources WHERE "key" = 'official-alerts');
