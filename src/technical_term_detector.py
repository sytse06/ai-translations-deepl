"""
Technical term and entity detection for translation quality assessment.

This module identifies:
1. Technical terms: Domain-specific vocabulary (manifold, hydraulic, CNC)
2. Entities: Proper nouns that should not be translated (product names, brand names)
3. Compound terms: Multi-word technical phrases

Detection methods:
- Pattern matching (capitalization, compound terms)
- Industry-specific vocabulary lists
- Context-based heuristics
"""

import re
import logging
from typing import List, Dict, Set, Tuple

logger = logging.getLogger(__name__)


class TechnicalTermDetector:
    """
    Detect technical terms and entities in source and translated text.

    Focuses on:
    - Hydraulic engineering terminology
    - CNC machining vocabulary
    - Product names (add your product names to the entities set in __init__)
    - Manufacturing terms
    """

    def __init__(self):
        """Initialize with domain-specific vocabulary."""
        # Known entities that should NEVER be translated
        self.entities = {
            "CNC"
            # Add your brand names and product names here
        }

        # Common technical terms in hydraulic/CNC domain
        self.technical_terms = {
            # Hydraulic terms
            "manifold", "manifolds", "hydraulic", "hydraulics",
            "valve", "valves", "port", "ports",
            "pressure", "flow", "circuit", "circuits",
            "actuator", "actuators", "cylinder", "cylinders",

            # CNC/Manufacturing terms
            "CNC", "machining", "milling", "drilling",
            "tolerance", "tolerances", "precision",
            "CAD", "CAM", "programming",
            "workpiece", "tooling", "fixture", "fixtures",

            # Process terms
            "automation", "production", "manufacturing",
            "assembly", "fabrication", "optimization"
        }

        # Compound term patterns (regex)
        self.compound_patterns = [
            r'\b\w+(?:-\w+)+\b',  # hyphenated terms (e.g., "high-pressure")
            r'\b[A-Z][a-z]+(?:[A-Z][a-z]+)+\b',  # CamelCase product names
        ]

    def detect_terms(self, text: str) -> List[Dict]:
        """
        Detect all technical terms and entities in text.

        Args:
            text: Source or translated text

        Returns:
            List of detected terms with metadata
        """
        detected = []

        # 1. Detect entities (product names, acronyms)
        for entity in self.entities:
            for match in re.finditer(r'\b' + re.escape(entity) + r'\b', text, re.IGNORECASE):
                detected.append({
                    "term": match.group(),
                    "position": [match.start(), match.end()],
                    "type": "entity",
                    "is_technical_term": True,
                    "is_entity": True,
                    "should_not_translate": True,
                    "context": self._extract_context(text, match.start(), match.end())
                })

        # 2. Detect known technical terms
        for term in self.technical_terms:
            for match in re.finditer(r'\b' + re.escape(term) + r'\b', text, re.IGNORECASE):
                # Skip if already detected as entity
                if not self._overlaps_existing(detected, match.start(), match.end()):
                    detected.append({
                        "term": match.group(),
                        "position": [match.start(), match.end()],
                        "type": "technical_term",
                        "is_technical_term": True,
                        "is_entity": False,
                        "should_not_translate": False,
                        "context": self._extract_context(text, match.start(), match.end())
                    })

        # 3. Detect compound terms using patterns
        for pattern in self.compound_patterns:
            for match in re.finditer(pattern, text):
                term = match.group()
                # Skip if already detected or too short
                if (not self._overlaps_existing(detected, match.start(), match.end())
                    and len(term) > 3):
                    detected.append({
                        "term": term,
                        "position": [match.start(), match.end()],
                        "type": "compound_term",
                        "is_technical_term": True,
                        "is_entity": False,
                        "should_not_translate": False,
                        "context": self._extract_context(text, match.start(), match.end())
                    })

        # Sort by position
        detected.sort(key=lambda x: x["position"][0])

        logger.debug(f"Detected {len(detected)} technical terms/entities in text")
        return detected

    def check_translation_accuracy(
        self,
        source_terms: List[Dict],
        translation_terms: List[Dict],
        source_text: str,
        translation_text: str
    ) -> List[Dict]:
        """
        Check if technical terms were translated correctly.

        Identifies:
        - Entities that were incorrectly translated
        - Technical terms with suspicious translations
        - Missing terms in translation

        Args:
            source_terms: Terms detected in source text
            translation_terms: Terms detected in translation
            source_text: Original text
            translation_text: Translated text

        Returns:
            List of translation issues found
        """
        issues = []

        # Check entities - they should appear unchanged
        for source_entity in [t for t in source_terms if t["is_entity"]]:
            entity_name = source_entity["term"]

            # Check if entity exists in translation unchanged
            found = any(
                t["term"].lower() == entity_name.lower()
                for t in translation_terms
                if t["is_entity"]
            )

            if not found:
                issues.append({
                    "term": entity_name,
                    "issue_type": "entity_translated",
                    "severity": "major",
                    "message": f"Entity '{entity_name}' should not be translated",
                    "source_context": source_entity["context"]
                })

        # Check technical term count (rough heuristic)
        source_tech_count = len([t for t in source_terms if t["is_technical_term"]])
        trans_tech_count = len([t for t in translation_terms if t["is_technical_term"]])

        # Expect similar number of technical terms (allow 20% variance)
        if trans_tech_count < source_tech_count * 0.8:
            issues.append({
                "term": "overall",
                "issue_type": "missing_technical_terms",
                "severity": "minor",
                "message": f"Translation has fewer technical terms ({trans_tech_count}) "
                          f"than source ({source_tech_count})",
                "source_context": ""
            })

        return issues

    def enhance_error_spans(
        self,
        error_spans: List[Dict],
        source_text: str,
        translation_text: str
    ) -> List[Dict]:
        """
        Enhance xCOMET error spans with technical term detection.

        Marks error spans that involve technical terms or entities.

        Args:
            error_spans: Error spans from xCOMET
            source_text: Original text
            translation_text: Translated text

        Returns:
            Enhanced error spans with technical term flags
        """
        # Detect terms in both texts
        source_terms = self.detect_terms(source_text)
        translation_terms = self.detect_terms(translation_text)

        # Create lookup sets for quick checking
        translation_term_positions = {
            (t["position"][0], t["position"][1]): t
            for t in translation_terms
        }

        # Enhance each error span
        enhanced = []
        for error in error_spans:
            error_start = error["position"][0]
            error_end = error["position"][1]

            # Check if error overlaps with any technical term
            overlapping_term = None
            for (term_start, term_end), term_data in translation_term_positions.items():
                if self._ranges_overlap(
                    error_start, error_end,
                    term_start, term_end
                ):
                    overlapping_term = term_data
                    break

            # Enhance error data
            if overlapping_term:
                error["is_technical_term"] = True
                error["is_entity"] = overlapping_term["is_entity"]
                error["should_not_translate"] = overlapping_term["should_not_translate"]
                error["category"] = "terminology" if error["is_technical_term"] else error.get("category", "quality_issue")
            else:
                error["is_technical_term"] = False
                error["is_entity"] = False
                error["should_not_translate"] = False

            enhanced.append(error)

        return enhanced

    def _extract_context(self, text: str, start: int, end: int, window: int = 30) -> str:
        """Extract context around a term."""
        context_start = max(0, start - window)
        context_end = min(len(text), end + window)
        return text[context_start:context_end].strip()

    def _overlaps_existing(self, detected: List[Dict], start: int, end: int) -> bool:
        """Check if position overlaps with already detected term."""
        for term in detected:
            term_start, term_end = term["position"]
            if self._ranges_overlap(start, end, term_start, term_end):
                return True
        return False

    def _ranges_overlap(
        self,
        start1: int, end1: int,
        start2: int, end2: int
    ) -> bool:
        """Check if two ranges overlap."""
        return not (end1 <= start2 or end2 <= start1)


