#!/usr/bin/env python3
"""
File translation processor - coordinates file reading, column detection,
translation, and output generation.

Main workflow:
1. Load file(s) using FileConverter
2. Detect translatable columns using ColumnDetector
3. Parse user prompt using PromptParser
4. Confirm columns and languages with user
5. Translate selected columns using DeepL
6. Generate output files (separate per target language)
"""

import pandas as pd
from pathlib import Path
from typing import List, Dict, Optional, Tuple
from dataclasses import dataclass
import logging
from tqdm import tqdm
import time

from poc_deepl_translations.src.file_converter import FileConverter, ColumnDetector
from poc_deepl_translations.src.prompt_parser import PromptParser, TranslationRequest
from poc_deepl_translations.src.translator import translate_text

logger = logging.getLogger(__name__)


@dataclass
class FileTranslationResult:
    """Result of translating a single file."""
    input_file: str
    output_files: List[str]  # One per target language
    columns_translated: List[str]
    target_languages: List[str]
    total_translations: int
    duration_seconds: float
    errors: List[str] = None


class FileTranslationProcessor:
    """Processor for translating files with multiple formats."""

    def __init__(
        self,
        glossary_id: Optional[str] = None,
        rate_limit_delay: float = 2.0
    ):
        """
        Initialize processor.

        Args:
            glossary_id: Optional DeepL glossary ID
            rate_limit_delay: Seconds to wait between translations (default: 2.0)
        """
        self.glossary_id = glossary_id
        self.rate_limit_delay = rate_limit_delay

    def load_and_detect(
        self, file_path: str
    ) -> Tuple[pd.DataFrame, Dict[str, dict]]:
        """
        Load file and detect translatable columns.

        Args:
            file_path: Path to file

        Returns:
            (DataFrame, column_detection_dict)
        """
        logger.info(f"Loading file: {file_path}")

        # Load file
        df = FileConverter.read_file(file_path)

        # Detect translatable columns
        detection = ColumnDetector.detect_translatable_columns(df)

        logger.info(f"Detected {sum(1 for m in detection.values() if m['translatable'])} translatable columns")

        return df, detection

    def translate_dataframe(
        self,
        df: pd.DataFrame,
        columns: List[str],
        target_lang: str,
        source_lang: str = "EN",
        formality: str = "default",
        context: Optional[str] = None,
        progress_callback: Optional[callable] = None
    ) -> pd.DataFrame:
        """
        Translate specified columns in a DataFrame.

        Args:
            df: Input DataFrame
            columns: List of column names to translate
            target_lang: Target language code (NL, DE, etc.)
            source_lang: Source language code (default: EN)
            formality: Formality level (default, more, less)
            context: Optional context for DeepL
            progress_callback: Optional callback(current, total, message) for progress

        Returns:
            DataFrame with new translated columns
        """
        df_copy = df.copy()

        # Translation cache to avoid duplicates
        translation_cache = {}
        total_translations = 0

        for col in columns:
            if col not in df.columns:
                logger.warning(f"Column '{col}' not found in DataFrame, skipping")
                continue

            logger.info(f"Translating column '{col}' to {target_lang}")

            new_col_name = f"{col} ({target_lang})"
            translated_values = []

            for idx, value in enumerate(df[col]):
                # Update progress
                if progress_callback:
                    progress_callback(
                        idx + 1,
                        len(df),
                        f"Translating '{col}' to {target_lang}: {idx + 1}/{len(df)}"
                    )

                # Skip empty/null values
                if pd.isna(value) or str(value).strip() == '':
                    translated_values.append('')
                    continue

                text = str(value)

                # Check cache
                cache_key = (text, target_lang)
                if cache_key in translation_cache:
                    translated_values.append(translation_cache[cache_key])
                    continue

                # Translate
                try:
                    translated = translate_text(
                        text=text,
                        target_lang=target_lang,
                        source_lang=source_lang,
                        context=context,
                        formality=formality,
                        glossary_id=self.glossary_id
                    )

                    translated_values.append(translated)
                    translation_cache[cache_key] = translated
                    total_translations += 1

                    # Rate limiting
                    time.sleep(self.rate_limit_delay)

                except Exception as e:
                    logger.error(f"Translation error for '{text[:50]}...': {e}")
                    translated_values.append(f"[ERROR: {str(e)}]")

            # Add translated column
            df_copy[new_col_name] = translated_values

            logger.info(f"✓ Translated column '{col}' ({total_translations} unique translations)")

        return df_copy

    def save_dataframe(
        self,
        df: pd.DataFrame,
        original_file: str,
        target_lang: str,
        output_dir: Optional[str] = None
    ) -> str:
        """
        Save translated DataFrame to file.

        Output filename format:
        - CSV: original_name_translated_DE.csv
        - Excel: original_name_translated_DE.xlsx
        - TXT: original_name_translated_DE.txt

        Args:
            df: DataFrame to save
            original_file: Original input file path
            target_lang: Target language code
            output_dir: Optional output directory (default: same as input)

        Returns:
            Path to output file
        """
        original_path = Path(original_file)
        original_stem = original_path.stem
        original_suffix = original_path.suffix

        # Determine output filename
        output_filename = f"{original_stem}_translated_{target_lang}{original_suffix}"

        if output_dir:
            output_path = Path(output_dir) / output_filename
        else:
            output_path = original_path.parent / output_filename

        # Save based on format
        if original_suffix.lower() == '.csv':
            df.to_csv(output_path, index=False, encoding='utf-8')
        elif original_suffix.lower() in ['.xlsx', '.xls']:
            df.to_excel(output_path, index=False, engine='openpyxl')
        elif original_suffix.lower() == '.txt':
            # For TXT files, write translated text column
            if 'text' in df.columns:
                text_cols = [col for col in df.columns if 'text' in col.lower()]
                with open(output_path, 'w', encoding='utf-8') as f:
                    for col in text_cols:
                        f.write(df[col].fillna('').astype(str).str.cat(sep='\n'))
                        f.write('\n')
            else:
                df.to_csv(output_path, index=False, encoding='utf-8')
        else:
            # Fallback to CSV
            df.to_csv(output_path, index=False, encoding='utf-8')

        logger.info(f"✓ Saved output: {output_path}")
        return str(output_path)

    def process_file(
        self,
        file_path: str,
        prompt: str,
        selected_columns: Optional[List[str]] = None,
        selected_languages: Optional[List[str]] = None,
        formality: str = "default",
        context: Optional[str] = None,
        output_dir: Optional[str] = None,
        progress_callback: Optional[callable] = None
    ) -> FileTranslationResult:
        """
        Process a single file translation request.

        Args:
            file_path: Path to input file
            prompt: Natural language translation instruction
            selected_columns: Optional override for columns (if None, uses prompt)
            selected_languages: Optional override for languages (if None, uses prompt)
            formality: Formality level (default, more, less)
            context: Optional context for DeepL
            output_dir: Optional output directory
            progress_callback: Optional callback(current, total, message)

        Returns:
            FileTranslationResult with output files and statistics
        """
        start_time = time.time()
        errors = []

        try:
            # Load and detect
            df, detection = self.load_and_detect(file_path)

            # Parse prompt
            request = PromptParser.parse(
                prompt,
                available_columns=list(df.columns)
            )

            # Use overrides if provided
            target_languages = selected_languages or request.target_languages
            source_language = request.source_language or "EN"

            # Determine columns to translate
            if selected_columns:
                columns_to_translate = selected_columns
            elif request.columns:
                columns_to_translate = request.columns
            elif request.all_columns:
                columns_to_translate = ColumnDetector.get_translatable_column_names(df)
            else:
                # Default: all translatable columns
                columns_to_translate = ColumnDetector.get_translatable_column_names(df)

            if not columns_to_translate:
                raise ValueError("No columns to translate")

            if not target_languages:
                raise ValueError("No target languages specified")

            logger.info(f"Translating columns: {columns_to_translate}")
            logger.info(f"Target languages: {target_languages}")

            # Translate for each target language
            output_files = []
            total_translations = 0

            for target_lang in target_languages:
                logger.info(f"\n=== Translating to {target_lang} ===")

                # Translate
                df_translated = self.translate_dataframe(
                    df=df,
                    columns=columns_to_translate,
                    target_lang=target_lang,
                    source_lang=source_language,
                    formality=formality,
                    context=context,
                    progress_callback=progress_callback
                )

                # Save
                output_file = self.save_dataframe(
                    df_translated,
                    file_path,
                    target_lang,
                    output_dir
                )
                output_files.append(output_file)

                # Count translations
                for col in columns_to_translate:
                    new_col = f"{col} ({target_lang})"
                    if new_col in df_translated.columns:
                        non_empty = df_translated[new_col].astype(str).str.strip().str.len() > 0
                        total_translations += non_empty.sum()

            duration = time.time() - start_time

            return FileTranslationResult(
                input_file=file_path,
                output_files=output_files,
                columns_translated=columns_to_translate,
                target_languages=target_languages,
                total_translations=total_translations,
                duration_seconds=duration,
                errors=errors if errors else None
            )

        except Exception as e:
            logger.error(f"Error processing file {file_path}: {e}")
            errors.append(str(e))
            duration = time.time() - start_time

            return FileTranslationResult(
                input_file=file_path,
                output_files=[],
                columns_translated=[],
                target_languages=[],
                total_translations=0,
                duration_seconds=duration,
                errors=errors
            )

    def process_multiple_files(
        self,
        file_paths: List[str],
        prompt: str,
        selected_columns: Optional[List[str]] = None,
        selected_languages: Optional[List[str]] = None,
        formality: str = "default",
        context: Optional[str] = None,
        output_dir: Optional[str] = None,
        progress_callback: Optional[callable] = None
    ) -> List[FileTranslationResult]:
        """
        Process multiple file translation requests.

        Each file is processed independently, generating separate output files.

        Args:
            file_paths: List of input file paths
            prompt: Natural language translation instruction
            selected_columns: Optional override for columns
            selected_languages: Optional override for languages
            formality: Formality level
            context: Optional context for DeepL
            output_dir: Optional output directory
            progress_callback: Optional callback(current, total, message)

        Returns:
            List of FileTranslationResult objects
        """
        results = []

        for idx, file_path in enumerate(file_paths):
            logger.info(f"\n{'='*80}")
            logger.info(f"Processing file {idx + 1}/{len(file_paths)}: {file_path}")
            logger.info(f"{'='*80}\n")

            if progress_callback:
                progress_callback(
                    idx + 1,
                    len(file_paths),
                    f"Processing file {idx + 1}/{len(file_paths)}: {Path(file_path).name}"
                )

            result = self.process_file(
                file_path=file_path,
                prompt=prompt,
                selected_columns=selected_columns,
                selected_languages=selected_languages,
                formality=formality,
                context=context,
                output_dir=output_dir,
                progress_callback=progress_callback
            )

            results.append(result)

        return results


# Example usage
if __name__ == '__main__':
    # Test the processor
    processor = FileTranslationProcessor()

    # Example: Process a CSV file
    # result = processor.process_file(
    #     file_path='example.csv',
    #     prompt='Translate Page Title and Meta Description to German',
    #     formality='more'
    # )
    #
    # print(f"Output files: {result.output_files}")
    # print(f"Total translations: {result.total_translations}")
    # print(f"Duration: {result.duration_seconds:.1f}s")
