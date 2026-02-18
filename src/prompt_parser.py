#!/usr/bin/env python3
"""
Prompt parser for interpreting natural language translation instructions.

Extracts:
- Target language(s): "translate to German", "NL and DE"
- Source language: "from English"
- Column specifications: "columns A, B, C", "all text columns"
- Formality: "formal", "informal", "casual"
- Context/domain: "technical terms", "marketing copy"

Examples:
    "Translate Page Title and Meta Description columns to German"
    "Convert all text columns from EN to NL and DE"
    "Translate to Dutch using formal language"
"""

import re
from typing import Dict, List, Optional, Set
from dataclasses import dataclass


@dataclass
class TranslationRequest:
    """Parsed translation request."""
    target_languages: List[str]  # ['NL', 'DE']
    source_language: Optional[str] = None  # 'EN' or None (auto-detect)
    columns: Optional[List[str]] = None  # ['Page Title', 'Meta Description'] or None (all)
    all_columns: bool = False  # True if user requested "all columns"
    formality: str = "default"  # 'default', 'more', 'less'
    context: Optional[str] = None  # Free-text context for DeepL

    def __str__(self):
        lines = [
            f"Target Languages: {', '.join(self.target_languages)}",
            f"Source Language: {self.source_language or 'Auto-detect'}",
            f"Columns: {', '.join(self.columns) if self.columns else 'All translatable columns' if self.all_columns else 'Not specified'}",
            f"Formality: {self.formality}",
        ]
        if self.context:
            lines.append(f"Context: {self.context}")
        return '\n'.join(lines)


