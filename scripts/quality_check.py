import os
import logging
from pathlib import Path
from dotenv import load_dotenv
import sys
import json

# Import using absolute paths from the package
from poc_deepl_translations.src.scraper import scrape_url

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

def check_firecrawl_api_key():
    """Validates the Firecrawl API key by making a test MCP call."""
    logger.info("--- Validating Firecrawl MCP Connection ---")
    firecrawl_api_key = os.getenv("FIRECRAWL_API_KEY")
    if not firecrawl_api_key:
        logger.error("FIRECRAWL_API_KEY not found.")
        return False

    try:
        # Test with a simple scrape using our MCP implementation
        result = scrape_url('https://www.google.com', max_retries=1)

        # Check if we got a successful result
        if hasattr(result, 'markdown') and result.markdown:
            logger.info("Firecrawl MCP connection is working.")
            return True
        else:
            logger.error(f"Firecrawl MCP test failed: {result}")
            return False
    except Exception as e:
        logger.error(f"Firecrawl MCP connection failed: {e}")
        return False

def check_env_file():
    """Check if .env file exists and has required variables."""
    logger.info("--- Checking .env file ---")
    root_dir = Path(__file__).parent.parent.parent.parent
    env_path = root_dir / '.env'

    if not env_path.exists():
        logger.error(f".env file not found at {env_path}")
        return False

    load_dotenv(dotenv_path=env_path)
    logger.info(f".env file loaded from {env_path}")

    required_vars = ['FIRECRAWL_API_KEY', 'DEEPL_API_KEY', 'HF_TOKEN']
    missing_vars = [var for var in required_vars if not os.getenv(var)]

    if missing_vars:
        logger.error(f"Missing required environment variables: {', '.join(missing_vars)}")
        return False

    logger.info("All required environment variables are present.")
    return True

def check_xcomet_model():
    """Check if xCOMET model can be loaded."""
    logger.info("--- Checking xCOMET Model ---")
    try:
        from poc_deepl_translations.src.quality_assessor import QualityAssessor

        logger.info("Attempting to load xCOMET model (this may take a few minutes on first run)...")
        assessor = QualityAssessor()

        # Quick test
        test_result, _ = assessor.assess_translation(
            source_text="Test sentence.",
            translation="Test zin.",
            target_language="nl"
        )

        if test_result and 'sentence_level' in test_result:
            logger.info(f"xCOMET model loaded successfully. Test score: {test_result['sentence_level']['overall_score']:.2f}")
            return True
        else:
            logger.error("xCOMET model test failed")
            return False

    except Exception as e:
        logger.error(f"xCOMET model check failed: {e}")
        return False

def check_deepl_api():
    """Check if DeepL API is accessible."""
    logger.info("--- Checking DeepL API ---")
    try:
        from poc_deepl_translations.src.translator import translate_text

        result = translate_text("Hello world", "NL")

        if result and 'translations' in result:
            logger.info("DeepL API is working correctly")
            return True
        else:
            logger.error("DeepL API test failed")
            return False

    except Exception as e:
        logger.error(f"DeepL API check failed: {e}")
        return False

def check_output_directories():
    """Check if required directories exist."""
    logger.info("--- Checking Output Directories ---")
    poc_dir = Path(__file__).parent.parent

    required_dirs = [
        poc_dir / 'results',
        poc_dir / 'logs',
        poc_dir / 'data'
    ]

    all_exist = True
    for dir_path in required_dirs:
        if not dir_path.exists():
            logger.warning(f"Directory missing: {dir_path}. Creating...")
            dir_path.mkdir(parents=True, exist_ok=True)
        else:
            logger.info(f"✓ {dir_path.name}/ exists")

    return True

def check_csv_input():
    """Check if input CSV exists and is valid."""
    logger.info("--- Checking Input CSV ---")
    csv_path = Path(__file__).parent.parent / 'data' / 'urls.csv'

    if not csv_path.exists():
        logger.warning(f"Input CSV not found at {csv_path}")
        logger.info("Create it with: url,priority,content_type")
        return False

    # Quick validation
    with open(csv_path, 'r') as f:
        first_line = f.readline()
        if 'url' not in first_line.lower():
            logger.error("CSV appears to be missing 'url' column header")
            return False

    logger.info(f"✓ Input CSV found at {csv_path}")
    return True

def main():
    """Runs all quality control checks."""
    logger.info("=== Starting Quality Control Checks ===")

    checks = {
        "Environment File": check_env_file(),
        "Output Directories": check_output_directories(),
        "Input CSV": check_csv_input(),
        "Firecrawl MCP": False,
        "DeepL API": False,
        "xCOMET Model": False
    }

    # Only run API checks if env is valid
    if checks["Environment File"]:
        checks["Firecrawl MCP"] = check_firecrawl_api_key()
        checks["DeepL API"] = check_deepl_api()
        checks["xCOMET Model"] = check_xcomet_model()

    logger.info("\n=== Quality Control Summary ===")
    for check_name, passed in checks.items():
        status = "✓ PASSED" if passed else "✗ FAILED"
        logger.info(f"{check_name:20s}: {status}")

    total_passed = sum(checks.values())
    total_checks = len(checks)
    logger.info(f"\nTotal: {total_passed}/{total_checks} checks passed")

    if total_passed == total_checks:
        logger.info("\n✓ All quality checks passed! Ready for batch processing.")
        return 0
    else:
        logger.error("\n✗ Some quality checks failed. Please fix the issues above.")
        return 1

if __name__ == "__main__":
    exit(main())
