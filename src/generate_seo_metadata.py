#!/usr/bin/env python3
"""
Generate SEO metadata for tutorial pages using AI (OpenRouter API).

This script:
1. Crawls tutorial pages from a base URL
2. Extracts heading and content from each page
3. Uses OpenRouter API (with fallback models) to generate SEO-optimized metadata
4. Outputs results to CSV for review and import to Statamic CMS

Usage:
    PYTHONPATH=src uv run python -m poc_deepl_translations.src.generate_seo_metadata \
        --base-url https://your-site.com/tutorials \
        --output src/poc_deepl_translations/data/tutorial_seo_metadata.csv
"""

import os
import csv
import json
import asyncio
import argparse
import logging
from pathlib import Path
from typing import List, Dict, Optional
from dataclasses import dataclass
from dotenv import load_dotenv
from openai import OpenAI
import time

# Load environment variables
root_dir = Path(__file__).parent.parent.parent.parent
env_path = root_dir / '.env'
if env_path.exists():
    load_dotenv(dotenv_path=env_path)

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


@dataclass
class PageContent:
    """Extracted content from a tutorial page."""
    url: str
    heading: str
    current_title: str
    current_description: str
    content_snippet: str
    markdown: str


@dataclass
class GeneratedMetadata:
    """AI-generated SEO metadata."""
    url: str
    current_title: str
    current_description: str
    generated_title: str
    generated_description: str
    content_snippet: str
    needs_review: bool
    generation_error: Optional[str] = None