class PromptParser:
    """Parser for natural language translation instructions."""

    # Language mappings (case-insensitive)
    LANGUAGE_KEYWORDS = {
        'dutch': 'NL',
        'nl': 'NL',
        'nederlands': 'NL',
        'german': 'DE',
        'de': 'DE',
        'deutsch': 'DE',
        'french': 'FR',
        'fr': 'FR',
        'français': 'FR',
        'spanish': 'ES',
        'es': 'ES',
        'español': 'ES',
        'english': 'EN',
        'en': 'EN',
        'italian': 'IT',
        'it': 'IT',
        'português': 'PT',
        'portuguese': 'PT',
        'pt': 'PT',
    }

    # Formality keywords
    FORMALITY_KEYWORDS = {
        'formal': 'more',
        'formeel': 'more',
        'professional': 'more',
        'polite': 'more',
        'informal': 'less',
        'informeel': 'less',
        'casual': 'less',
        'friendly': 'less',
    }

    @classmethod
    def extract_languages(cls, prompt: str) -> Dict[str, Optional[List[str]]]:
        """
        Extract source and target languages from prompt.

        Patterns:
        - "translate to German"
        - "translate from EN to DE"
        - "convert to Dutch and German"
        - "NL, DE, FR"

        Returns:
            {'source': ['EN'], 'target': ['NL', 'DE']}
        """
        prompt_lower = prompt.lower()

        source_langs = []
        target_langs = []

        # Pattern: "from X to Y"
        from_to_pattern = r'from\s+(\w+(?:\s+and\s+\w+|,\s*\w+)*)\s+to\s+(\w+(?:\s+and\s+\w+|,\s*\w+)*)'
        from_to_match = re.search(from_to_pattern, prompt_lower)

        if from_to_match:
            source_text = from_to_match.group(1)
            target_text = from_to_match.group(2)

            # Parse source languages
            for word in re.split(r',|\s+and\s+', source_text):
                word = word.strip()
                if word in cls.LANGUAGE_KEYWORDS:
                    source_langs.append(cls.LANGUAGE_KEYWORDS[word])

            # Parse target languages
            for word in re.split(r',|\s+and\s+', target_text):
                word = word.strip()
                if word in cls.LANGUAGE_KEYWORDS:
                    target_langs.append(cls.LANGUAGE_KEYWORDS[word])

        # Pattern: "to X" or "translate to X"
        if not target_langs:
            to_pattern = r'(?:translate|convert|to)\s+(?:to\s+)?(\w+(?:\s+and\s+\w+|,\s*\w+)*)'
            to_matches = re.finditer(to_pattern, prompt_lower)

            for match in to_matches:
                lang_text = match.group(1)
                for word in re.split(r',|\s+and\s+', lang_text):
                    word = word.strip()
                    if word in cls.LANGUAGE_KEYWORDS:
                        target_langs.append(cls.LANGUAGE_KEYWORDS[word])

        # Fallback: Look for any language codes mentioned (NL, DE, FR, etc.)
        if not target_langs:
            for word in prompt_lower.split():
                word = word.strip(',.;:()[]{}')
                if word in cls.LANGUAGE_KEYWORDS:
                    target_langs.append(cls.LANGUAGE_KEYWORDS[word])

        # Deduplicate while preserving order
        target_langs = list(dict.fromkeys(target_langs))
        source_langs = list(dict.fromkeys(source_langs))

        return {
            'source': source_langs[0] if source_langs else None,
            'target': target_langs if target_langs else []
        }

    @classmethod
    def extract_columns(cls, prompt: str, available_columns: Optional[List[str]] = None) -> Dict[str, any]:
        """
        Extract column specifications from prompt.

        Patterns:
        - "columns A, B, C"
        - "Page Title and Meta Description"
        - "all columns"
        - "all text columns"

        Returns:
            {'columns': ['Page Title', 'Meta Description'], 'all': False}
        """
        prompt_lower = prompt.lower()

        # Check for "all columns" request
        if re.search(r'\ball\s+(?:text\s+)?columns?\b', prompt_lower):
            return {'columns': None, 'all': True}

        # Pattern: "columns X, Y, Z"
        columns_pattern = r'columns?\s+([^\.]+?)(?:\.|$|to\s+|from\s+)'
        columns_match = re.search(columns_pattern, prompt_lower)

        if columns_match:
            column_text = columns_match.group(1)
            # Split by commas, "and", or other separators
            column_candidates = re.split(r',|\s+and\s+|\s+&\s+', column_text)
            columns = [c.strip().strip('"\'') for c in column_candidates if c.strip()]

            # If available_columns provided, match case-insensitively
            if available_columns:
                matched_columns = []
                for col_name in columns:
                    for avail_col in available_columns:
                        if avail_col.lower() == col_name.lower():
                            matched_columns.append(avail_col)
                            break
                columns = matched_columns if matched_columns else columns

            return {'columns': columns, 'all': False}

        # Try to match specific column names if available_columns provided
        if available_columns:
            found_columns = []
            for col in available_columns:
                # Check if column name appears in prompt (case-insensitive)
                if col.lower() in prompt_lower:
                    found_columns.append(col)

            if found_columns:
                return {'columns': found_columns, 'all': False}

        # Default: no specific columns mentioned
        return {'columns': None, 'all': False}

    @classmethod
    def extract_formality(cls, prompt: str) -> str:
        """
        Extract formality preference from prompt.

        Returns:
            'more' (formal), 'less' (informal), or 'default'
        """
        prompt_lower = prompt.lower()

        for keyword, formality in cls.FORMALITY_KEYWORDS.items():
            if keyword in prompt_lower:
                return formality

        return 'default'

    @classmethod
    def extract_context(cls, prompt: str) -> Optional[str]:
        """
        Extract context/domain information from prompt.

        Patterns:
        - "technical terms"
        - "marketing copy"
        - "context: hydraulic engineering"

        Returns:
            Context string or None
        """
        # Pattern: "context: X"
        context_pattern = r'context:\s*(.+?)(?:\.|$)'
        context_match = re.search(context_pattern, prompt.lower())

        if context_match:
            return context_match.group(1).strip()

        # Check for domain keywords
        domain_keywords = [
            'technical', 'marketing', 'legal', 'medical', 'academic',
            'business', 'casual', 'professional', 'creative'
        ]

        for keyword in domain_keywords:
            if keyword in prompt.lower():
                return f"{keyword} domain"

        return None

    @classmethod
    def parse(cls, prompt: str, available_columns: Optional[List[str]] = None) -> TranslationRequest:
        """
        Parse a natural language translation prompt.

        Args:
            prompt: Natural language translation instruction
            available_columns: List of available column names for matching

        Returns:
            TranslationRequest object with parsed fields
        """
        # Extract components
        languages = cls.extract_languages(prompt)
        columns_info = cls.extract_columns(prompt, available_columns)
        formality = cls.extract_formality(prompt)
        context = cls.extract_context(prompt)

        return TranslationRequest(
            target_languages=languages['target'],
            source_language=languages['source'],
            columns=columns_info['columns'],
            all_columns=columns_info['all'],
            formality=formality,
            context=context
        )

    @classmethod
    def validate_request(cls, request: TranslationRequest) -> Dict[str, List[str]]:
        """
        Validate a translation request and return missing/ambiguous fields.

        Returns:
            {
                'errors': ['No target language specified'],
                'warnings': ['No columns specified, will translate all'],
                'clarifications_needed': ['Which language should I translate to?']
            }
        """
        errors = []
        warnings = []
        clarifications = []

        # Check target languages
        if not request.target_languages:
            errors.append("No target language specified")
            clarifications.append("Which language(s) should I translate to? (e.g., Dutch, German, French)")

        # Check columns
        if not request.columns and not request.all_columns:
            warnings.append("No columns specified - will translate all detected text columns")
            clarifications.append("Which columns should I translate? (or say 'all columns' to translate everything)")

        return {
            'errors': errors,
            'warnings': warnings,
            'clarifications_needed': clarifications
        }


# Example usage and tests
if __name__ == '__main__':
    test_prompts = [
        "Translate Page Title and Meta Description columns to German",
        "Convert all text columns from EN to NL and DE",
        "Translate to Dutch using formal language",
        "NL, DE, FR",
        "From English to German, columns A, B, C, context: technical documentation",
    ]

    print("Testing PromptParser:\n")

    for prompt in test_prompts:
        print(f"Prompt: {prompt}")
        request = PromptParser.parse(prompt)
        print(request)
        print()

        # Validate
        validation = PromptParser.validate_request(request)
        if validation['errors']:
            print("Errors:", validation['errors'])
        if validation['warnings']:
            print("Warnings:", validation['warnings'])
        if validation['clarifications_needed']:
            print("Clarifications needed:", validation['clarifications_needed'])
        print("-" * 80)
