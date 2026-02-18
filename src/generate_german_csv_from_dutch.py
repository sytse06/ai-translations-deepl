#!/usr/bin/env python3
"""
Generate German CSV from Dutch CSV by replacing /nl URLs with /de URLs.
Keeps the same English metadata (titles, descriptions, alt text).
"""

import csv
import sys
from pathlib import Path


def generate_german_csv(dutch_csv_path: str, output_path: str):
    """Generate German CSV from Dutch CSV."""

    with open(dutch_csv_path, 'r', encoding='utf-8') as f_in:
        reader = csv.DictReader(f_in)

        # Read all rows
        rows = []
        for row in reader:
            # Replace /nl with /de in URL
            german_url = row['URL'].replace('/nl', '/de')

            # Create new row with German URL
            german_row = {
                'URL': german_url,
                'Page Title': row['Page Title'],
                'Meta Description': row['Meta Description'],
                'Image URL': row['Image URL'],
                'Image Alt Text': row['Image Alt Text']
            }
            rows.append(german_row)

    # Write German CSV
    with open(output_path, 'w', encoding='utf-8', newline='') as f_out:
        fieldnames = ['URL', 'Page Title', 'Meta Description', 'Image URL', 'Image Alt Text']
        writer = csv.DictWriter(f_out, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(rows)

    print(f"✅ German CSV generated: {output_path}")
    print(f"📊 Total rows: {len(rows)}")


if __name__ == '__main__':
    if len(sys.argv) != 3:
        print("Usage: python generate_german_csv_from_dutch.py <dutch_csv> <output_csv>")
        sys.exit(1)

    dutch_csv = sys.argv[1]
    output_csv = sys.argv[2]

    generate_german_csv(dutch_csv, output_csv)
