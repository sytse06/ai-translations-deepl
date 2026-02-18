#!/usr/bin/env python3
"""
Scrape SEO metadata (title, meta description) from website pages using Firecrawl MCP.

This script:
1. Takes a list of URLs (from file, CSV, or crawls a base URL)
2. Scrapes each URL using Firecrawl MCP via stdio transport
3. Extracts page title and meta description
4. Outputs to CSV

Modes:
- Crawl mode: Discover URLs from a base URL (e.g., https://your-site.com/nl)
- URL file mode: Read URLs from a text file
- Dutch CSV mode: Generate URLs by replacing /nl with target language

Usage:
    # Crawl mode
    PYTHONPATH=src uv run python -m poc_deepl_translations.src.scrape_seo_metadata \
        --crawl-mode --base-url https://your-site.com/nl -o output.csv --max-urls 150

    # URL file mode
    PYTHONPATH=src uv run python -m poc_deepl_translations.src.scrape_seo_metadata \
        -i urls.txt -o output.csv --lang en
"""

import os
import csv
import json
import logging
import argparse
import asyncio
from pathlib import Path
from typing import List, Dict
from urllib.parse import urlparse
from bs4 import BeautifulSoup
from tqdm import tqdm

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client
from dotenv import load_dotenv

# Load environment variables
root_dir = Path(__file__).parent.parent.parent.parent
env_path = root_dir / '.env'
if env_path.exists():
    load_dotenv(dotenv_path=env_path)

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


async def discover_urls_via_crawl(base_url: str, api_key: str, max_urls: int = 150) -> List[str]:
    """
    Discover URLs by crawling a base URL using Firecrawl MCP crawl tool.

    Args:
        base_url: The base URL to crawl (e.g., https://your-site.com/nl)
        api_key: Firecrawl API key
        max_urls: Maximum number of URLs to discover (default: 150)

    Returns:
        List of discovered URLs
    """
    logger.info(f"Starting crawl from base URL: {base_url}")
    logger.info(f"Max URLs: {max_urls}")

    # Set up Firecrawl MCP server via stdio
    server = StdioServerParameters(
        command="npx",
        args=["-y", "firecrawl-mcp"],
        env={**os.environ, "FIRECRAWL_API_KEY": api_key}
    )

    try:
        async with stdio_client(server) as (read, write):
            async with ClientSession(read, write) as session:
                await session.initialize()

                # Call firecrawl_crawl tool
                logger.info("Initiating crawl...")
                crawl_result = await session.call_tool(
                    "firecrawl_crawl",
                    arguments={
                        "url": base_url,
                        "limit": max_urls,
                        "scrapeOptions": {
                            "formats": ["markdown"]
                        }
                    }
                )

                if not crawl_result or not crawl_result.content:
                    logger.error("No crawl result returned")
                    return []

                # Extract crawl operation ID from result
                crawl_id = None
                for item in crawl_result.content:
                    if hasattr(item, 'text'):
                        try:
                            data = json.loads(item.text)
                            if 'id' in data:
                                crawl_id = data['id']
                                break
                        except json.JSONDecodeError:
                            continue

                if not crawl_id:
                    logger.error("Could not extract crawl ID from result")
                    return []

                logger.info(f"Crawl started with ID: {crawl_id}")

                # Poll for crawl status
                max_attempts = 60  # 5 minutes max (60 * 5 seconds)
                attempt = 0

                while attempt < max_attempts:
                    await asyncio.sleep(5)  # Wait 5 seconds between checks
                    attempt += 1

                    status_result = await session.call_tool(
                        "firecrawl_check_crawl_status",
                        arguments={"id": crawl_id}
                    )

                    if not status_result or not status_result.content:
                        logger.warning(f"No status result (attempt {attempt}/{max_attempts})")
                        continue

                    # Parse status
                    status_data = None
                    for item in status_result.content:
                        if hasattr(item, 'text'):
                            try:
                                status_data = json.loads(item.text)
                                break
                            except json.JSONDecodeError:
                                continue

                    if not status_data:
                        continue

                    status = status_data.get('status')
                    logger.info(f"Crawl status: {status} (attempt {attempt}/{max_attempts})")

                    if status == 'completed':
                        # Debug: Log the full response structure
                        logger.info(f"DEBUG: status_data keys: {list(status_data.keys())}")
                        logger.info(f"DEBUG: status_data type: {type(status_data)}")
                        logger.info(f"DEBUG: Full status_data: {json.dumps(status_data, indent=2)[:1000]}")  # First 1000 chars

                        # Extract URLs from crawl results
                        urls = []
                        data = status_data.get('data', [])

                        logger.info(f"DEBUG: data type: {type(data)}, length: {len(data) if isinstance(data, list) else 'N/A'}")

                        if isinstance(data, list):
                            for idx, page in enumerate(data):
                                if isinstance(page, dict):
                                    # Try different possible URL locations
                                    url = None

                                    # Option 1: Direct 'url' field
                                    if 'url' in page:
                                        url = page['url']
                                    # Option 2: In metadata.sourceURL
                                    elif 'metadata' in page and isinstance(page['metadata'], dict):
                                        metadata = page['metadata']
                                        if 'sourceURL' in metadata:
                                            url = metadata['sourceURL']
                                        elif 'url' in metadata:
                                            url = metadata['url']

                                    if url:
                                        urls.append(url)
                                        if idx < 3:  # Log first 3 for debugging
                                            logger.info(f"DEBUG: Found URL: {url}")
                                    elif idx < 3:  # Debug first 3 pages if no URL found
                                        logger.info(f"DEBUG: page {idx} keys: {list(page.keys())}")
                                        if 'metadata' in page:
                                            logger.info(f"DEBUG: page {idx} metadata keys: {list(page['metadata'].keys())}")

                        logger.info(f"✓ Crawl completed! Discovered {len(urls)} URLs")
                        return urls

                    elif status == 'failed':
                        logger.error(f"Crawl failed: {status_data.get('error', 'Unknown error')}")
                        return []

                logger.warning("Crawl timed out after maximum attempts")
                return []

    except Exception as e:
        logger.error(f"Error during crawl: {e}")
        return []


