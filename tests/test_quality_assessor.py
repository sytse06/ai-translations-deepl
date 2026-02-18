"""
Unit tests for quality_assessor.py module.
"""

import pytest
from unittest.mock import Mock, patch, MagicMock

from poc_deepl_translations.src.quality_assessor import (
    QualityAssessor,
    assess_translation_quality
)


@pytest.fixture
def mock_comet_model():
    """Fixture to mock xCOMET model."""
    with patch('poc_deepl_translations.src.quality_assessor.download_model') as mock_download, \
         patch('poc_deepl_translations.src.quality_assessor.load_from_checkpoint') as mock_load:

        # Mock model path
        mock_download.return_value = "/fake/model/path"

        # Mock loaded model
        mock_model = MagicMock()
        mock_load.return_value = mock_model

        yield mock_model


def test_quality_assessor_initialization(mock_comet_model):
    """Test QualityAssessor initialization and model loading."""
    assessor = QualityAssessor(model_name="Unbabel/xcomet-xl")

    assert assessor.model_name == "Unbabel/xcomet-xl"
    assert assessor.model is not None


def test_assess_translation_success(mock_comet_model):
    """Test successful translation assessment."""
    # Setup mock model output with spec to prevent automatic attribute creation
    mock_output = Mock(spec=['scores'])
    mock_output.scores = [0.85, 0.90, 0.88]
    mock_comet_model.predict.return_value = mock_output

    assessor = QualityAssessor()
    source_text = "Flawless manifold production. Complex manifolds. High precision."
    translation = "Foutloze spruitstuk productie. Complexe spruitstukken. Hoge precisie."

    result, _ = assessor.assess_translation(
        source_text,
        translation,
        target_language="nl"
    )

    # Verify structure
    assert "model" in result
    assert "sentence_level" in result
    assert "word_level" in result
    assert "completeness" in result

    # Verify sentence-level scores
    assert "overall_score" in result["sentence_level"]
    assert "segments" in result["sentence_level"]
    assert result["sentence_level"]["overall_score"] == pytest.approx(0.8767, rel=0.01)
    assert len(result["sentence_level"]["segments"]) == 3

    # Verify word-level structure
    assert "error_span_count" in result["word_level"]
    assert "error_breakdown" in result["word_level"]
    assert "error_density_per_100_words" in result["word_level"]

    # Verify completeness
    assert "score" in result["completeness"]
    assert "omissions_detected" in result["completeness"]


def test_sentence_splitting(mock_comet_model):
    """Test sentence splitting functionality."""
    assessor = QualityAssessor()

    text = "First sentence. Second sentence! Third sentence? Fourth."
    segments = assessor._split_into_sentences(text)

    assert len(segments) >= 3  # Should split into multiple sentences
    assert any("First" in s for s in segments)
    assert any("Second" in s for s in segments)


def test_classify_severity(mock_comet_model):
    """Test error severity classification."""
    assessor = QualityAssessor()

    assert assessor._classify_severity(0.75) == "minor"
    assert assessor._classify_severity(0.65) == "major"
    assert assessor._classify_severity(0.50) == "critical"


def test_assess_completeness(mock_comet_model):
    """Test translation completeness assessment."""
    assessor = QualityAssessor()

    # Normal length ratio
    source = "This is a test sentence with ten words here."
    translation = "Dit is een test zin met tien woorden hier."
    result = assessor._assess_completeness(source, translation)

    assert result["score"] >= 0.9
    assert result["omissions_detected"] is False

    # Short translation (omission)
    short_translation = "Dit is een test."
    result_short = assessor._assess_completeness(source, short_translation)

    assert result_short["score"] < 1.0
    assert result_short["omissions_detected"] is True


def test_error_span_extraction(mock_comet_model):
    """Test word-level error span extraction."""
    # Setup mock with low scores to trigger error detection
    mock_output = Mock(spec=['scores'])
    mock_output.scores = [0.75, 0.65, 0.55]  # Minor, major, critical
    mock_comet_model.predict.return_value = mock_output

    assessor = QualityAssessor()
    source_segments = ["Sentence one.", "Sentence two.", "Sentence three."]
    translation_segments = ["Zin een.", "Zin twee.", "Zin drie."]

    result = assessor._extract_error_spans(
        mock_output,
        source_segments,
        translation_segments
    )

    assert "error_span_count" in result
    assert "error_breakdown" in result
    assert result["error_breakdown"]["minor"] >= 0
    assert result["error_breakdown"]["major"] >= 0
    assert result["error_breakdown"]["critical"] >= 0


def test_assess_translation_with_mismatched_segments(mock_comet_model):
    """Test handling of mismatched segment counts."""
    mock_output = Mock(spec=['scores'])
    mock_output.scores = [0.85, 0.90]  # Only 2 scores
    mock_comet_model.predict.return_value = mock_output

    assessor = QualityAssessor()
    source = "First. Second. Third."  # 3 sentences
    translation = "Eerste. Tweede."  # Only 2 sentences

    # Should handle gracefully
    result, _ = assessor.assess_translation(source, translation, "nl")

    assert result["sentence_level"]["overall_score"] > 0
    # Should use min length (2)
    assert len(result["sentence_level"]["segments"]) == 2


def test_convenience_function(mock_comet_model):
    """Test convenience function for one-off assessment."""
    mock_output = Mock(spec=['scores'])
    mock_output.scores = [0.88]
    mock_comet_model.predict.return_value = mock_output

    result, _ = assess_translation_quality(
        source_text="Test sentence.",
        translation="Test zin.",
        target_language="nl"
    )

    assert "model" in result
    assert "sentence_level" in result


def test_error_handling_on_model_load_failure():
    """Test error handling when model loading fails."""
    with patch('poc_deepl_translations.src.quality_assessor.download_model') as mock_download:
        mock_download.side_effect = Exception("Model download failed")

        with pytest.raises(Exception, match="Model download failed"):
            QualityAssessor()


def test_error_handling_on_assessment_failure(mock_comet_model):
    """Test error handling when assessment fails."""
    mock_comet_model.predict.side_effect = Exception("Prediction failed")

    assessor = QualityAssessor()

    with pytest.raises(Exception, match="Prediction failed"):
        assessor.assess_translation(
            "Test source.",
            "Test translation.",
            "nl"
        )