def detect_technical_terms(text: str) -> List[Dict]:
    """
    Convenience function for term detection.

    Args:
        text: Text to analyze

    Returns:
        List of detected terms
    """
    detector = TechnicalTermDetector()
    return detector.detect_terms(text)


def enhance_quality_assessment_with_terms(
    quality_assessment: Dict,
    source_text: str,
    translation_text: str
) -> Dict:
    """
    Enhance quality assessment with technical term analysis.

    Args:
        quality_assessment: Output from QualityAssessor
        source_text: Original text
        translation_text: Translated text

    Returns:
        Enhanced quality assessment with term detection
    """
    detector = TechnicalTermDetector()

    # Detect terms
    source_terms = detector.detect_terms(source_text)
    translation_terms = detector.detect_terms(translation_text)

    # Check translation accuracy
    term_issues = detector.check_translation_accuracy(
        source_terms,
        translation_terms,
        source_text,
        translation_text
    )

    # Enhance error spans
    if "word_level" in quality_assessment and "error_spans" in quality_assessment["word_level"]:
        enhanced_spans = detector.enhance_error_spans(
            quality_assessment["word_level"]["error_spans"],
            source_text,
            translation_text
        )
        quality_assessment["word_level"]["error_spans"] = enhanced_spans

        # Update technical term issue count
        technical_term_issues = sum(
            1 for span in enhanced_spans
            if span.get("is_technical_term", False)
        )
        quality_assessment["word_level"]["technical_term_issues"] = technical_term_issues

    # Add term detection results
    quality_assessment["technical_terms"] = {
        "source_terms": source_terms,
        "translation_terms": translation_terms,
        "term_issues": term_issues,
        "source_term_count": len(source_terms),
        "translation_term_count": len(translation_terms)
    }

    return quality_assessment
