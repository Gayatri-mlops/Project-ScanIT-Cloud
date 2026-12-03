"""One-command check that ScanIT's active database contains the user's data."""
from pathlib import Path
import sqlite3
import sys

BACKEND = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BACKEND))
from app.allergens.data import group_to_keys  # noqa: E402
from app import config  # noqa: E402


def main():
    # SQLite path is stable by default; an overridden URL can be inspected too.
    db_url = config.DATABASE_URL
    if not db_url.startswith('sqlite:///'):
        raise RuntimeError('This audit script currently supports SQLite only')
    db_path = Path(db_url[len('sqlite:///'):])
    if not db_path.exists():
        raise FileNotFoundError(f'Active database missing: {db_path}')
    with sqlite3.connect(db_path) as conn:
        integrity = conn.execute('PRAGMA integrity_check').fetchone()[0]
        tables = {x[0] for x in conn.execute("SELECT name FROM sqlite_master WHERE type='table'")}
        required = {'users', 'profiles', 'scans', 'label_corrections', 'allergen_reference'}
        missing = required - tables
        if missing:
            raise RuntimeError(f'Missing tables: {sorted(missing)}')
        columns = [x[1] for x in conn.execute('PRAGMA table_info(allergen_reference)')]
        rows = conn.execute('SELECT ingredient_alias,allergen_group,review_status FROM allergen_reference').fetchall()
        mapped = sum(bool(group_to_keys(group)) for _, group, _ in rows)
        keys = {key for _, group, _ in rows for key in group_to_keys(group)}
        print(f'Database: {db_path}')
        print(f'SQLite integrity: {integrity}')
        print(f'Allergen reference columns: {len(columns)}')
        print(f'Reference entries: {len(rows)}')
        print(f'Unique ingredient aliases: {len({alias.strip().casefold() for alias, _, _ in rows})}')
        print(f'Original reference groups: {len({group for _, group, _ in rows})}')
        print(f'Selectable profile categories: {len(keys)}')
        print(f'Rows mapped to specific categories: {mapped}')
        print(f'Broad/context-dependent rows held for manual review: {len(rows) - mapped}')
        print(f'Expert-reviewed entries: {sum("unverified" not in (status or "").casefold() for _, _, status in rows)}')
        for table in ('users', 'profiles', 'scans', 'label_corrections'):
            print(f'{table}: {conn.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0]} rows')
        assert integrity == 'ok' and len(columns) == 16 and len(rows) == 1567
        assert mapped == 1284 and len(keys) == 109
        print('PASS: active app database contains the merged reference table and operational tables.')


if __name__ == '__main__':
    main()