class SEOMetadataGenerator:
    """Generator for SEO metadata using OpenRouter API."""

    def __init__(
        self,
        openrouter_api_key: str,
        primary_model: str,
        secondary_model: str,
        target_language: str = "en",
        site_url: str = "https://your-site.com",
        site_name: str = "Your Site"
    ):
        """
        Initialize SEO metadata generator.

        Args:
            openrouter_api_key: OpenRouter API key
            primary_model: Primary model to use (e.g., 'anthropic/claude-3.5-sonnet')
            secondary_model: Fallback model if primary fails
            target_language: Target language code (en, de, nl, fr)
            site_url: Site URL for OpenRouter rankings
            site_name: Site name for OpenRouter rankings
        """
        self.client = OpenAI(
            base_url="https://openrouter.ai/api/v1",
            api_key=openrouter_api_key
        )
        self.primary_model = primary_model
        self.secondary_model = secondary_model
        self.target_language = target_language
        self.site_url = site_url
        self.site_name = site_name

    async def crawl_tutorials(self, base_url: str, max_urls: int = 150) -> List[str]:
        """
        Crawl tutorial pages and return list of URLs.

        Uses existing scrape_seo_metadata.py crawl logic.

        Args:
            base_url: Base URL to crawl (e.g., https://your-site.com/tutorials)
            max_urls: Maximum URLs to discover

        Returns:
            List of discovered URLs
        """
        from poc_deepl_translations.src.scrape_seo_metadata import discover_urls_via_crawl

        api_key = os.getenv("FIRECRAWL_API_KEY")
        if not api_key:
            raise ValueError("FIRECRAWL_API_KEY not found in environment")

        logger.info(f"Crawling {base_url}...")
        urls = await discover_urls_via_crawl(base_url, api_key, max_urls)
        logger.info(f"Discovered {len(urls)} URLs")

        return urls

    async def extract_content(self, url: str) -> PageContent:
        """
        Extract content from a tutorial page.

        Args:
            url: Page URL to extract content from

        Returns:
            PageContent object with extracted data
        """
        from poc_deepl_translations.src.scrape_seo_metadata import scrape_page_metadata

        api_key = os.getenv("FIRECRAWL_API_KEY")
        if not api_key:
            raise ValueError("FIRECRAWL_API_KEY not found in environment")

        # Scrape page
        result = await scrape_page_metadata(url, api_key)

        # Extract heading from markdown (first H1)
        heading = ""
        content_snippet = ""
        markdown = result.get('markdown', '')

        if markdown:
            lines = markdown.split('\n')
            for line in lines:
                if line.startswith('# ') and not heading:
                    heading = line[2:].strip()
                elif line.strip() and not line.startswith('#') and not line.startswith('['):
                    # Start collecting content after heading
                    if heading:
                        content_snippet = '\n'.join(lines[lines.index(line):lines.index(line) + 10])
                        break

        # Clean content snippet (remove excess newlines, take first ~500 chars)
        content_snippet = ' '.join(content_snippet.split())[:500]

        return PageContent(
            url=url,
            heading=heading or result.get('title', ''),
            current_title=result.get('title', ''),
            current_description=result.get('meta_desc', ''),
            content_snippet=content_snippet,
            markdown=markdown
        )

    def generate_metadata(self, page_content: PageContent) -> Dict[str, str]:
        """
        Generate SEO metadata using OpenRouter API.

        Args:
            page_content: Extracted page content

        Returns:
            Dict with 'page_title' and 'meta_description'
        """
        prompt = self._build_prompt(page_content)

        # Try primary model first
        try:
            logger.info(f"Generating metadata with {self.primary_model}...")
            return self._call_api(prompt, self.primary_model)
        except Exception as e:
            logger.warning(f"Primary model failed: {e}, trying secondary model...")

            # Fallback to secondary model
            try:
                return self._call_api(prompt, self.secondary_model)
            except Exception as e2:
                logger.error(f"Secondary model also failed: {e2}")
                raise

    def _build_prompt(self, page_content: PageContent) -> str:
        """Build prompt for AI metadata generation."""

        # Language-specific instructions
        language_names = {
            'en': 'English',
            'de': 'German (Deutsch)',
            'nl': 'Dutch (Nederlands)',
            'fr': 'French (Français)'
        }

        language_instruction = f"IMPORTANT: Generate ALL metadata in {language_names.get(self.target_language, 'English')}."

        return f"""Generate SEO-optimized metadata for a software tutorial page.

{language_instruction}

Tutorial heading: {page_content.heading}
Content: {page_content.content_snippet}

Requirements:
- Page Title: 50-60 characters, include the product name and "Tutorial", action-oriented
- Meta Description: 150-160 characters, summarize key learning points, include the product name
- Target audience: Technical users of the product
- Tone: Professional, helpful, technical
- Language: {language_names.get(self.target_language, 'English')}

Return ONLY valid JSON in this exact format (no markdown, no code blocks):
{{
  "page_title": "...",
  "meta_description": "..."
}}"""

    def _call_api(self, prompt: str, model: str) -> Dict[str, str]:
        """
        Call OpenRouter API with the given prompt and model.

        Args:
            prompt: Prompt to send
            model: Model to use

        Returns:
            Dict with page_title and meta_description
        """
        response = self.client.chat.completions.create(
            extra_headers={
                "HTTP-Referer": self.site_url,
                "X-Title": self.site_name,
            },
            model=model,
            messages=[
                {
                    "role": "user",
                    "content": prompt
                }
            ],
            max_tokens=500,
            temperature=0.7
        )

        content = response.choices[0].message.content

        # Parse JSON response
        try:
            # Remove markdown code blocks if present
            if content.startswith('```'):
                content = content.split('```')[1]
                if content.startswith('json'):
                    content = content[4:]

            metadata = json.loads(content.strip())
            return metadata
        except json.JSONDecodeError as e:
            logger.error(f"Failed to parse JSON response: {content}")
            raise ValueError(f"Invalid JSON response from API: {e}")

    def validate_metadata(self, metadata: Dict[str, str]) -> bool:
        """
        Validate generated metadata quality.

        Returns:
            True if metadata needs review
        """
        title = metadata.get('page_title', '')
        description = metadata.get('meta_description', '')

        needs_review = False

        # Check title length
        if len(title) < 40 or len(title) > 70:
            logger.warning(f"Title length unusual: {len(title)} chars")
            needs_review = True

        # Check description length
        if len(description) < 140 or len(description) > 170:
            logger.warning(f"Description length unusual: {len(description)} chars")
            needs_review = True

        # Check for generic content
        if 'tutorial' not in title.lower():
            logger.warning("Title missing key terms")
            needs_review = True

        return needs_review

    async def process_all_pages(
        self,
        base_url: str,
        max_urls: int = 150,
        rate_limit_delay: float = 2.0,
        force: bool = False
    ) -> List[GeneratedMetadata]:
        """
        Process all tutorial pages: crawl, extract, generate metadata.

        Args:
            base_url: Base URL to crawl
            max_urls: Maximum URLs to process
            rate_limit_delay: Delay between API calls (seconds)
            force: If True, overwrite existing metadata; if False, skip pages with metadata

        Returns:
            List of GeneratedMetadata results
        """
        # Step 1: Crawl
        urls = await self.crawl_tutorials(base_url, max_urls)

        # Step 2: Extract and generate for each URL
        results = []

        for idx, url in enumerate(urls):
            logger.info(f"Processing {idx + 1}/{len(urls)}: {url}")

            try:
                # Extract content
                page_content = await self.extract_content(url)

                # Check if metadata already exists and is good (unless force=True)
                if not force and page_content.current_description and len(page_content.current_description.strip()) > 50:
                    logger.info(f"Skipping {url} - already has description (use --force to overwrite)")
                    results.append(GeneratedMetadata(
                        url=url,
                        current_title=page_content.current_title,
                        current_description=page_content.current_description,
                        generated_title="",
                        generated_description="",
                        content_snippet=page_content.content_snippet,
                        needs_review=False,
                        generation_error="Skipped - already has metadata"
                    ))
                    continue

                # Generate metadata
                metadata = self.generate_metadata(page_content)

                # Validate
                needs_review = self.validate_metadata(metadata)

                results.append(GeneratedMetadata(
                    url=url,
                    current_title=page_content.current_title,
                    current_description=page_content.current_description,
                    generated_title=metadata.get('page_title', ''),
                    generated_description=metadata.get('meta_description', ''),
                    content_snippet=page_content.content_snippet,
                    needs_review=needs_review
                ))

                logger.info(f"✓ Generated: {metadata.get('page_title', '')}")

                # Rate limiting
                time.sleep(rate_limit_delay)

            except Exception as e:
                logger.error(f"Error processing {url}: {e}")
                results.append(GeneratedMetadata(
                    url=url,
                    current_title="",
                    current_description="",
                    generated_title="",
                    generated_description="",
                    content_snippet="",
                    needs_review=True,
                    generation_error=str(e)
                ))

        return results

    def save_to_csv(self, results: List[GeneratedMetadata], output_path: str):
        """
        Save generated metadata to CSV.

        Args:
            results: List of GeneratedMetadata results
            output_path: Output CSV file path
        """
        with open(output_path, 'w', newline='', encoding='utf-8') as f:
            writer = csv.writer(f)

            # Write header
            writer.writerow([
                'URL',
                'Current Title',
                'Current Description',
                'Generated Title',
                'Generated Description',
                'Content Snippet',
                'Needs Review',
                'Error'
            ])

            # Write data
            for result in results:
                writer.writerow([
                    result.url,
                    result.current_title,
                    result.current_description,
                    result.generated_title,
                    result.generated_description,
                    result.content_snippet[:100] + '...' if len(result.content_snippet) > 100 else result.content_snippet,
                    'YES' if result.needs_review else 'NO',
                    result.generation_error or ''
                ])

        logger.info(f"✅ Saved results to {output_path}")
        logger.info(f"📊 Total pages: {len(results)}")
        logger.info(f"⚠️  Pages needing review: {sum(1 for r in results if r.needs_review)}")


