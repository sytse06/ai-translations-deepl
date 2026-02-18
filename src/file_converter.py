#!/usr/bin/env python3
"""
File converter module for handling multiple file formats in the translation workflow.

Supports:
- CSV files (via pandas)
- TXT files (plain text)
- Excel files (.xlsx, .xls via pandas + openpyxl)
- Numbers files (.numbers) - requires manual conversion to Excel/CSV

This module provides a unified interface for reading different file formats
and converting them to a standardized pandas DataFrame for processing.
"""

import pandas as pd
from pathlib import Path
from typing import Dict, List, Optional, Tuple
import logging

logger = logging.getLogger(__name__)


class FileConverter:
    """Converter for multiple file formats to pandas DataFrame."""

    SUPPORTED_FORMATS = {
        '.csv': 'CSV file',
        '.txt': 'Plain text file',
        '.xlsx': 'Excel file (2007+)',
        '.xls': 'Excel file (legacy)',
        '.numbers': 'Apple Numbers file (requires conversion)'
    }

    @classmethod
    def is_supported(cls, file_path: str) -> bool:
        """Check if file format is supported."""
        suffix = Path(file_path).suffix.lower()
        return suffix in cls.SUPPORTED_FORMATS

    @classmethod
    def get_file_type(cls, file_path: str) -> str:
        """Get human-readable file type description."""
        suffix = Path(file_path).suffix.lower()
        return cls.SUPPORTED_FORMATS.get(suffix, 'Unknown format')

    @classmethod
    def read_csv(cls, file_path: str) -> pd.DataFrame:
        """
        Read CSV file into DataFrame.

        Args:
            file_path: Path to CSV file

        Returns:
            pandas DataFrame
        """
        try:
            df = pd.read_csv(file_path, encoding='utf-8')
            logger.info(f"✓ Loaded CSV: {len(df)} rows, {len(df.columns)} columns")
            return df
        except UnicodeDecodeError:
            # Try with different encoding if UTF-8 fails
            df = pd.read_csv(file_path, encoding='latin-1')
            logger.info(f"✓ Loaded CSV (latin-1): {len(df)} rows, {len(df.columns)} columns")
            return df

    @classmethod
    def read_excel(cls, file_path: str, sheet_name: Optional[str] = None) -> pd.DataFrame:
        """
        Read Excel file into DataFrame.

        Args:
            file_path: Path to Excel file (.xlsx or .xls)
            sheet_name: Sheet name to read (default: first sheet)

        Returns:
            pandas DataFrame
        """
        # Auto-detect engine based on file extension
        suffix = Path(file_path).suffix.lower()
        engine = 'openpyxl' if suffix == '.xlsx' else 'xlrd'

        df = pd.read_excel(file_path, sheet_name=sheet_name or 0, engine=engine)
        logger.info(f"✓ Loaded Excel: {len(df)} rows, {len(df.columns)} columns")
        return df

    @classmethod
    def read_txt(cls, file_path: str) -> pd.DataFrame:
        """
        Read plain text file into DataFrame.

        Creates a DataFrame with:
        - 'line_number' column (1-indexed)
        - 'text' column (line content)

        Useful for translating text files line-by-line or paragraph-by-paragraph.

        Args:
            file_path: Path to text file

        Returns:
            pandas DataFrame with line_number and text columns
        """
        with open(file_path, 'r', encoding='utf-8') as f:
            lines = f.readlines()

        # Strip newlines but keep empty lines for paragraph detection
        lines = [line.rstrip('\n') for line in lines]

        # Create DataFrame
        df = pd.DataFrame({
            'line_number': range(1, len(lines) + 1),
            'text': lines
        })

        logger.info(f"✓ Loaded TXT: {len(df)} lines")
        return df

    @classmethod
    def read_numbers(cls, file_path: str) -> pd.DataFrame:
        """
        Placeholder for Apple Numbers file support.

        Currently not implemented. Users should convert .numbers files
        to Excel or CSV format before uploading.

        Args:
            file_path: Path to Numbers file

        Returns:
            pandas DataFrame

        Raises:
            NotImplementedError: Always raised, Numbers format not supported
        """
        raise NotImplementedError(
            "Apple Numbers files (.numbers) are not directly supported. "
            "Please export your Numbers file to Excel (.xlsx) or CSV format first."
        )

    @classmethod
    def read_file(cls, file_path: str, **kwargs) -> pd.DataFrame:
        """
        Read any supported file format into DataFrame.

        Automatically detects file type based on extension and uses
        the appropriate reader.

        Args:
            file_path: Path to file
            **kwargs: Additional arguments passed to specific readers
                (e.g., sheet_name for Excel files)

        Returns:
            pandas DataFrame

        Raises:
            ValueError: If file format is not supported
            FileNotFoundError: If file does not exist
        """
        path = Path(file_path)

        if not path.exists():
            raise FileNotFoundError(f"File not found: {file_path}")

        suffix = path.suffix.lower()

        if suffix == '.csv':
            return cls.read_csv(file_path)
        elif suffix in ['.xlsx', '.xls']:
            return cls.read_excel(file_path, **kwargs)
        elif suffix == '.txt':
            return cls.read_txt(file_path)
        elif suffix == '.numbers':
            return cls.read_numbers(file_path)
        else:
            raise ValueError(
                f"Unsupported file format: {suffix}. "
                f"Supported formats: {', '.join(cls.SUPPORTED_FORMATS.keys())}"
            )


