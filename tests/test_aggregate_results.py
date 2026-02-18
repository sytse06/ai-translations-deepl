import os
import pandas as pd
import shutil
from poc_deepl_translations.scripts.aggregate_results import aggregate_results

def test_aggregate_results(tmp_path, capsys):
    # Arrange
    fixtures_dir = os.path.join(os.path.dirname(__file__), "fixtures")
    # Copy fixtures to a temporary directory to not pollute the source
    shutil.copytree(fixtures_dir, str(tmp_path), dirs_exist_ok=True)

    # Act
    aggregate_results(str(tmp_path))
    
    # Assert CSV
    output_files = [f for f in os.listdir(tmp_path) if f.endswith('.csv')]
    assert len(output_files) == 1
    output_csv = os.path.join(tmp_path, output_files[0])
    
    df = pd.read_csv(output_csv)
    assert len(df) == 3
    assert df.iloc[0]['url'] == "https://example.com/page1"
    assert df.iloc[0]['dutch_score'] == 0.85
    assert df.iloc[0]['german_score'] == 0.92
    assert df.iloc[0]['dutch_errors'] == 1
    assert df.iloc[0]['german_errors'] == 0
    assert df.iloc[0]['dutch_technical_errors'] == 1
    assert df.iloc[0]['german_technical_errors'] == 0

    # Assert console output
    captured = capsys.readouterr()
    assert "Aggregated results saved to" in captured.out
    assert "--- Quality Pattern Analysis ---" in captured.out
    assert "Average Dutch Score: 0.89" in captured.out
    assert "Average German Score: 0.95" in captured.out
    assert "Total Dutch Errors: 2" in captured.out
    assert "Total German Errors: 0" in captured.out
    assert "Total Dutch Technical Errors: 2" in captured.out
    assert "Total German Technical Errors: 0" in captured.out
    assert "Most problematic URL for Dutch: https://example.com/page1 (Score: 0.85)" in captured.out
    assert "Most problematic URL for German: https://example.com/page1 (Score: 0.92)" in captured.out
