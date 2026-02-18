"""
Web scraping module using Firecrawl MCP Server via stdio.

This module uses the Model Context Protocol (MCP) to communicate with Firecrawl's
web scraping service. It does NOT use the Firecrawl Python SDK.

Architecture:
    - Transport: stdio (spawns Node.js process)
    - Command: npx -y firecrawl-mcp
    - Protocol: Model Context Protocol (MCP) over stdio streams
    - Tool: Uses 'firecrawl_scrape' MCP tool
    - Response: Returns Document objects with 'markdown', 'html', 'metadata' fields

Why stdio instead of HTTP/SSE:
    HTTP/SSE MCP transport was investigated for production readiness but encountered
    compatibility issues between the Python MCP SDK (mcp.client.sse.sse_client) and
    the Node.js Firecrawl MCP server implementation. The server expects a sessionId
    parameter that the Python client doesn't provide.

    Options considered:
    1. stdio transport (current) - ✓ Works but spawns process per session
    2. HTTP/SSE transport - ✗ Protocol mismatch between Python/Node implementations
    3. Firecrawl Python SDK - Would work but doesn't use MCP protocol

Production Considerations:
    The stdio implementation has these characteristics:
    - Requires Node.js/npx in deployment environment
    - Spawns new process for each scraping session
    - Process overhead acceptable for POC, consider alternatives for high-volume production

    For production, consider:
    - Using Firecrawl Python SDK directly (no MCP, simpler)
    - Self-hosting MCP server with proper HTTP/SSE Python client support
    - Persistent MCP connection pooling

Environment Variables:
    FIRECRAWL_API_KEY: Required API key for Firecrawl API
"""
import os
import logging
import time
import asyncio
from pathlib import Path
from dotenv import load_dotenv
from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client
from .rate_limiter import RateLimiter

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# Load .env from root directory
try:
    root_dir = Path(__file__).parent.parent.parent.parent
    env_path = root_dir / '.env'
    if env_path.exists():
        load_dotenv(dotenv_path=env_path)
        logger.info(f".env file loaded from {env_path}")
    else:
        logger.warning(f".env file not found at {env_path}")
except Exception as e:
    logger.error(f"Error loading .env file: {e}")

# Initialize RateLimiter
# As per PRD, default is 2 seconds delay between requests
firecrawl_rate_limiter = RateLimiter(delay_between_requests=2.0)


async def _scrape_with_mcp(url: str) -> dict:
    """
    Internal async function to scrape URL using Firecrawl MCP server via stdio.

    This function spawns a Firecrawl MCP server process via npx and communicates
    with it using the Model Context Protocol over stdio streams.

    Args:
        url: The URL to scrape

    Returns:
        dict: Response from Firecrawl with 'markdown', 'html', 'metadata' fields

    Raises:
        ValueError: If FIRECRAWL_API_KEY is not set
        Exception: If MCP tool call fails
    """
    firecrawl_api_key = os.getenv("FIRECRAWL_API_KEY")
    if not firecrawl_api_key:
        raise ValueError("FIRECRAWL_API_KEY not found in environment variables")

    # Configure MCP server to spawn via stdio
    server_params = StdioServerParameters(
        command="npx",
        args=["-y", "firecrawl-mcp"],
        env={
            "FIRECRAWL_API_KEY": firecrawl_api_key
        }
    )

    # Connect to MCP server via stdio
    async with stdio_client(server_params) as (read, write):
        async with ClientSession(read, write) as session:
            # Initialize the MCP session
            await session.initialize()

            # Call the firecrawl_scrape tool
            result = await session.call_tool(
                "firecrawl_scrape",
                arguments={
                    "url": url,
                    "formats": ["markdown"],
                    "onlyMainContent": True,
                    "removeBase64Images": True,
                    "excludeTags": [
                        # Consent/Cookie banners
                        "div[x-data='consentBanner']",
                        "div[class*='cookie']",
                        "div[class*='consent']",
                        "div[id*='cookie']",

                        # Browser compatibility messages (IE warnings, etc.)
                        "noscript",
                        "div[class*='browser']",
                        "div[class*='ie-']",
                        "div[class*='unsupported']",
                        "div[class*='outdated']",
                        "div[id*='browser']",

                        # Captcha elements (hCaptcha, reCAPTCHA, etc.)
                        "div[class*='captcha']",
                        "div[class*='recaptcha']",
                        "div[class*='hcaptcha']",
                        "div[id*='captcha']",
                        "div[id*='hcaptcha']",
                        "iframe[src*='captcha']",
                        "iframe[src*='hcaptcha']",

                        # Language selectors and translation UI
                        "select[class*='language']",
                        "select[class*='lang']",
                        "div[class*='language-selector']",
                        "div[class*='lang-selector']",
                        "div[class*='language-picker']",
                        "div[class*='lang-picker']",
                        "div[id*='language-selector']",
                        "div[id*='google_translate']",
                        "div[class*='gtranslate']",
                        "div[class*='skiptranslate']",

                        # Notification/alert banners
                        "div[class*='notification']",
                        "div[class*='alert']",
                        "div[class*='banner']",

                        # Navigation and UI elements
                        "nav",
                        "header",
                        "footer",

                        # Media elements
                        "img",
                        "figure",
                        "figcaption",
                        "video"
                    ]
                }
            )

            if result.isError:
                raise Exception(f"MCP tool error: {result.content}")

            # Parse the response
            # MCP returns content as list of text/image content blocks
            response_data = {}
            for content in result.content:
                if hasattr(content, 'text'):
                    # The response is typically JSON-encoded
                    import json
                    response_data = json.loads(content.text)
                    break

            return response_data


