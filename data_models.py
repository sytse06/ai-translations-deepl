"""
Data models for the DeepL Translation Quality Assessment POC.

These dataclasses define the structure for translation results, quality assessments,
and batch processing outputs.
"""

from dataclasses import dataclass
from typing import Dict, Optional


@dataclass
class QualityAssessment:
    """Quality assessment result for a translation."""
    model: str
    sentence_level: Dict
    word_level: Dict
    completeness: Dict


@dataclass
class Translation:
    """Single language translation result."""
    target_language: str
    text: str
    word_count: int
    character_count: int
    deepl_metadata: Dict
    quality_assessment: QualityAssessment


@dataclass
class URLResult:
    """Complete result for a single URL."""
    url: str
    timestamp: str
    source_language: str
    source_text: str
    source_word_count: int
    firecrawl_metadata: Dict
    translations: Dict[str, Translation]
    user_feedback: Optional[Dict] = None
    processing_metadata: Optional[Dict] = None
