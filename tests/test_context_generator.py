"""
Unit tests for context_generator module.

Tests context generation strategies for DeepL translation quality improvement.
"""

import pytest
from unittest.mock import Mock
from poc_deepl_translations.src.context_generator import (
    generate_translation_context,
    get_context_statistics,
    _generate_metadata_context,
    _generate_domain_context,
    _generate_hybrid_context
)


@pytest.fixture
def mock_scraped_data():
    """Mock scraped data with metadata."""
    mock_data = Mock()
    mock_data.metadata = {
        'title': 'Example Product XY-1000 | Example Industrial',
        'description': (
            'Industrial-grade hydraulic manifold system for CNC machining '
            'applications with precision flow control.'
        ),
        'og:title': 'HM-2500X Hydraulic System',
        'og:description': 'Precision hydraulic control for industrial automation'
    }
    mock_data.markdown = 'Test content about hydraulic systems.'
    return mock_data


@pytest.fixture
def mock_scraped_data_no_metadata():
    """Mock scraped data without metadata."""
    mock_data = Mock()
    mock_data.metadata = None
    mock_data.markdown = 'Test content.'
    return mock_data


@pytest.fixture
def mock_scraped_data_empty_metadata():
    """Mock scraped data with empty metadata."""
    mock_data = Mock()
    mock_data.metadata = {}
    mock_data.markdown = 'Test content.'
    return mock_data


class TestMetadataContext:
    """Tests for metadata-based context generation."""

    def test_generate_metadata_context_success(self, mock_scraped_data):
        """Test successful metadata context generation."""
        context = _generate_metadata_context(mock_scraped_data)

        assert context is not None
        assert 'Page title:' in context
        assert 'Hydraulic Manifold HM-2500X' in context
        assert 'Description:' in context
        assert 'hydraulic manifold system' in context

    def test_generate_metadata_context_no_metadata(self, mock_scraped_data_no_metadata):
        """Test context generation with no metadata."""
        context = _generate_metadata_context(mock_scraped_data_no_metadata)
        assert context is None

    def test_generate_metadata_context_empty_metadata(self, mock_scraped_data_empty_metadata):
        """Test context generation with empty metadata."""
        context = _generate_metadata_context(mock_scraped_data_empty_metadata)
        assert context is None

    def test_generate_metadata_context_title_only(self):
        """Test context generation with title but no description."""
        mock_data = Mock()
        mock_data.metadata = {
            'title': 'Test Product Page',
            'description': ''
        }

        context = _generate_metadata_context(mock_data)
        assert context is not None
        assert 'Page title: Test Product Page' in context
        assert 'Description:' not in context

    def test_generate_metadata_context_description_only(self):
        """Test context generation with description but no title."""
        mock_data = Mock()
        mock_data.metadata = {
            'title': '',
            'description': 'This is a test description'
        }

        context = _generate_metadata_context(mock_data)
        assert context is not None
        assert 'Description: This is a test description' in context
        assert 'Page title:' not in context

    def test_generate_metadata_context_long_description(self):
        """Test that long descriptions are truncated."""
        mock_data = Mock()
        mock_data.metadata = {
            'title': 'Test',
            'description': 'A' * 200  # Very long description
        }

        context = _generate_metadata_context(mock_data)
        assert context is not None
        assert len(context) < 250  # Should be truncated
        assert '...' in context

    def test_generate_metadata_context_title_cleanup(self):
        """Test that titles with site names are cleaned up."""
        mock_data = Mock()
        mock_data.metadata = {
            'title': 'Product Page | Site Name | Extra',
            'description': 'Test'
        }

        context = _generate_metadata_context(mock_data)
        assert 'Product Page' in context
        assert 'Site Name' not in context


class TestDomainContext:
    """Tests for domain-based context generation."""

    def test_generate_domain_context_known_domain(self):
        """Test context for known domain."""
        url = "https://example.com/products/test"
        context = _generate_domain_context(url)

        assert context is not None
        assert 'hydraulic systems' in context.lower()
        assert 'CNC machining' in context.lower()

    def test_generate_domain_context_unknown_domain(self):
        """Test context for unknown domain (fallback)."""
        url = "https://unknown-domain.com/page"
        context = _generate_domain_context(url)

        assert context is not None
        assert 'industrial engineering' in context.lower()

    def test_generate_domain_context_subdomain(self):
        """Test context for subdomain of known domain."""
        url = "https://shop.example.com/products"
        context = _generate_domain_context(url)

        # Should match partial domain
        assert context is not None
        assert 'hydraulic' in context.lower() or 'industrial' in context.lower()


