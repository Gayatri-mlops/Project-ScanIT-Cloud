"""Create/import the supplied allergen_reference table without deleting app data.

Run from any directory:
    python backend/scripts/bootstrap_reference_db.py

This is useful after cloning a Git repository because *.db is gitignored.
Existing users, profiles, scans and Label Error Memory are never overwritten.
"""
from __future__ import annotations
import csv
import sqlite3
import sys
from pathlib import Path

BACKEND = Path(__file__).resolve().parents[1]
DB = Path(sys.argv[1]).resolve() if len(sys.argv) > 1 else BACKEND / 'scanit.db'
SOURCE = BACKEND / 'allergen_reference_source.csv'
COLUMNS = [
    'ingredient_alias', 'allergen_group', 'evidence_tier', 'matching_type',
    'suggested_handling', 'review_status', 'jurisdiction', 'starting_reference',
    'curation_note', 'possible_symptoms', 'anaphylaxis_possible', 'reaction_notes',
    'reaction_category', 'symptom_evidence_status',
]
CSV_NAMES = [
    'Ingredient / alias', 'Allergen group', 'Regulatory / evidence tier',
    'Matching type', 'Suggested detection handling', 'Review status',
    'Jurisdiction', 'Starting reference', 'Curation note', 'possible_symptoms',
    'anaphylaxis_possible', 'reaction_notes', 'reaction_category',
    'symptom_evidence_status',
]


def main():
    DB.parent.mkdir(parents=True, exist_ok=True)
    with sqlite3.connect(DB) as conn:
        conn.execute('CREATE TABLE IF NOT EXISTS allergen_reference ('
                     'id INTEGER PRIMARY KEY AUTOINCREMENT, source_row INTEGER, '
                     + ', '.join(f'{name} TEXT' for name in COLUMNS) + ')')
        count = conn.execute('SELECT COUNT(*) FROM allergen_reference').fetchone()[0]
        if count:
            print(f'Existing reference table retained ({count} rows). No changes made: {DB}')
            return
        with SOURCE.open(encoding='utf-8-sig', newline='') as handle:
            rows = list(csv.DictReader(handle))
        if len(rows) != 1567:
            raise ValueError(f'Unexpected source row count: {len(rows)}; expected 1567')
        values = [(i + 2, *[row.get(name, '') for name in CSV_NAMES])
                  for i, row in enumerate(rows)]
        cols = ', '.join(['source_row'] + COLUMNS)
        marks = ', '.join('?' for _ in range(len(COLUMNS) + 1))
        conn.executemany(f'INSERT INTO allergen_reference ({cols}) VALUES ({marks})', values)
        conn.commit()
        assert conn.execute('SELECT COUNT(*) FROM allergen_reference').fetchone()[0] == 1567
        print(f'Imported 1,567 reference rows from CSV into {DB}. Existing app tables preserved.')


if __name__ == '__main__':
    main()
