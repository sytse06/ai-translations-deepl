"""
Translation quality assessment using xCOMET.

This module uses the xCOMET model from Unbabel for Quality Estimation (QE) mode,
providing both sentence-level scores and word-level error span detection.

xCOMET Resources:
- Model: https://huggingface.co/Unbabel/xcomet-xl
- Paper: "Transparent Machine Translation Evaluation through Fine-grained Error Detection"
- Documentation: https://unbabel.github.io/COMET/

Quality Metrics:
- Sentence-level: Overall quality score (0-1 scale, higher = better)
- Word-level: Error spans with severity (minor/major/critical) and category
- Technical term detection: Identify domain-specific vocabulary
- Entity detection: Identify proper nouns that should not be translated
"""

import os
import logging
from typing import Dict, List, Optional
from pathlib import Path
from dotenv import load_dotenv
from comet import download_model, load_from_checkpoint

# Load environment variables from root
root_env = Path(__file__).parent.parent.parent.parent / '.env'
load_dotenv(root_env)

logger = logging.getLogger(__name__)


class QualityAssessor:
    """
    xCOMET-based quality assessment for translations.

    Provides:
    - Sentence-level quality scores (0-1 scale)
    - Word-level error span detection
    - Error severity classification (minor/major/critical)
    - Error categorization (terminology, grammar, omission)
    """

    def __init__(self, model_name: Optional[str] = None):
        """
        Initialize quality assessor with xCOMET model.

        Args:
            model_name: xCOMET model to use (default: from .env XCOMET_MODEL)
        """
        self.model_name = model_name or os.getenv('XCOMET_MODEL', 'Unbabel/xcomet-xl')
        self.hf_token = os.getenv('HF_TOKEN')
        self.model = None
        self._load_model()

    def _load_model(self):
        """Load xCOMET model from Hugging Face."""
        try:
            logger.info(f"Loading xCOMET model: {self.model_name}")

            # Download and cache the model
            model_path = download_model(
                self.model_name,
                saving_directory=None  # Uses default cache
            )

            # Load model from checkpoint
            self.model = load_from_checkpoint(model_path)

            logger.info(f"xCOMET model loaded successfully from {model_path}")

        except Exception as e:
            logger.error(f"Failed to load xCOMET model: {e}")
            raise

    def assess_translation(
        self,
        source_text: str,
        translation: str,
        target_language: str,
        source_language: str = "en"
    ) -> Dict:
        """
        Assess translation quality using xCOMET.

        Args:
            source_text: Original English text
            translation: Translated text
            target_language: Target language code (nl, de)
            source_language: Source language code (default: en)

        Returns:
            Quality assessment dict with sentence-level and word-level analysis
        """
        try:
            # Split into sentences for segment-level scoring
            source_segments = self._split_into_sentences(source_text)
            translation_segments = self._split_into_sentences(translation)

            # Ensure equal number of segments (basic alignment)
            warning_message = None
            if len(source_segments) != len(translation_segments):
                logger.warning(
                    f"Segment count mismatch: {len(source_segments)} source vs "
                    f"{len(translation_segments)} translation. Using min length."
                )
                min_len = min(len(source_segments), len(translation_segments))
                warning_message = f"Warning: Source and translation have different number of sentences ({len(source_segments)} vs {len(translation_segments)}). Results are based on the first {min_len} sentences."
                source_segments = source_segments[:min_len]
                translation_segments = translation_segments[:min_len]

            # Prepare data for xCOMET (QE mode: no references needed)
            data = [
                {
                    "src": src,
                    "mt": mt,
                }
                for src, mt in zip(source_segments, translation_segments)
            ]

            # Get predictions with error spans
            # Note: xCOMET predict returns scores and optionally error spans
            model_output = self.model.predict(
                data,
                batch_size=8,
                gpus=0,  # Use CPU (set to 1 for GPU)
                num_workers=1
            )

            # Extract scores
            segment_scores = model_output.scores

            # Calculate sentence-level metrics
            sentence_level = {
                "overall_score": float(sum(segment_scores) / len(segment_scores)),
                "segments": [
                    {
                        "source": src["src"],
                        "translation": src["mt"],
                        "score": float(score)
                    }
                    for src, score in zip(data, segment_scores)
                ]
            }

            # Get word-level error spans if available
            word_level = self._extract_error_spans(
                model_output,
                source_segments,
                translation_segments
            )

            # Calculate completeness
            completeness = self._assess_completeness(source_text, translation)

            return {
                "model": self.model_name,
                "sentence_level": sentence_level,
                "word_level": word_level,
                "completeness": completeness
            }, warning_message

        except Exception as e:
            logger.error(f"Quality assessment failed: {e}")
            raise

    def _split_into_sentences(self, text: str) -> List[str]:
        """
        Split text into sentences.

        Uses a regex with a positive lookbehind to split after sentence terminators.
        """
        import re
        # Split on sentences ending with ., !, ? followed by a space or newline.
        sentences = re.split(r'(?<=[.!?])\s+', text)
        return [s.strip() for s in sentences if s.strip()]

    def _extract_error_spans(
        self,
        model_output,
        source_segments: List[str],
        translation_segments: List[str]
    ) -> Dict:
        """
        Extract word-level error spans from xCOMET output.

        xCOMET XL/XXL models provide actual error span detection with:
        - Individual problematic words/phrases
        - Character-level positions
        - Severity labels (minor/major/critical)
        - Confidence scores
        """
        error_spans = []

        # Try to extract REAL error spans from xCOMET metadata
        if hasattr(model_output, 'metadata') and hasattr(model_output.metadata, 'error_spans'):
            logger.info("Extracting real error spans from xCOMET metadata")

            # error_spans is a list of lists (one list per segment)
            for seg_idx, seg_errors in enumerate(model_output.metadata.error_spans):
                if seg_idx >= len(source_segments) or seg_idx >= len(translation_segments):
                    continue

                for error in seg_errors:
                    error_spans.append({
                        "text": error.get('text', ''),
                        "position": [error.get('start', 0), error.get('end', 0)],
                        "source_text": source_segments[seg_idx],
                        "severity": error.get('severity', 'unknown'),
                        "confidence": error.get('confidence', 0.0),
                        "category": "mqm_error",  # xCOMET uses MQM framework
                        "is_technical_term": False,
                        "context": translation_segments[seg_idx]
                    })

            logger.info(f"Extracted {len(error_spans)} real error spans from xCOMET")

        else:
            # Fallback: Heuristic-based approach for models without error span detection
            logger.warning("xCOMET model does not provide error span metadata. Using heuristic fallback.")

            for i, (src, mt, score) in enumerate(
                zip(source_segments, translation_segments, model_output.scores)
            ):
                if score < 0.80:  # Low quality threshold
                    error_spans.append({
                        "text": mt,
                        "position": [0, len(mt)],  # Whole segment
                        "source_text": src,
                        "severity": self._classify_severity(score),
                        "confidence": 0.0,  # No confidence in heuristic
                        "category": "quality_issue",
                        "is_technical_term": False,
                        "context": mt
                    })

        # Calculate metrics
        error_breakdown = {
            "minor": sum(1 for e in error_spans if e["severity"] == "minor"),
            "major": sum(1 for e in error_spans if e["severity"] == "major"),
            "critical": sum(1 for e in error_spans if e["severity"] == "critical")
        }

        # Calculate error density
        total_words = sum(len(seg.split()) for seg in translation_segments)
        error_density = (len(error_spans) / total_words * 100) if total_words > 0 else 0.0

        return {
            "error_span_count": len(error_spans),
            "error_breakdown": error_breakdown,
            "error_density_per_100_words": round(error_density, 2),
            "technical_term_issues": 0,  # Will be updated by term detector
            "error_spans": error_spans
        }

    def _classify_severity(self, score: float) -> str:
        """
        Classify error severity based on xCOMET score.

        Score ranges:
        - 0.70-0.79: minor
        - 0.60-0.69: major
        - 0.00-0.59: critical
        """
        if score >= 0.70:
            return "minor"
        elif score >= 0.60:
            return "major"
        else:
            return "critical"

    def _assess_completeness(self, source: str, translation: str) -> Dict:
        """
        Assess translation completeness.

        Checks:
        - Word count ratio
        - Length ratio
        - Detects obvious omissions
        """
        source_words = len(source.split())
        translation_words = len(translation.split())

        # Calculate ratio (expected range: 0.8 - 1.2 for most language pairs)
        word_ratio = translation_words / source_words if source_words > 0 else 0

        # Determine if there are likely omissions
        omissions_detected = word_ratio < 0.7  # More than 30% shorter

        # Calculate completeness score
        if 0.8 <= word_ratio <= 1.2:
            score = 1.0
        elif 0.7 <= word_ratio < 0.8 or 1.2 < word_ratio <= 1.3:
            score = 0.9
        else:
            score = 0.8 if word_ratio >= 0.6 else 0.7

        return {
            "score": score,
            "omissions_detected": omissions_detected
        }


def assess_translation_quality(
    source_text: str,
    translation: str,
    target_language: str,
    source_language: str = "en",
    model_name: Optional[str] = None
) -> Dict:
    """
    Convenience function for one-off quality assessment.

    Args:
        source_text: Original text
        translation: Translated text
        target_language: Target language code (nl, de)
        source_language: Source language code (default: en)
        model_name: Optional xCOMET model override

    Returns:
        Quality assessment dict
    """
    assessor = QualityAssessor(model_name=model_name)
    return assessor.assess_translation(
        source_text,
        translation,
        target_language,
        source_language
    )