class TestHybridContext:
    """Tests for hybrid context generation."""

    def test_generate_hybrid_context_with_metadata(self, mock_scraped_data):
        """Test hybrid context with metadata available."""
        url = "https://example.com/products/test"
        context = _generate_hybrid_context(mock_scraped_data, url)

        assert context is not None
        # Should include both metadata and domain context
        assert 'Hydraulic Manifold' in context
        assert 'hydraulic systems' in context.lower() or 'technical content' in context.lower()
        assert context.endswith('.')

    def test_generate_hybrid_context_no_metadata(self, mock_scraped_data_no_metadata):
        """Test hybrid context without metadata (domain only)."""
        url = "https://example.com/products/test"
        context = _generate_hybrid_context(mock_scraped_data_no_metadata, url)

        assert context is not None
        # Should only have domain context
        assert 'hydraulic systems' in context.lower() or 'technical content' in context.lower()

    def test_generate_hybrid_context_length(self, mock_scraped_data):
        """Test that hybrid context is reasonable length."""
        url = "https://example.com/test"
        context = _generate_hybrid_context(mock_scraped_data, url)

        # Should be substantial but not too long
        assert 50 < len(context) < 500


class TestMainFunction:
    """Tests for the main generate_translation_context function."""

    def test_generate_translation_context_metadata_strategy(self, mock_scraped_data):
        """Test context generation with metadata strategy."""
        url = "https://example.com/test"
        context = generate_translation_context(
            mock_scraped_data, url, strategy='metadata'
        )

        assert context is not None
        assert 'Hydraulic Manifold' in context

    def test_generate_translation_context_domain_strategy(self, mock_scraped_data):
        """Test context generation with domain strategy."""
        url = "https://example.com/test"
        context = generate_translation_context(
            mock_scraped_data, url, strategy='domain'
        )

        assert context is not None
        assert 'hydraulic' in context.lower()

    def test_generate_translation_context_hybrid_strategy(self, mock_scraped_data):
        """Test context generation with hybrid strategy."""
        url = "https://example.com/test"
        context = generate_translation_context(
            mock_scraped_data, url, strategy='hybrid'
        )

        assert context is not None
        assert len(context) > 20

    def test_generate_translation_context_none_strategy(self, mock_scraped_data):
        """Test that 'none' strategy returns None."""
        url = "https://example.com/test"
        context = generate_translation_context(
            mock_scraped_data, url, strategy='none'
        )

        assert context is None

    def test_generate_translation_context_unknown_strategy(self, mock_scraped_data):
        """Test that unknown strategy falls back to hybrid."""
        url = "https://example.com/test"
        context = generate_translation_context(
            mock_scraped_data, url, strategy='invalid_strategy'
        )

        # Should fallback to hybrid
        assert context is not None


class TestContextStatistics:
    """Tests for context statistics function."""

    def test_get_context_statistics_with_context(self):
        """Test statistics for valid context."""
        context = "This is a test context. It has two sentences."
        stats = get_context_statistics(context)

        assert stats['enabled'] is True
        assert stats['length'] == len(context)
        assert stats['word_count'] == 9
        assert stats['sentence_count'] == 2
        assert 'preview' in stats

    def test_get_context_statistics_no_context(self):
        """Test statistics for None context."""
        stats = get_context_statistics(None)

        assert stats['enabled'] is False
        assert stats['length'] == 0
        assert stats['word_count'] == 0
        assert stats['sentence_count'] == 0

    def test_get_context_statistics_empty_context(self):
        """Test statistics for empty string context."""
        stats = get_context_statistics("")

        assert stats['enabled'] is False

    def test_get_context_statistics_long_context(self):
        """Test statistics preview truncation for long context."""
        long_context = "A" * 200
        stats = get_context_statistics(long_context)

        assert stats['enabled'] is True
        assert len(stats['preview']) <= 103  # 100 chars + "..."
        assert stats['preview'].endswith('...')


class TestIntegration:
    """Integration tests for context generation."""

    def test_full_workflow_with_metadata(self, mock_scraped_data):
        """Test complete workflow with metadata."""
        url = "https://example.com/products/hydraulic-manifold"

        # Generate context
        context = generate_translation_context(
            mock_scraped_data, url, strategy='hybrid'
        )

        # Get statistics
        stats = get_context_statistics(context)

        # Verify
        assert context is not None
        assert stats['enabled'] is True
        assert stats['word_count'] > 5
        assert 'Hydraulic' in context

    def test_full_workflow_without_metadata(self, mock_scraped_data_no_metadata):
        """Test complete workflow without metadata (domain fallback)."""
        url = "https://example.com/test"

        context = generate_translation_context(
            mock_scraped_data_no_metadata, url, strategy='hybrid'
        )

        stats = get_context_statistics(context)

        # Should still generate context using domain strategy
        assert context is not None
        assert stats['enabled'] is True

    def test_context_is_english(self, mock_scraped_data):
        """Test that context is in English (same as source language)."""
        url = "https://example.com/test"
        context = generate_translation_context(
            mock_scraped_data, url, strategy='hybrid'
        )

        # Check for English words (not Dutch/German)
        assert 'about' in context.lower() or 'this' in context.lower()
        # Should not contain obvious non-English markers
        assert not any(word in context.lower() for word in ['über', 'over', 'deze'])
