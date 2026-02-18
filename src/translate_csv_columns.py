"""
Batch translate specific columns in a CSV file using DeepL API.

This script reads a CSV file, translates specified columns from a source language
to a target language, and outputs a new CSV with the translated columns.
"""

import csv
import logging
import argparse
from pathlib import Path
from typing import List, Optional
from tqdm import tqdm

from poc_deepl_translations.src.translator import translate_text

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


def translate_csv_columns(
    input_csv_path: str,
    output_csv_path: str,
    columns_to_translate: List[str],
    target_lang: str,
    source_lang: str = "NL",
    context: Optional[str] = None,
    formality: str = "prefer_more",
    glossary_id: Optional[str] = None,
    skip_empty: bool = True
) -> None:
    """
    Translate specified columns in a CSV file.

    Args:
        input_csv_path: Path to input CSV file
        output_csv_path: Path to output CSV file
        columns_to_translate: List of column names to translate
        target_lang: Target language code (e.g., 'DE', 'FR', 'ES')
        source_lang: Source language code (default: 'NL')
        context: Additional context for translation quality
        formality: Formality level ('prefer_more' or 'prefer_less')
        glossary_id: Optional DeepL glossary ID
        skip_empty: Skip translation of empty cells
    """
    input_path = Path(input_csv_path)
    output_path = Path(output_csv_path)

    if not input_path.exists():
        logger.error(f"Input file not found: {input_csv_path}")
        return

    logger.info(f"Reading CSV from: {input_csv_path}")
    logger.info(f"Translating columns: {columns_to_translate}")
    logger.info(f"Target language: {target_lang}, Source language: {source_lang}")

    # Read the CSV
    with open(input_path, 'r', encoding='utf-8') as f:
        reader = csv.DictReader(f)
        fieldnames = reader.fieldnames
        rows = list(reader)

    if not fieldnames:
        logger.error("CSV file has no headers")
        return

    # Validate columns exist
    for col in columns_to_translate:
        if col not in fieldnames:
            logger.error(f"Column '{col}' not found in CSV. Available columns: {fieldnames}")
            return

    # Create new fieldnames with translated column suffixes
    new_fieldnames = list(fieldnames)
    for col in columns_to_translate:
        new_col_name = f"{col} ({target_lang})"
        new_fieldnames.append(new_col_name)

    logger.info(f"Processing {len(rows)} rows...")

    # Translate rows
    translated_rows = []
    translation_cache = {}  # Cache to avoid translating duplicate content

    for row in tqdm(rows, desc="Translating rows"):
        new_row = row.copy()

        for col in columns_to_translate:
            original_text = row.get(col, "").strip()

            # Skip empty cells if configured
            if skip_empty and not original_text:
                new_row[f"{col} ({target_lang})"] = ""
                continue

            # Check cache for duplicate translations
            cache_key = f"{col}:{original_text}"
            if cache_key in translation_cache:
                translated_text = translation_cache[cache_key]
                logger.debug(f"Using cached translation for: {original_text[:50]}...")
            else:
                # Translate using DeepL
                try:
                    result = translate_text(
                        text=original_text,
                        target_lang=target_lang,
                        source_lang=source_lang,
                        context=context,
                        formality=formality,
                        glossary_id=glossary_id
                    )

                    if result and 'translations' in result and len(result['translations']) > 0:
                        translated_text = result['translations'][0]['text']
                        translation_cache[cache_key] = translated_text
                    else:
                        logger.warning(f"Translation failed for: {original_text[:50]}...")
                        translated_text = original_text  # Fallback to original

                except Exception as e:
                    logger.error(f"Error translating '{original_text[:50]}...': {e}")
                    translated_text = original_text  # Fallback to original

            new_row[f"{col} ({target_lang})"] = translated_text

        translated_rows.append(new_row)

    # Write the output CSV
    logger.info(f"Writing translated CSV to: {output_csv_path}")
    with open(output_path, 'w', encoding='utf-8', newline='') as f:
        writer = csv.DictWriter(f, fieldnames=new_fieldnames)
        writer.writeheader()
        writer.writerows(translated_rows)

    logger.info(f"Translation complete! {len(translated_rows)} rows written.")
    logger.info(f"Unique translations: {len(translation_cache)}")


def main():
    parser = argparse.ArgumentParser(
        description="Batch translate CSV columns using DeepL API"
    )
    parser.add_argument(
        "-i", "--input",
        required=True,
        help="Input CSV file path"
    )
    parser.add_argument(
        "-o", "--output",
        required=True,
        help="Output CSV file path"
    )
    parser.add_argument(
        "-c", "--columns",
        required=True,
        nargs='+',
        help="Column names to translate (space-separated)"
    )
    parser.add_argument(
        "-t", "--target-lang",
        required=True,
        help="Target language code (e.g., DE, FR, ES)"
    )
    parser.add_argument(
        "-s", "--source-lang",
        default="NL",
        help="Source language code (default: NL)"
    )
    parser.add_argument(
        "--context",
        default=None,
        help="Additional context for translation quality"
    )
    parser.add_argument(
        "--formality",
        default="prefer_more",
        choices=["prefer_more", "prefer_less"],
        help="Formality level (default: prefer_more)"
    )
    parser.add_argument(
        "--glossary-id",
        default=None,
        help="DeepL glossary ID for consistent terminology"
    )
    parser.add_argument(
        "--skip-empty",
        action="store_true",
        default=True,
        help="Skip translation of empty cells (default: True)"
    )

    args = parser.parse_args()

    translate_csv_columns(
        input_csv_path=args.input,
        output_csv_path=args.output,
        columns_to_translate=args.columns,
        target_lang=args.target_lang,
        source_lang=args.source_lang,
        context=args.context,
        formality=args.formality,
        glossary_id=args.glossary_id,
        skip_empty=args.skip_empty
    )


if __name__ == "__main__":
    main()
