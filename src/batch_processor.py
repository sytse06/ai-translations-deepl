import pandas as pd
import time
import json
from datetime import datetime
from pathlib import Path
import argparse

from poc_deepl_translations.src.scraper import scrape_url
from poc_deepl_translations.src.translator import translate_text
from poc_deepl_translations.src.quality_assessor import QualityAssessor
from poc_deepl_translations.src.json_exporter import save_batch_results_to_json
from poc_deepl_translations.data_models import URLResult, Translation

# Load glossary IDs if available
GLOSSARY_IDS = {}
glossary_config_path = Path(__file__).parent.parent / "glossary_config.json"
if glossary_config_path.exists():
    try:
        with open(glossary_config_path, 'r') as f:
            config = json.load(f)
            GLOSSARY_IDS = config.get('glossaries', {})
            print(f"✓ Loaded glossaries for batch processing: {', '.join(GLOSSARY_IDS.keys())}")
    except Exception as e:
        print(f"⚠ Warning: Could not load glossary config: {e}")


def process_batch_logic(csv_file_path):
    quality_assessor = QualityAssessor()
    start_time = time.time()
    session_id = datetime.now().strftime("%Y-%m-%d_%H-%M-%S")

    try:
        df = pd.read_csv(csv_file_path)
        summary_results = []
        url_results_for_ui = []
        url_results = []

        for index, row in df.iterrows():
            url = row['url']
            
            scraped_data = scrape_url(url)
            if isinstance(scraped_data, dict) and "error" in scraped_data:
                summary_results.append({"URL": url, "Status": "Scraping Failed", "Dutch Score": "-", "German Score": "-", "French Score": "-", "Dutch Errors": "-", "German Errors": "-", "French Errors": "-"})
                url_results_for_ui.append({"url": url, "error": "Scraping Failed"})
                continue

            source_text = scraped_data.markdown
            source_word_count = len(source_text.split())

            # Translate with glossaries if available
            dutch_translation_response = translate_text(
                source_text,
                "NL",
                glossary_id=GLOSSARY_IDS.get('nl')
            )
            german_translation_response = translate_text(
                source_text,
                "DE",
                glossary_id=GLOSSARY_IDS.get('de')
            )
            french_translation_response = translate_text(
                source_text,
                "FR",
                glossary_id=GLOSSARY_IDS.get('fr')
            )

            if not dutch_translation_response or not german_translation_response or not french_translation_response:
                summary_results.append({"URL": url, "Status": "Translation Failed", "Dutch Score": "-", "German Score": "-", "French Score": "-", "Dutch Errors": "-", "German Errors": "-", "French Errors": "-"})
                url_results_for_ui.append({"url": url, "error": "Translation Failed"})
                continue

            dutch_text = dutch_translation_response['translations'][0]['text']
            german_text = german_translation_response['translations'][0]['text']
            french_text = french_translation_response['translations'][0]['text']

            dutch_quality, _ = quality_assessor.assess_translation(source_text, dutch_text, "nl")
            german_quality, _ = quality_assessor.assess_translation(source_text, german_text, "de")
            french_quality, _ = quality_assessor.assess_translation(source_text, french_text, "fr")

            summary_results.append({
                "URL": url,
                "Dutch Score": f'{dutch_quality["sentence_level"]["overall_score"]:.2f}',
                "German Score": f'{german_quality["sentence_level"]["overall_score"]:.2f}',
                "French Score": f'{french_quality["sentence_level"]["overall_score"]:.2f}',
                "Dutch Errors": dutch_quality["word_level"]["error_span_count"],
                "German Errors": german_quality["word_level"]["error_span_count"],
                "French Errors": french_quality["word_level"]["error_span_count"],
            })

            url_results_for_ui.append({
                "url": url,
                "source_text": source_text,
                "dutch_quality": dutch_quality,
                "german_quality": german_quality,
                "french_quality": french_quality,
            })

            dutch_translation = Translation(
                target_language="nl",
                text=dutch_text,
                word_count=len(dutch_text.split()),
                character_count=len(dutch_text),
                deepl_metadata={
                    "detected_source_lang": dutch_translation_response['translations'][0]['detected_source_language']
                },
                quality_assessment=dutch_quality
            )

            german_translation = Translation(
                target_language="de",
                text=german_text,
                word_count=len(german_text.split()),
                character_count=len(german_text),
                deepl_metadata={
                    "detected_source_lang": german_translation_response['translations'][0]['detected_source_language']
                },
                quality_assessment=german_quality
            )

            french_translation = Translation(
                target_language="fr",
                text=french_text,
                word_count=len(french_text.split()),
                character_count=len(french_text),
                deepl_metadata={
                    "detected_source_lang": french_translation_response['translations'][0]['detected_source_language']
                },
                quality_assessment=french_quality
            )

            url_result = URLResult(
                url=url,
                timestamp=datetime.now().isoformat(),
                source_language="en",
                source_text=source_text,
                source_word_count=source_word_count,
                firecrawl_metadata=scraped_data.metadata,
                translations={
                    "dutch": dutch_translation,
                    "german": german_translation,
                    "french": french_translation
                }
            )
            url_results.append(url_result)

        total_time = time.time() - start_time
        summary = {
            "total_urls": len(df),
            "successful_translations": len(url_results),
            "failed_translations": len(df) - len(url_results),
            "average_dutch_score": pd.to_numeric([res['Dutch Score'] for res in summary_results if res['Dutch Score'] != '-']).mean(),
            "average_german_score": pd.to_numeric([res['German Score'] for res in summary_results if res['German Score'] != '-']).mean(),
            "average_french_score": pd.to_numeric([res['French Score'] for res in summary_results if res['French Score'] != '-']).mean(),
            "total_errors": sum([res['Dutch Errors'] for res in summary_results if res['Dutch Errors'] != '-']) + sum([res['German Errors'] for res in summary_results if res['German Errors'] != '-']) + sum([res['French Errors'] for res in summary_results if res['French Errors'] != '-']),
        }

        save_batch_results_to_json(url_results, summary, session_id, total_time)

        return pd.DataFrame(summary_results), url_results_for_ui

    except Exception as e:
        print(f"Error processing batch: {e}")
        return pd.DataFrame([{"Error": str(e)}]), []

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Process a batch of URLs for translation quality assessment.")
    parser.add_argument("--input", required=True, help="Path to the input CSV file.")
    args = parser.parse_args()
    
    process_batch_logic(args.input)