class ColumnDetector:
    """Detector for identifying translatable columns in DataFrames."""

    @staticmethod
    def is_text_column(series: pd.Series, text_density_threshold: float = 0.7) -> bool:
        """
        Determine if a column contains translatable text.

        Heuristics:
        1. Column dtype is 'object' (string-like)
        2. At least X% of non-null values are strings with >10 characters
        3. Not a URL column (contains http/https)
        4. Not an ID column (all numeric-like or short codes)

        Args:
            series: pandas Series (column)
            text_density_threshold: Minimum fraction of rows with substantial text

        Returns:
            True if column appears to contain translatable text
        """
        # Must be object dtype
        if series.dtype != 'object':
            return False

        # Remove null values
        non_null = series.dropna()
        if len(non_null) == 0:
            return False

        # Check text density (rows with >10 characters)
        text_rows = non_null.astype(str).str.len() > 10
        text_density = text_rows.sum() / len(non_null)

        if text_density < text_density_threshold:
            return False

        # Exclude URL columns
        sample_values = non_null.head(5).astype(str)
        if sample_values.str.contains('http://|https://', regex=True).any():
            return False

        # Exclude ID columns (all values are short and alphanumeric)
        if (non_null.astype(str).str.len() <= 5).all():
            return False

        return True

    @classmethod
    def detect_translatable_columns(cls, df: pd.DataFrame) -> Dict[str, dict]:
        """
        Detect which columns in a DataFrame appear to contain translatable text.

        Returns dict mapping column names to metadata:
        {
            'column_name': {
                'translatable': True/False,
                'reason': 'Contains translatable text' or 'URL column' etc.,
                'sample': 'First non-null value',
                'text_density': 0.85
            }
        }

        Args:
            df: pandas DataFrame

        Returns:
            Dictionary mapping column names to detection metadata
        """
        results = {}

        for col in df.columns:
            series = df[col]
            is_translatable = cls.is_text_column(series)

            # Calculate text density
            non_null = series.dropna()
            if len(non_null) > 0:
                text_rows = non_null.astype(str).str.len() > 10
                text_density = text_rows.sum() / len(non_null)
            else:
                text_density = 0.0

            # Get sample value
            first_non_null = non_null.iloc[0] if len(non_null) > 0 else ''

            # Determine reason
            if is_translatable:
                reason = 'Contains translatable text'
            elif series.dtype != 'object':
                reason = f'Non-text column (dtype: {series.dtype})'
            elif text_density < 0.7:
                reason = f'Low text density ({text_density:.1%})'
            elif non_null.astype(str).str.contains('http://|https://', regex=True).any():
                reason = 'URL column'
            else:
                reason = 'Short values or IDs'

            results[col] = {
                'translatable': is_translatable,
                'reason': reason,
                'sample': str(first_non_null)[:100],  # Limit sample length
                'text_density': text_density
            }

        return results

    @classmethod
    def get_translatable_column_names(cls, df: pd.DataFrame) -> List[str]:
        """
        Get list of column names that appear to contain translatable text.

        Args:
            df: pandas DataFrame

        Returns:
            List of column names
        """
        detection = cls.detect_translatable_columns(df)
        return [col for col, meta in detection.items() if meta['translatable']]


# Example usage
if __name__ == '__main__':
    # Test the converters
    print("FileConverter supported formats:")
    for ext, desc in FileConverter.SUPPORTED_FORMATS.items():
        print(f"  {ext}: {desc}")

    # Example: Read a CSV and detect translatable columns
    # df = FileConverter.read_csv('example.csv')
    # detection = ColumnDetector.detect_translatable_columns(df)
    # for col, meta in detection.items():
    #     print(f"\n{col}:")
    #     print(f"  Translatable: {meta['translatable']}")
    #     print(f"  Reason: {meta['reason']}")
    #     print(f"  Sample: {meta['sample']}")
