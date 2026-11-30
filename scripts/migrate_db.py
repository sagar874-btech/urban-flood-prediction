"""Create/upgrade versioned schema, with opt-in adoption of unversioned legacy DBs.
Stop all application processes first. No destructive downgrade is performed.
"""
from pathlib import Path
import argparse, json, os, sqlite3, sys
from datetime import datetime, timezone
ROOT = Path(__file__).resolve().parents[1]
os.chdir(ROOT/'backend'); sys.path.insert(0, str(ROOT/'backend'))
from alembic import command
from alembic.config import Config
from sqlalchemy import create_engine, inspect
from app.core.config import get_settings
from app.db.base import Base
from app import models  # register ORM tables

def main():
    p=argparse.ArgumentParser(); p.add_argument('--adopt-legacy',action='store_true'); p.add_argument('--postgres-backup-confirmed',action='store_true'); a=p.parse_args()
    settings=get_settings(); engine=create_engine(settings.database_url); cfg=Config(str(ROOT/'backend'/'alembic.ini'))
    insp=inspect(engine); tables=set(insp.get_table_names()); expected={t.name: sorted(c.name for c in t.columns) for t in Base.metadata.tables.values()}
    baseline=json.loads((ROOT/'backend'/'migrations'/'baseline_columns.json').read_text())
    if tables and settings.is_sqlite:
        path=engine.url.database
        if not path or path==':memory:': raise SystemExit('Persistent SQLite file required for migration')
        backup=Path(path).resolve().with_suffix('.backup-'+datetime.now(timezone.utc).strftime('%Y%m%d%H%M%S%f')+'.db')
        with sqlite3.connect(path) as src, sqlite3.connect(backup) as dest: src.backup(dest)
        print('SQLite backup:',backup)
    elif tables and not a.postgres_backup_confirmed:
        raise SystemExit('Back up PostgreSQL externally before running with --postgres-backup-confirmed')
    if tables and 'alembic_version' not in tables:
        if not a.adopt_legacy: raise SystemExit('Unversioned database: review schema, then rerun with --adopt-legacy')
        def matches(schema):
            return all(name in tables and set(cols).issubset({c['name'] for c in insp.get_columns(name)}) for name,cols in schema.items())
        extras=set(expected)-set(baseline)
        if matches(expected) and "groundsource_reports" in tables:
            command.stamp(cfg,'0004')
        elif matches({k:v for k,v in expected.items() if k != "groundsource_reports"}):
            # Existing create_all deployment already has the additive tables.
            command.stamp(cfg,'0003')
        elif matches(baseline) and not (extras & tables):
            command.stamp(cfg,'0001')
        else:
            raise SystemExit('Partial or incompatible legacy schema. Do not stamp automatically; restore backup or inspect manually.')
        print('Legacy columns checked. Types/constraints and PostGIS extensions still require administrator review.')
    engine.dispose()
    command.upgrade(cfg,'head'); print('Migration completed')
if __name__=='__main__':main()