def scrape_url(url: str, max_retries: int = 3):
    """
    Scrape a URL using Firecrawl MCP server via stdio.

    This is the main entry point for web scraping. It spawns a Firecrawl MCP
    server process and communicates via the Model Context Protocol.

    Args:
        url: The URL to scrape
        max_retries: Maximum number of retry attempts (default: 3)

    Returns:
        object: Document-like object with 'markdown', 'html', 'metadata' attributes,
                or dict with error information if scraping fails

    Example:
        >>> result = scrape_url('https://example.com')
        >>> if hasattr(result, 'markdown'):
        ...     print(result.markdown)
        ... else:
        ...     print(f"Error: {result['error']}")
    """
    last_exception = None

    for attempt in range(max_retries):
        try:
            firecrawl_rate_limiter.wait_if_needed()
            logger.info(f"Scraping URL: {url} (Attempt {attempt + 1})")

            # Run the async MCP scraping function
            response_data = asyncio.run(_scrape_with_mcp(url))

            # Convert response to document-like object for compatibility
            class Document:
                """Document object representing scraped content."""
                def __init__(self, data):
                    self.markdown = data.get('markdown', '')
                    self.html = data.get('html', '')
                    self.raw_html = data.get('rawHtml', '')
                    self.metadata = data.get('metadata', {})

            scraped_data = Document(response_data)
            logger.info(f"Successfully scraped URL: {url}")
            return scraped_data

        except Exception as e:
            last_exception = e
            # Extract actual error message from nested exceptions (especially ExceptionGroup)
            error_msg = str(e)
            temp_exc = e
            while temp_exc:
                if hasattr(temp_exc, 'exceptions') and temp_exc.exceptions:
                    # ExceptionGroup - get first nested exception
                    temp_exc = temp_exc.exceptions[0]
                    error_msg = str(temp_exc)
                elif hasattr(temp_exc, '__context__') and temp_exc.__context__:
                    temp_exc = temp_exc.__context__
                    error_msg = str(temp_exc)
                else:
                    break

            # Extract text from TextContent if present (for MCP errors)
            if "TextContent" in error_msg and "text=" in error_msg:
                import re
                match = re.search(r'text="([^"]*)"', error_msg)
                if match:
                    error_msg = match.group(1)

            error_code = "SCRAPE_UNKNOWN_ERROR"
            if isinstance(e, TimeoutError):
                error_code = "SCRAPE_TIMEOUT"
            elif "404" in error_msg:
                error_code = "SCRAPE_404"
            elif "403" in error_msg:
                error_code = "SCRAPE_403"
            elif "rate_limit" in error_msg.lower():
                error_code = "SCRAPE_RATE_LIMIT"
            elif "insufficient credits" in error_msg.lower() or "credits" in error_msg.lower():
                error_code = "SCRAPE_INSUFFICIENT_CREDITS"

            logger.error(f"Error scraping {url}: {error_code} - {error_msg}")

            if error_code in ["SCRAPE_TIMEOUT", "SCRAPE_RATE_LIMIT", "SCRAPE_NETWORK_ERROR"]:
                wait_time = 2 ** attempt
                logger.info(f"Retrying in {wait_time} seconds...")
                time.sleep(wait_time)
            else:
                break

    logger.error(f"Failed to scrape {url} after {max_retries} attempts.")
    return {
        "url": url,
        "status": "failed",
        "error": {
            "code": error_code,
            "message": str(last_exception)
        }
    }


if __name__ == '__main__':
    # Example usage:
    test_url = "https://your-site.com/example-page"
    scraped_content = scrape_url(test_url)
    if scraped_content:
        if hasattr(scraped_content, 'markdown'):
            print(f"Scraped {len(scraped_content.markdown)} characters")
            print(scraped_content.markdown[:500])
        else:
            print(scraped_content)
