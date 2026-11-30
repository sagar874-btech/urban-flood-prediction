"""Safe online SQLite backup or offline restore to a NEW file. Never overwrites source."""
from pathlib import Path
import sqlite3, argparse

def copy_db(source, target):
    source=Path(source).resolve();target=Path(target).resolve()
    if not source.is_file() or target.exists() or source==target: raise ValueError('Existing source and NEW destination required')
    target.parent.mkdir(parents=True,exist_ok=True)
    # exclusive creation prevents overwriting a concurrent destination
    with target.open('xb'): pass
    try:
        with sqlite3.connect(source.as_uri()+'?mode=ro',uri=True) as src, sqlite3.connect(target) as dest:
            src.backup(dest)
            if dest.execute('PRAGMA integrity_check').fetchone()[0]!='ok': raise ValueError('Integrity check failed')
    except BaseException:
        target.unlink(missing_ok=True);raise
    return target
if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('source');p.add_argument('destination');a=p.parse_args();print(copy_db(a.source,a.destination))
