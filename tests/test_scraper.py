import pytest
from unittest.mock import patch, MagicMock, AsyncMock
from poc_deepl_translations.src.scraper import scrape_url


@pytest.fixture
def mock_mcp_scrape():
    """Fixture to mock the MCP scraping function."""
    with patch('poc_deepl_translations.src.scraper._scrape_with_mcp', new_callable=AsyncMock) as mock:
        yield mock


def test_scrape_url_success(mock_mcp_scrape):
    """Tests successful scraping of a URL using MCP."""
    # Mock the MCP response data
    mock_mcp_scrape.return_value = {
        'markdown': 'mocked scraped data',
        'html': '<html>mocked</html>',
        'metadata': {'title': 'Test'}
    }

    url = "http://example.com"
    result = scrape_url(url)

    # Assert that the MCP function was called
    mock_mcp_scrape.assert_called_once_with(url)

    # Assert that the result is a Document-like object
    assert result is not None
    assert hasattr(result, 'markdown')
    assert result.markdown == 'mocked scraped data'
    assert hasattr(result, 'html')
    assert result.html == '<html>mocked</html>'


def test_scrape_url_failure(mock_mcp_scrape):
    """Tests failed scraping of a URL after retries."""
    # Configure the mock to raise an exception
    mock_mcp_scrape.side_effect = TimeoutError("Scraping timed out")

    url = "http://example.com/fail"
    result = scrape_url(url)

    # Assert that the MCP function was called multiple times due to retries
    assert mock_mcp_scrape.call_count > 1

    # Assert that the result indicates failure
    assert isinstance(result, dict)
    assert result['status'] == 'failed'
    assert result['error']['code'] == 'SCRAPE_TIMEOUT'