async def main_async(args):
    """Async main function."""
    # Load API keys and models from env
    api_key = os.getenv("OPENROUTER_API_KEY")
    primary_model = os.getenv("OPENROUTER_PRIMARY_MODEL")
    secondary_model = os.getenv("OPENROUTER_SECONDARY_MODEL")

    if not api_key:
        logger.error("OPENROUTER_API_KEY not found in .env")
        return

    if not primary_model or not secondary_model:
        logger.error("OPENROUTER_PRIMARY_MODEL and OPENROUTER_SECONDARY_MODEL must be set in .env")
        return

    logger.info(f"Using primary model: {primary_model}")
    logger.info(f"Fallback model: {secondary_model}")
    logger.info(f"Target language: {args.language}")
    if args.force:
        logger.warning("Force mode enabled - will overwrite existing metadata")

    # Create generator
    generator = SEOMetadataGenerator(
        openrouter_api_key=api_key,
        primary_model=primary_model,
        secondary_model=secondary_model,
        target_language=args.language
    )

    # Process all pages
    results = await generator.process_all_pages(
        base_url=args.base_url,
        max_urls=args.max_urls,
        rate_limit_delay=args.rate_limit,
        force=args.force
    )

    # Save to CSV
    generator.save_to_csv(results, args.output)


def main():
    parser = argparse.ArgumentParser(
        description="Generate SEO metadata for tutorial pages using AI"
    )

    parser.add_argument(
        "--base-url",
        required=True,
        help="Base URL to crawl (e.g., https://your-site.com/tutorials)"
    )

    parser.add_argument(
        "-o", "--output",
        required=True,
        help="Output CSV file path"
    )

    parser.add_argument(
        "--language",
        choices=["en", "de", "nl", "fr"],
        default="en",
        help="Target language for metadata generation (default: en)"
    )

    parser.add_argument(
        "--force",
        action="store_true",
        help="Overwrite existing metadata (default: skip pages with existing metadata)"
    )

    parser.add_argument(
        "--max-urls",
        type=int,
        default=150,
        help="Maximum URLs to process (default: 150)"
    )

    parser.add_argument(
        "--rate-limit",
        type=float,
        default=2.0,
        help="Delay between API calls in seconds (default: 2.0)"
    )

    args = parser.parse_args()

    # Run async main
    asyncio.run(main_async(args))


if __name__ == "__main__":
    main()
