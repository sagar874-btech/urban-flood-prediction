-- FLOODWATCH AI - PostGIS spatial layer.
-- Apply AFTER the application has created its tables (python -m app.db.init_db, or Alembic):
--   psql "$DATABASE_URL" -f database/schema.sql
-- The ORM stores GeoJSON/lat-lon so the app also runs on SQLite; this script adds native geometry columns,
-- GiST indexes and triggers that keep them in sync, enabling ST_* queries (ST_Contains, ST_DWithin, ...).
-- NOT VERIFIED: written without access to a PostgreSQL/PostGIS server.

CREATE EXTENSION IF NOT EXISTS postgis;

ALTER TABLE locations             ADD COLUMN IF NOT EXISTS geom geometry(Point, 4326);
ALTER TABLE historical_flood_events ADD COLUMN IF NOT EXISTS geom geometry(Point, 4326);
ALTER TABLE incidents             ADD COLUMN IF NOT EXISTS geom geometry(Point, 4326);
ALTER TABLE flood_predictions     ADD COLUMN IF NOT EXISTS geom geometry(Point, 4326);
ALTER TABLE weather_observations  ADD COLUMN IF NOT EXISTS geom geometry(Point, 4326);
ALTER TABLE flood_risk_zones      ADD COLUMN IF NOT EXISTS geom geometry(Geometry, 4326);
ALTER TABLE administrative_areas  ADD COLUMN IF NOT EXISTS geom geometry(Geometry, 4326);

CREATE OR REPLACE FUNCTION fw_set_point() RETURNS trigger AS $$
BEGIN
  NEW.geom := ST_SetSRID(ST_MakePoint(NEW.lon, NEW.lat), 4326);
  RETURN NEW;
END $$ LANGUAGE plpgsql;

CREATE OR REPLACE FUNCTION fw_set_geojson() RETURNS trigger AS $$
BEGIN
  IF NEW.geometry IS NOT NULL THEN
    NEW.geom := ST_SetSRID(ST_GeomFromGeoJSON(NEW.geometry::text), 4326);
  END IF;
  RETURN NEW;
END $$ LANGUAGE plpgsql;

DO $$
DECLARE t text;
BEGIN
  FOREACH t IN ARRAY ARRAY['locations','historical_flood_events','incidents','flood_predictions','weather_observations'] LOOP
    EXECUTE format('DROP TRIGGER IF EXISTS trg_%1$s_geom ON %1$s', t);
    EXECUTE format('CREATE TRIGGER trg_%1$s_geom BEFORE INSERT OR UPDATE OF lat, lon ON %1$s FOR EACH ROW EXECUTE FUNCTION fw_set_point()', t);
    EXECUTE format('UPDATE %1$s SET geom = ST_SetSRID(ST_MakePoint(lon, lat), 4326) WHERE geom IS NULL', t);
    EXECUTE format('CREATE INDEX IF NOT EXISTS ix_%1$s_geom ON %1$s USING GIST (geom)', t);
  END LOOP;
  FOREACH t IN ARRAY ARRAY['flood_risk_zones','administrative_areas'] LOOP
    EXECUTE format('DROP TRIGGER IF EXISTS trg_%1$s_geom ON %1$s', t);
    EXECUTE format('CREATE TRIGGER trg_%1$s_geom BEFORE INSERT OR UPDATE OF geometry ON %1$s FOR EACH ROW EXECUTE FUNCTION fw_set_geojson()', t);
    EXECUTE format('UPDATE %1$s SET geom = ST_SetSRID(ST_GeomFromGeoJSON(geometry::text), 4326) WHERE geom IS NULL AND geometry IS NOT NULL', t);
    EXECUTE format('CREATE INDEX IF NOT EXISTS ix_%1$s_geom ON %1$s USING GIST (geom)', t);
  END LOOP;
END $$;

-- Example spatial query: validated incidents inside each flood-risk zone
--   SELECT z.name, count(i.*) FROM flood_risk_zones z
--   JOIN incidents i ON ST_Contains(z.geom, i.geom) AND i.status = 'validated' GROUP BY z.name;
