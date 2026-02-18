import json
import os
import argparse
from datetime import datetime

def export_glossary(input_dir, output_json):
    """Exports a technical terms glossary from JSON result files."""
    glossary = {
        "generated_at": datetime.now().isoformat(),
        "source_language": "en",
        "target_languages": ["nl", "de"],
        "total_terms": 0,
        "glossary_entries": {},
        "deepl_glossary_export": {
            "dutch": [],
            "german": []
        }
    }

    if os.path.exists(output_json):
        with open(output_json, 'r', encoding='utf-8') as f:
            glossary = json.load(f)

    for filename in os.listdir(input_dir):
        if filename.endswith(".json") and filename.startswith("translations_batch_"):
            file_path = os.path.join(input_dir, filename)
            with open(file_path, 'r', encoding='utf-8') as f:
                data = json.load(f)
                for result in data['results']:
                    for lang, translation in result['translations'].items():
                        for error_span in translation['quality_assessment']['word_level']['error_spans']:
                            if error_span['is_technical_term']:
                                source_term = error_span['source_text']
                                translated_term = error_span['text']

                                if source_term not in glossary['glossary_entries']:
                                    glossary['glossary_entries'][source_term] = {
                                        "occurrences": 0,
                                        "contexts": [],
                                        "dutch_translations": {},
                                        "german_translations": {},
                                        "error_rate": 0,
                                        "recommended_action": "",
                                        "suggested_glossary_entry": {
                                            "source": source_term,
                                            "target_nl": "",
                                            "target_de": ""
                                        }
                                    }
                                
                                entry = glossary['glossary_entries'][source_term]
                                entry["occurrences"] += 1
                                if error_span['context'] not in entry['contexts']:
                                    entry['contexts'].append(error_span['context'])

                                lang_translations = entry[f"{lang}_translations"]
                                if translated_term not in lang_translations:
                                    lang_translations[translated_term] = {"count": 0, "is_correct": False, "note": ""}
                                lang_translations[translated_term]["count"] += 1

    glossary["total_terms"] = len(glossary['glossary_entries'])

    with open(output_json, 'w', encoding='utf-8') as f:
        json.dump(glossary, f, ensure_ascii=False, indent=2)
        
    print(f"Glossary exported to {output_json}")

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Export a technical terms glossary.")
    parser.add_argument("--input", default="src/poc_deepl_translations/results", help="Directory with JSON result files.")
    parser.add_argument("--output", default="src/poc_deepl_translations/results/technical_terms_glossary.json", help="Output JSON file for the glossary.")
    args = parser.parse_args()
    
    export_glossary(args.input, args.output)