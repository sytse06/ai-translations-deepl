import json
import os
import pandas as pd
import argparse
from datetime import datetime

def aggregate_results(input_dir):
    """Aggregates results from JSON files and saves them to a timestamped CSV file."""
    results = []
    for filename in os.listdir(input_dir):
        if filename.endswith(".json") and filename.startswith("translations_batch_"):
            file_path = os.path.join(input_dir, filename)
            with open(file_path, 'r', encoding='utf-8') as f:
                data = json.load(f)
                for result in data['results']:
                    dutch_score = result['translations']['dutch']['quality_assessment']['sentence_level']['overall_score']
                    german_score = result['translations']['german']['quality_assessment']['sentence_level']['overall_score']
                    dutch_errors = result['translations']['dutch']['quality_assessment']['word_level']['error_span_count']
                    german_errors = result['translations']['german']['quality_assessment']['word_level']['error_span_count']
                    dutch_technical_errors = result['translations']['dutch']['quality_assessment']['word_level']['technical_term_issues']
                    german_technical_errors = result['translations']['german']['quality_assessment']['word_level']['technical_term_issues']
                    
                    results.append({
                        'url': result['url'],
                        'dutch_score': dutch_score,
                        'german_score': german_score,
                        'dutch_errors': dutch_errors,
                        'german_errors': german_errors,
                        'dutch_technical_errors': dutch_technical_errors,
                        'german_technical_errors': german_technical_errors,
                        'processing_time_ms': result.get('processing_metadata', {}).get('total_processing_time_ms', 0)
                    })

    if not results:
        print("No results found to aggregate.")
        return

    df = pd.DataFrame(results)
    timestamp = datetime.now().strftime("%Y-%m-%d_%H-%M-%S")
    output_csv = os.path.join(input_dir, f"aggregated_results_{timestamp}.csv")
    df.to_csv(output_csv, index=False)
    print(f"Aggregated results saved to {output_csv}")

    # Quality Pattern Analysis
    print("\n--- Quality Pattern Analysis ---")
    print(f"Average Dutch Score: {df['dutch_score'].mean():.2f}")
    print(f"Average German Score: {df['german_score'].mean():.2f}")
    
    print(f"Total Dutch Errors: {df['dutch_errors'].sum()}")
    print(f"Total German Errors: {df['german_errors'].sum()}")
    
    print(f"Total Dutch Technical Errors: {df['dutch_technical_errors'].sum()}")
    print(f"Total German Technical Errors: {df['german_technical_errors'].sum()}")

    most_problematic_dutch = df.sort_values(by='dutch_score').iloc[0]
    most_problematic_german = df.sort_values(by='german_score').iloc[0]

    print(f"Most problematic URL for Dutch: {most_problematic_dutch['url']} (Score: {most_problematic_dutch['dutch_score']:.2f})")
    print(f"Most problematic URL for German: {most_problematic_german['url']} (Score: {most_problematic_german['german_score']:.2f})")

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Aggregate translation quality results.")
    parser.add_argument("--input", default="src/poc_deepl_translations/results", help="Directory with JSON result files.")
    args = parser.parse_args()
    
    aggregate_results(args.input)