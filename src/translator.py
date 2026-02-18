import os
import logging
import requests
from pathlib import Path
from dotenv import load_dotenv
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

# Initialize DeepL API credentials
deepl_api_key = os.getenv("DEEPL_API_KEY")
deepl_api_url = os.getenv("DEEPL_API_URL", "https://api-free.deepl.com/v2/translate")

if not deepl_api_key:
    logger.error("DEEPL_API_KEY not found in environment variables.")

# Initialize RateLimiter
# As per PRD, default is 2 seconds delay between requests
deepl_rate_limiter = RateLimiter(delay_between_requests=2.0)

def translate_text(
    text: str,
    target_lang: str,
    source_lang: str = "EN",
    context: str = None,
    formality: str = "prefer_more",
    model_type: str = "prefer_quality_optimized",
    glossary_id: str = None
):
    """
    Translates text using the DeepL API with rate limiting and quality parameters.

    Args:
        text (str): The text to translate.
        target_lang (str): The target language code (e.g., 'NL', 'DE').
        source_lang (str): The source language code (e.g., 'EN').
        context (str): Additional context to improve translation quality (not billed).
        formality (str): Formality level - 'prefer_more' for formal, 'prefer_less' for informal.
        model_type (str): Model type - 'prefer_quality_optimized' for best quality.
        glossary_id (str): Optional glossary ID to use for consistent terminology.

    Returns:
        dict: The translated data from DeepL, or None if translation fails.
    """
    if not deepl_api_key:
        logger.error("DeepL API key is not configured.")
        return None

    headers = {
        "Authorization": f"DeepL-Auth-Key {deepl_api_key}",
        "Content-Type": "application/json",
    }

    data = {
        "text": [text],
        "target_lang": target_lang,
        "source_lang": source_lang,
        "model_type": model_type,
        "formality": formality,
    }

    # Add optional context if provided (not counted toward billing)
    if context:
        data["context"] = context

    # Add optional glossary if provided
    if glossary_id:
        data["glossary_id"] = glossary_id

    try:
        deepl_rate_limiter.wait_if_needed()
        logger.info(f"Translating text to {target_lang}...")
        response = requests.post(deepl_api_url, headers=headers, json=data)
        response.raise_for_status()  # Raise an exception for bad status codes (4xx or 5xx)

        translation_data = response.json()
        logger.info(f"Successfully translated text to {target_lang}.")
        return translation_data

    except requests.exceptions.RequestException as e:
        logger.error(f"Error during DeepL API call: {e}")
        # More specific error handling as per PRD can be added here
        return None

if __name__ == '__main__':
    # Example usage:
    example_text = "Hello, world!"
    for lang in ["NL", "DE"]:
        translated = translate_text(example_text, lang)
        if translated:
            print(f"Translation to {lang}: {translated['translations'][0]['text']}")