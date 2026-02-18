"""
DeepL Glossary Management Module

This module handles creating, listing, and managing DeepL glossaries for
technical terminology used in hydraulic manifold and CNC machining documentation.

Features:
- Create glossaries from TSV files
- List all existing glossaries
- Delete glossaries
- Get glossary details
"""

import os
import logging
import requests
from pathlib import Path
from typing import Optional, List, Dict
from dotenv import load_dotenv

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# Load environment variables
root_dir = Path(__file__).parent.parent.parent.parent
env_path = root_dir / '.env'
if env_path.exists():
    load_dotenv(dotenv_path=env_path)
    logger.info(f".env file loaded from {env_path}")

# DeepL API configuration
DEEPL_API_KEY = os.getenv("DEEPL_API_KEY")
# Extract base URL from DEEPL_API_URL (removes /v2/translate if present)
_deepl_url = os.getenv("DEEPL_API_URL", "https://api-free.deepl.com")
# Strip /v2/translate to get base URL for glossaries
DEEPL_BASE_URL = _deepl_url.replace("/v2/translate", "")


class GlossaryManager:
    """
    Manage DeepL glossaries for technical terminology.

    Handles creation, listing, and deletion of glossaries
    for EN→NL and EN→DE language pairs.
    """

    def __init__(self, api_key: Optional[str] = None, base_url: Optional[str] = None):
        """
        Initialize glossary manager.

        Args:
            api_key: DeepL API key (uses env var if not provided)
            base_url: DeepL API base URL (uses env var if not provided)
        """
        self.api_key = api_key or DEEPL_API_KEY
        self.base_url = base_url or DEEPL_BASE_URL

        if not self.api_key:
            raise ValueError("DEEPL_API_KEY not found in environment variables")

        self.glossaries_endpoint = f"{self.base_url}/v2/glossaries"
        self.headers = {
            "Authorization": f"DeepL-Auth-Key {self.api_key}",
            "Content-Type": "application/json"
        }

    def create_glossary(
        self,
        name: str,
        source_lang: str,
        target_lang: str,
        entries_tsv: str,
        entries_format: str = "tsv"
    ) -> Dict:
        """
        Create a new DeepL glossary.

        Args:
            name: Glossary name (e.g., "Hydraulic Terms NL")
            source_lang: Source language code (e.g., "en")
            target_lang: Target language code (e.g., "nl", "de")
            entries_tsv: TSV string with term pairs
            entries_format: Format of entries ("tsv" or "csv")

        Returns:
            Glossary creation response with glossary_id
        """
        data = {
            "name": name,
            "source_lang": source_lang,
            "target_lang": target_lang,
            "entries": entries_tsv,
            "entries_format": entries_format
        }

        try:
            response = requests.post(
                self.glossaries_endpoint,
                headers=self.headers,
                json=data
            )
            response.raise_for_status()

            result = response.json()
            logger.info(f"✓ Glossary created: {result['name']}")
            logger.info(f"  ID: {result['glossary_id']}")
            logger.info(f"  Entries: {result['entry_count']}")
            logger.info(f"  Ready: {result['ready']}")

            return result

        except requests.exceptions.RequestException as e:
            logger.error(f"Failed to create glossary: {e}")
            if hasattr(e, 'response') and e.response is not None:
                logger.error(f"Response: {e.response.text}")
            raise

    def create_glossary_from_file(
        self,
        name: str,
        source_lang: str,
        target_lang: str,
        tsv_file_path: str
    ) -> Dict:
        """
        Create a glossary from a TSV file.

        Args:
            name: Glossary name
            source_lang: Source language code
            target_lang: Target language code
            tsv_file_path: Path to TSV file with term pairs

        Returns:
            Glossary creation response
        """
        tsv_path = Path(tsv_file_path)

        if not tsv_path.exists():
            raise FileNotFoundError(f"TSV file not found: {tsv_file_path}")

        with open(tsv_path, 'r', encoding='utf-8') as f:
            entries_tsv = f.read()

        logger.info(f"Creating glossary from file: {tsv_path.name}")
        return self.create_glossary(name, source_lang, target_lang, entries_tsv)

    def list_glossaries(self) -> List[Dict]:
        """
        List all existing glossaries.

        Returns:
            List of glossary metadata
        """
        try:
            response = requests.get(
                self.glossaries_endpoint,
                headers=self.headers
            )
            response.raise_for_status()

            result = response.json()
            glossaries = result.get('glossaries', [])

            logger.info(f"Found {len(glossaries)} glossary(ies)")
            for g in glossaries:
                logger.info(f"  - {g['name']} ({g['source_lang']}→{g['target_lang']}): {g['entry_count']} entries")

            return glossaries

        except requests.exceptions.RequestException as e:
            logger.error(f"Failed to list glossaries: {e}")
            raise

    def get_glossary(self, glossary_id: str) -> Dict:
        """
        Get details for a specific glossary.

        Args:
            glossary_id: Glossary ID

        Returns:
            Glossary metadata
        """
        try:
            response = requests.get(
                f"{self.glossaries_endpoint}/{glossary_id}",
                headers=self.headers
            )
            response.raise_for_status()
            return response.json()

        except requests.exceptions.RequestException as e:
            logger.error(f"Failed to get glossary {glossary_id}: {e}")
            raise

    def get_glossary_entries(self, glossary_id: str) -> str:
        """
        Get entries for a specific glossary in TSV format.

        Args:
            glossary_id: Glossary ID

        Returns:
            TSV string with term pairs
        """
        try:
            headers = {
                **self.headers,
                "Accept": "text/tab-separated-values"
            }

            response = requests.get(
                f"{self.glossaries_endpoint}/{glossary_id}/entries",
                headers=headers
            )
            response.raise_for_status()
            return response.text

        except requests.exceptions.RequestException as e:
            logger.error(f"Failed to get glossary entries {glossary_id}: {e}")
            raise

    def delete_glossary(self, glossary_id: str) -> bool:
        """
        Delete a glossary.

        Args:
            glossary_id: Glossary ID to delete

        Returns:
            True if successful
        """
        try:
            response = requests.delete(
                f"{self.glossaries_endpoint}/{glossary_id}",
                headers=self.headers
            )
            response.raise_for_status()

            logger.info(f"✓ Glossary deleted: {glossary_id}")
            return True

        except requests.exceptions.RequestException as e:
            logger.error(f"Failed to delete glossary {glossary_id}: {e}")
            raise

    def find_glossary_by_name(self, name: str) -> Optional[Dict]:
        """
        Find a glossary by name.

        Args:
            name: Glossary name to search for

        Returns:
            Glossary metadata if found, None otherwise
        """
        glossaries = self.list_glossaries()
        for g in glossaries:
            if g['name'] == name:
                return g
        return None


