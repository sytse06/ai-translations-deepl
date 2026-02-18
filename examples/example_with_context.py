"""
Example: Using the context parameter with DeepL translations.

This script demonstrates how to use the context generator to improve
translation quality for technical content.

Usage:
    PYTHONPATH=src uv run python src/poc_deepl_translations/examples/example_with_context.py
"""

import sys
from pathlib import Path

# Add src to path for imports
sys.path.insert(0, str(Path(__file__).parent.parent.parent))

from poc_deepl_translations.src.scraper import scrape_url
from poc_deepl_translations.src.translator import translate_text
from poc_deepl_translations.src.context_generator import (
    generate_translation_context,
    get_context_statistics
)


def compare_with_without_context(url: str, target_lang: str = "NL"):
    """
    Compare translation quality with and without context parameter.

    Args:
        url: URL to scrape and translate
        target_lang: Target language code (NL, DE, FR)
    """
    print(f"\n{'='*80}")
    print(f"Comparing translations WITH and WITHOUT context")
    print(f"URL: {url}")
    print(f"Target Language: {target_lang}")
    print(f"{'='*80}\n")

    # Step 1: Scrape the URL
    print("1. Scraping URL...")
    scraped_data = scrape_url(url)

    if not hasattr(scraped_data, 'markdown'):
        print(f"❌ Scraping failed: {scraped_data}")
        return

    source_text = scraped_data.markdown
    print(f"✓ Scraped {len(source_text)} characters\n")

    # For demonstration, use just first 500 chars
    source_text = source_text[:500]
    print(f"Source text preview:\n{source_text[:200]}...\n")

    # Step 2: Generate context
    print("2. Generating translation context...")
    context = generate_translation_context(scraped_data, url, strategy="hybrid")

    if context:
        stats = get_context_statistics(context)
        print(f"✓ Generated context:")
        print(f"   Strategy: hybrid")
        print(f"   Length: {stats['length']} characters")
        print(f"   Words: {stats['word_count']}")
        print(f"   Content: {context}\n")
    else:
        print("⚠ No context generated\n")

    # Step 3: Translate WITHOUT context
    print("3. Translating WITHOUT context...")
    result_without = translate_text(
        source_text,
        target_lang,
        source_lang="EN"
    )

    if result_without and 'translations' in result_without:
        translation_without = result_without['translations'][0]['text']
        print(f"✓ Translation (no context):")
        print(f"   {translation_without[:200]}...\n")
    else:
        print("❌ Translation failed\n")
        return

    # Step 4: Translate WITH context
    print("4. Translating WITH context...")
    result_with = translate_text(
        source_text,
        target_lang,
        source_lang="EN",
        context=context  # This is the key difference!
    )

    if result_with and 'translations' in result_with:
        translation_with = result_with['translations'][0]['text']
        print(f"✓ Translation (with context):")
        print(f"   {translation_with[:200]}...\n")
    else:
        print("❌ Translation failed\n")
        return

    # Step 5: Compare
    print("5. Comparison:")
    print(f"\n{'─'*80}")
    print("WITHOUT CONTEXT:")
    print(f"{'─'*80}")
    print(translation_without[:300])
    print(f"\n{'─'*80}")
    print("WITH CONTEXT:")
    print(f"{'─'*80}")
    print(translation_with[:300])
    print(f"\n{'─'*80}\n")

    # Check for differences
    if translation_without != translation_with:
        print("📊 Result: Translations DIFFER (context had an effect)")
    else:
        print("📊 Result: Translations are IDENTICAL (context had no effect)")

    print(f"\n{'='*80}\n")


def demonstrate_context_strategies(url: str):
    """
    Demonstrate different context generation strategies.

    Args:
        url: URL to test
    """
    print(f"\n{'='*80}")
    print(f"Testing different context strategies")
    print(f"URL: {url}")
    print(f"{'='*80}\n")

    # Scrape once
    scraped_data = scrape_url(url)
    if not hasattr(scraped_data, 'markdown'):
        print(f"❌ Scraping failed")
        return

    strategies = ['metadata', 'domain', 'hybrid']

    for strategy in strategies:
        print(f"\n--- Strategy: {strategy} ---")
        context = generate_translation_context(scraped_data, url, strategy=strategy)

        if context:
            stats = get_context_statistics(context)
            print(f"Length: {stats['length']} chars | Words: {stats['word_count']}")
            print(f"Context: {context}")
        else:
            print("No context generated")

    print(f"\n{'='*80}\n")


if __name__ == '__main__':
    # Test URLs
    test_url = "https://your-site.com/example-page"

    # Example 1: Compare with/without context
    print("\n🔬 EXAMPLE 1: Comparing translation quality\n")
    compare_with_without_context(test_url, target_lang="NL")

    # Example 2: Different context strategies
    print("\n🔬 EXAMPLE 2: Testing context strategies\n")
    demonstrate_context_strategies(test_url)

    # Example 3: Show how to integrate into existing workflow
    print("\n🔬 EXAMPLE 3: Integration example\n")
    print("="*80)
    print("How to add context to your existing translation workflow:")
    print("="*80)
    print("""
# Before (without context):
dutch_translation = translate_text(
    source_text,
    "NL",
    glossary_id=GLOSSARY_IDS.get('nl')
)

# After (with context):
from poc_deepl_translations.src.context_generator import generate_translation_context

# Generate context once per URL
context = generate_translation_context(scraped_data, url)

# Pass context to all translations
dutch_translation = translate_text(
    source_text,
    "NL",
    context=context,  # Add this line
    glossary_id=GLOSSARY_IDS.get('nl')
)

german_translation = translate_text(
    source_text,
    "DE",
    context=context,  # Same context for all languages
    glossary_id=GLOSSARY_IDS.get('de')
)
""")
    print("="*80)
    print("\nℹ️  Remember: Context is FREE (not billed) and can improve quality!")
    print("="*80 + "\n")
