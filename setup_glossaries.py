#!/usr/bin/env python3
"""
Setup DeepL Glossaries

This script creates the hydraulic terminology glossaries for Dutch and German.
Run this once to set up glossaries, then use the glossary_ids in translations.

Usage:
    python setup_glossaries.py

    # Or with uv:
    PYTHONPATH=src uv run python src/poc_deepl_translations/setup_glossaries.py
"""

import sys
import json
from pathlib import Path

# Add src to path for imports
sys.path.insert(0, str(Path(__file__).parent.parent))

from poc_deepl_translations.src.glossary_manager import (
    GlossaryManager,
    create_hydraulic_glossaries,
    list_all_glossaries
)


def main():
    """Create glossaries and save IDs to config file."""
    print("=" * 60)
    print("DeepL Glossary Setup - Hydraulic Terminology")
    print("=" * 60)
    print()

    manager = GlossaryManager()

    # Check for existing glossaries
    print("Checking for existing glossaries...")
    existing = list_all_glossaries()
    print()

    # Check if our glossaries already exist
    nl_existing = manager.find_glossary_by_name("Hydraulic Terms - Dutch")
    de_existing = manager.find_glossary_by_name("Hydraulic Terms - German")
    fr_existing = manager.find_glossary_by_name("Hydraulic Terms - French")

    if nl_existing or de_existing or fr_existing:
        print("⚠️  Warning: Glossaries already exist!")
        if nl_existing:
            print(f"   Dutch: {nl_existing['glossary_id']}")
        if de_existing:
            print(f"   German: {de_existing['glossary_id']}")
        if fr_existing:
            print(f"   French: {fr_existing['glossary_id']}")
        print()

        response = input("Delete existing and recreate? (yes/no): ")
        if response.lower() != "yes":
            print("Aborted. Using existing glossaries.")
            glossary_ids = {}
            if nl_existing:
                glossary_ids["nl"] = nl_existing["glossary_id"]
            if de_existing:
                glossary_ids["de"] = de_existing["glossary_id"]
            if fr_existing:
                glossary_ids["fr"] = fr_existing["glossary_id"]
        else:
            # Delete existing
            if nl_existing:
                print(f"Deleting existing Dutch glossary...")
                manager.delete_glossary(nl_existing['glossary_id'])
            if de_existing:
                print(f"Deleting existing German glossary...")
                manager.delete_glossary(de_existing['glossary_id'])
            if fr_existing:
                print(f"Deleting existing French glossary...")
                manager.delete_glossary(fr_existing['glossary_id'])
            print()

            # Create new
            print("Creating new glossaries...")
            glossary_ids = create_hydraulic_glossaries()
    else:
        # Create glossaries
        print("Creating glossaries from TSV files...")
        glossary_ids = create_hydraulic_glossaries()

    print()
    print("=" * 60)
    print("✓ Setup Complete!")
    print("=" * 60)
    print()
    print("Glossary IDs (save these for use in translations):")
    print()
    for lang, gid in glossary_ids.items():
        print(f"  {lang.upper()}: {gid}")
    print()

    # Save to config file
    config_file = Path(__file__).parent / "glossary_config.json"
    config = {
        "glossaries": glossary_ids,
        "created": "auto-generated",
        "note": "Use these IDs in translate_text() with glossary_id parameter"
    }

    with open(config_file, 'w') as f:
        json.dump(config, f, indent=2)

    print(f"Glossary IDs saved to: {config_file}")
    print()
    print("Usage in your code:")
    print()
    print("  import json")
    print("  from poc_deepl_translations.src.translator import translate_text")
    print()
    print("  # Load glossary IDs")
    print(f"  with open('{config_file}', 'r') as f:")
    print("      config = json.load(f)")
    print("      glossary_ids = config['glossaries']")
    print()
    print("  # Use in translation")
    print("  result = translate_text(")
    print("      text='The hydraulic manifold is connected.',")
    print("      target_lang='NL',")
    print("      glossary_id=glossary_ids['nl']")
    print("  )")
    print()


if __name__ == "__main__":
    main()
