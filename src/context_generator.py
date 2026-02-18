"""
Context generation for DeepL translations.

This module generates contextual information to improve DeepL translation quality
using the context parameter (which is free and not billed).

The context parameter helps DeepL disambiguate terms, improve grammar/syntax,
and better handle technical terminology in domain-specific content.

References:
- DeepL Context Parameter Docs: https://developers.deepl.com/docs/learning-how-tos/cookbook/context-parameter-examples
- Strategy Document: docs/CONTEXT_PARAMETER_STRATEGY.md
"""

import logging
import os
from typing import Optional
from urllib.parse import urlparse
from pathlib import Path
from dotenv import load_dotenv

# Load environment variables from root
root_env = Path(__file__).parent.parent.parent.parent / '.env'
load_dotenv(root_env)

logger = logging.getLogger(__name__)


def generate_translation_context(
    scraped_data,
    url: str,
    strategy: Optional[str] = None
) -> Optional[str]:
    """
    Generate context for DeepL translation.

    The context parameter is FREE (not billed) and can improve translation quality
    for technical content by providing additional contextual information.

    Args:
        scraped_data: Scraped document with markdown and metadata
        url: Source URL
        strategy: Context generation strategy override
                  ('metadata', 'domain', 'hybrid', 'none')
                  If None, reads from DEEPL_CONTEXT_STRATEGY env var

    Returns:
        Context string in English (same language as source text), or None

    Example:
        >>> context = generate_translation_context(scraped_data, url)
        >>> translation = translate_text(text, "NL", context=context)
    """
    # Get strategy from parameter or environment
    if strategy is None:
        strategy = os.getenv('DEEPL_CONTEXT_STRATEGY', 'hybrid')

    if strategy == 'none':
        logger.info("Context generation disabled (strategy='none')")
        return None

    logger.info(f"Generating translation context using strategy: {strategy}")

    if strategy == 'metadata':
        return _generate_metadata_context(scraped_data)
    elif strategy == 'domain':
        return _generate_domain_context(url)
    elif strategy == 'hybrid':
        return _generate_hybrid_context(scraped_data, url)
    else:
        logger.warning(f"Unknown context strategy: {strategy}, falling back to hybrid")
        return _generate_hybrid_context(scraped_data, url)


def _generate_metadata_context(scraped_data) -> Optional[str]:
    """
    Generate context from page metadata.

    Extracts page title and meta description to provide page-specific context.

    Args:
        scraped_data: Scraped document with metadata attribute

    Returns:
        Context string combining title and description, or None if no metadata
    """
    if not hasattr(scraped_data, 'metadata') or not scraped_data.metadata:
        logger.warning("No metadata available for context generation")
        return None

    metadata = scraped_data.metadata

    # Try to get title from various metadata fields
    title = (
        metadata.get('title') or
        metadata.get('og:title') or
        metadata.get('ogTitle') or
        ''
    )

    # Try to get description from various metadata fields
    description = (
        metadata.get('description') or
        metadata.get('og:description') or
        metadata.get('ogDescription') or
        ''
    )

    context_parts = []

    if title:
        # Clean up title (remove site name suffixes like "| Site Name")
        clean_title = title.split('|')[0].split('–')[0].split('-')[0].strip()
        if clean_title:
            context_parts.append(f"Page title: {clean_title}")

    if description:
        # Limit description to ~150 chars for conciseness
        desc = description.strip()
        if len(desc) > 150:
            desc = desc[:147] + "..."
        context_parts.append(f"Description: {desc}")

    if not context_parts:
        logger.warning("Metadata available but no title or description found")
        return None

    result = ". ".join(context_parts)
    logger.info(f"Generated metadata context ({len(result)} chars)")
    return result


def _generate_domain_context(url: str) -> str:
    """
    Generate generic domain/industry context.

    Provides industry-specific context based on the domain name.
    This is useful when metadata is unavailable or poor quality.

    Args:
        url: Source URL

    Returns:
        Domain-specific context string
    """
    domain = urlparse(url).netloc.lower()

    # Domain-specific context mapping
    # Can be extended with more domains and industries
    domain_contexts = {
        'your-site.com': (
            "This is technical content about your product domain — "
            "replace with your actual domain and context description"
        ),
        # Add more domain-specific entries as needed
        # Add more specific domains as needed
    }

    # Check for exact domain match
    if domain in domain_contexts:
        context = domain_contexts[domain]
        logger.info(f"Using domain-specific context for {domain}")
        return context

    # Check for partial domain matches (e.g., subdomains)
    for known_domain, context in domain_contexts.items():
        if known_domain in domain:
            logger.info(f"Using partial domain match context for {domain}")
            return context

    # Default generic technical context
    context = (
        "This is technical content in the field of "
        "industrial engineering and manufacturing"
    )
    logger.info(f"Using generic technical context for {domain}")
    return context


def _generate_hybrid_context(scraped_data, url: str) -> str:
    """
    Generate context combining metadata and domain knowledge.

    This is the recommended strategy as it provides both page-specific
    context (from metadata) and domain context (for technical framing).

    Args:
        scraped_data: Scraped document with metadata
        url: Source URL

    Returns:
        Combined context string
    """
    context_parts = []

    # Try to add metadata context
    if hasattr(scraped_data, 'metadata') and scraped_data.metadata:
        metadata = scraped_data.metadata

        # Get title
        title = (
            metadata.get('title') or
            metadata.get('og:title') or
            metadata.get('ogTitle') or
            ''
        )

        if title:
            # Clean up title
            clean_title = title.split('|')[0].split('–')[0].split('-')[0].strip()
            if clean_title:
                context_parts.append(f"This page is about: {clean_title}")

    # Always add domain context for technical framing
    domain_context = _generate_domain_context(url)
    context_parts.append(domain_context)

    result = ". ".join(context_parts) + "."

    logger.info(
        f"Generated hybrid context ({len(result)} chars): "
        f"{result[:80]}{'...' if len(result) > 80 else ''}"
    )

    return result


def get_context_statistics(context: Optional[str]) -> dict:
    """
    Get statistics about generated context.

    Useful for logging and monitoring context usage.

    Args:
        context: Generated context string

    Returns:
        Dictionary with context statistics
    """
    if not context:
        return {
            "enabled": False,
            "length": 0,
            "word_count": 0,
            "sentence_count": 0
        }

    sentences = [s.strip() for s in context.split('.') if s.strip()]

    return {
        "enabled": True,
        "length": len(context),
        "word_count": len(context.split()),
        "sentence_count": len(sentences),
        "preview": context[:100] + "..." if len(context) > 100 else context
    }


# Example usage
if __name__ == '__main__':
    # Mock scraped data for testing
    class MockScrapedData:
        def __init__(self):
            self.metadata = {
                'title': 'Example Product XY-1000 | Example Industrial',
                'description': (
                    'Industrial-grade hydraulic manifold system for CNC machining '
                    'applications with precision flow control and automated monitoring.'
                )
            }

    scraped_data = MockScrapedData()
    test_url = "https://your-site.com/products/example-product"

    # Test different strategies
    print("=== Testing Context Generation Strategies ===\n")

    for strategy in ['metadata', 'domain', 'hybrid']:
        print(f"\n--- Strategy: {strategy} ---")
        context = generate_translation_context(scraped_data, test_url, strategy=strategy)
        print(f"Context: {context}")

        stats = get_context_statistics(context)
        print(f"Stats: {stats['word_count']} words, {stats['sentence_count']} sentences")