async def scrape_page_metadata(url: str, api_key: str) -> Dict:
    """
    Scrape a single page and extract SEO metadata.

    Returns dict with:
        - url: The page URL
        - title: Page title
        - meta_desc: Meta description
    """
    logger.info(f"Scraping: {url}")

    # Set up Firecrawl MCP server via stdio
    server = StdioServerParameters(
        command="npx",
        args=["-y", "firecrawl-mcp"],
        env={**os.environ, "FIRECRAWL_API_KEY": api_key}
    )

    try:
        async with stdio_client(server) as (read, write):
            async with ClientSession(read, write) as session:
                await session.initialize()

                # Call firecrawl_scrape tool
                result = await session.call_tool(
                    "firecrawl_scrape",
                    arguments={
                        "url": url,
                        "formats": ["html", "markdown"]
                    }
                )

                if not result or not result.content:
                    logger.error(f"No content returned for {url}")
                    return {"url": url, "title": "", "meta_desc": ""}

                # Parse Firecrawl response (it returns JSON)
                title = ""
                meta_desc = ""

                for item in result.content:
                    if hasattr(item, 'text'):
                        try:
                            # Parse JSON response
                            data = json.loads(item.text)

                            # Option 1: Extract from metadata (most reliable)
                            if 'metadata' in data:
                                metadata = data['metadata']
                                # Try ogTitle first (cleaner), then fall back to title
                                title = metadata.get('ogTitle', '') or metadata.get('title', '')
                                # Try ogDescription first, then fall back to description
                                meta_desc = metadata.get('ogDescription', '') or metadata.get('description', '')

                                # Strip whitespace and newlines
                                title = ' '.join(title.split()).strip()
                                meta_desc = ' '.join(meta_desc.split()).strip()

                            # Option 2: Parse HTML if metadata is empty
                            if not title and 'html' in data:
                                soup = BeautifulSoup(data['html'], 'html.parser')
                                title_tag = soup.find('title')
                                title = title_tag.get_text(strip=True) if title_tag else ""

                            if not meta_desc and 'html' in data:
                                soup = BeautifulSoup(data['html'], 'html.parser')
                                meta_desc_tag = soup.find('meta', attrs={'name': 'description'})
                                meta_desc = meta_desc_tag.get('content', '').strip() if meta_desc_tag else ""

                            # Option 3: Try rawHtml if html is not available
                            if (not title or not meta_desc) and 'rawHtml' in data:
                                soup = BeautifulSoup(data['rawHtml'], 'html.parser')
                                if not title:
                                    title_tag = soup.find('title')
                                    title = title_tag.get_text(strip=True) if title_tag else ""
                                if not meta_desc:
                                    meta_desc_tag = soup.find('meta', attrs={'name': 'description'})
                                    meta_desc = meta_desc_tag.get('content', '').strip() if meta_desc_tag else ""

                            break  # Found data, stop iterating

                        except json.JSONDecodeError:
                            # Not JSON, might be plain text - try parsing as HTML
                            text = item.text
                            if '<html' in text.lower() or '<head' in text.lower():
                                soup = BeautifulSoup(text, 'html.parser')
                                title_tag = soup.find('title')
                                title = title_tag.get_text(strip=True) if title_tag else ""
                                meta_desc_tag = soup.find('meta', attrs={'name': 'description'})
                                meta_desc = meta_desc_tag.get('content', '').strip() if meta_desc_tag else ""
                                break

                if not title and not meta_desc:
                    logger.warning(f"No metadata found for {url}")
                else:
                    logger.info(f"✓ Scraped {url}: title='{title[:50]}...', desc='{meta_desc[:50]}...'")

                return {
                    "url": url,
                    "title": title,
                    "meta_desc": meta_desc
                }

    except Exception as e:
        logger.error(f"Error scraping {url}: {e}")
        return {"url": url, "title": "", "meta_desc": ""}