def create_hydraulic_glossaries() -> Dict[str, str]:
    """
    Create hydraulic terminology glossaries for NL, DE, and FR.

    Uses the TSV files in the glossaries directory.

    Returns:
        Dictionary with glossary IDs: {"nl": "...", "de": "...", "fr": "..."}
    """
    manager = GlossaryManager()
    glossaries_dir = Path(__file__).parent.parent / "glossaries"

    glossary_ids = {}

    # Create Dutch glossary
    try:
        nl_file = glossaries_dir / "hydraulic_terms_nl.tsv"
        result_nl = manager.create_glossary_from_file(
            name="Hydraulic Terms - Dutch",
            source_lang="en",
            target_lang="nl",
            tsv_file_path=str(nl_file)
        )
        glossary_ids["nl"] = result_nl["glossary_id"]
    except Exception as e:
        logger.error(f"Failed to create Dutch glossary: {e}")

    # Create German glossary
    try:
        de_file = glossaries_dir / "hydraulic_terms_de.tsv"
        result_de = manager.create_glossary_from_file(
            name="Hydraulic Terms - German",
            source_lang="en",
            target_lang="de",
            tsv_file_path=str(de_file)
        )
        glossary_ids["de"] = result_de["glossary_id"]
    except Exception as e:
        logger.error(f"Failed to create German glossary: {e}")

    # Create French glossary
    try:
        fr_file = glossaries_dir / "hydraulic_terms_fr.tsv"
        result_fr = manager.create_glossary_from_file(
            name="Hydraulic Terms - French",
            source_lang="en",
            target_lang="fr",
            tsv_file_path=str(fr_file)
        )
        glossary_ids["fr"] = result_fr["glossary_id"]
    except Exception as e:
        logger.error(f"Failed to create French glossary: {e}")

    return glossary_ids


def list_all_glossaries():
    """List all existing glossaries (convenience function)."""
    manager = GlossaryManager()
    return manager.list_glossaries()


if __name__ == "__main__":
    # Example usage
    print("Creating hydraulic terminology glossaries...")
    ids = create_hydraulic_glossaries()

    print("\nGlossary IDs:")
    for lang, gid in ids.items():
        print(f"  {lang.upper()}: {gid}")

    print("\nAll glossaries:")
    list_all_glossaries()