async def scrape_all_pages(urls: List[str], api_key: str) -> List[Dict]:
    """Scrape all pages sequentially (to respect rate limits)."""
    results = []

    for url in tqdm(urls, desc="Scraping pages"):
        result = await scrape_page_metadata(url, api_key)
        results.append(result)
        # Add a small delay between requests
        await asyncio.sleep(2)

    return results


def write_to_csv(results: List[Dict], output_file: str):
    """Write scraped results to CSV file."""
    with open(output_file, 'w', newline='', encoding='utf-8') as f:
        writer = csv.writer(f)

        # Write header
        writer.writerow(['URL', 'Page Title', 'Meta Description'])

        # Write data for each page
        for result in results:
            url = result['url']
            title = result['title']
            meta_desc = result['meta_desc']
            writer.writerow([url, title, meta_desc])

    logger.info(f"✅ CSV file generated: {output_file}")
    logger.info(f"📊 Total pages: {len(results)}")


def generate_urls_from_dutch(dutch_csv: str, target_lang: str = "en") -> List[str]:
    """Generate English/German URLs by reading Dutch CSV and replacing /nl with target lang."""
    urls = []
    with open(dutch_csv, 'r', encoding='utf-8') as f:
        reader = csv.DictReader(f)
        seen_urls = set()
        for row in reader:
            dutch_url = row['URL']
            # Replace /nl with target language
            target_url = dutch_url.replace('/nl', f'/{target_lang}')
            if target_url not in seen_urls:
                urls.append(target_url)
                seen_urls.add(target_url)

    logger.info(f"Generated {len(urls)} unique {target_lang.upper()} URLs from Dutch CSV")
    return urls


def extract_lang_from_url(url: str) -> str:
    """Extract language code from URL path (e.g., /nl, /en, /de)."""
    parsed = urlparse(url)
    path_parts = parsed.path.strip('/').split('/')

    # Common language codes
    lang_codes = ['nl', 'en', 'de', 'fr', 'es', 'it', 'pt']

    for part in path_parts:
        if part in lang_codes:
            return part

    return 'unknown'


async def main_async(args):
    """Async main function."""
    api_key = os.getenv("FIRECRAWL_API_KEY")
    if not api_key:
        logger.error("FIRECRAWL_API_KEY not found in environment variables")
        return

    # Get URLs based on mode
    if args.crawl_mode:
        if not args.base_url:
            logger.error("--base-url is required when using --crawl-mode")
            return

        logger.info(f"=== CRAWL MODE ===")
        logger.info(f"Base URL: {args.base_url}")
        logger.info(f"Max URLs: {args.max_urls}")

        # Discover URLs via crawling
        urls = await discover_urls_via_crawl(args.base_url, api_key, args.max_urls)

        if not urls:
            logger.error("No URLs discovered from crawl")
            return

        # Extract language from base URL for organization
        detected_lang = extract_lang_from_url(args.base_url)
        logger.info(f"Detected language: {detected_lang}")

    elif args.urls_file:
        logger.info(f"=== URL FILE MODE ===")
        with open(args.urls_file, 'r') as f:
            urls = [line.strip() for line in f if line.strip()]
        logger.info(f"Loaded {len(urls)} URLs from file")

    elif args.from_dutch_csv:
        logger.info(f"=== DUTCH CSV MODE ===")
        urls = generate_urls_from_dutch(args.from_dutch_csv, args.lang)

    else:
        logger.error("Must provide one of: --crawl-mode (with --base-url), --urls-file, or --from-dutch-csv")
        return

    logger.info(f"Scraping {len(urls)} URLs...")

    # Scrape all pages
    results = await scrape_all_pages(urls, api_key)

    # Write to CSV
    write_to_csv(results, args.output)


def main():
    parser = argparse.ArgumentParser(
        description="Scrape SEO metadata from website pages using Firecrawl MCP"
    )

    # Mode selection
    parser.add_argument(
        "--crawl-mode",
        action="store_true",
        help="Enable crawl mode to discover URLs from a base URL"
    )

    # Crawl mode parameters
    parser.add_argument(
        "--base-url",
        help="Base URL to crawl (e.g., https://your-site.com/nl) - required for --crawl-mode"
    )
    parser.add_argument(
        "--max-urls",
        type=int,
        default=150,
        help="Maximum number of URLs to discover in crawl mode (default: 150)"
    )

    # Backward compatibility modes
    parser.add_argument(
        "-i", "--urls-file",
        help="File containing list of URLs to scrape (one per line)"
    )
    parser.add_argument(
        "--from-dutch-csv",
        help="Generate URLs from Dutch CSV by replacing /nl with target language"
    )

    # Output and language
    parser.add_argument(
        "-o", "--output",
        required=True,
        help="Output CSV file path"
    )
    parser.add_argument(
        "--lang",
        default="en",
        choices=["en", "de", "fr", "es"],
        help="Target language code for URL generation (default: en) - used with --from-dutch-csv"
    )

    args = parser.parse_args()

    # Run async main
    asyncio.run(main_async(args))


if __name__ == "__main__":
    main()
