import os
import json
import shutil
from poc_deepl_translations.scripts.export_glossary import export_glossary

def test_export_glossary_initial_creation(tmp_path):
    # Arrange
    fixtures_dir = os.path.join(os.path.dirname(__file__), "fixtures")
    # Only use the first mock file for the initial creation test
    mock_file = "translations_batch_mock_1.json"
    shutil.copy(os.path.join(fixtures_dir, mock_file), os.path.join(tmp_path, mock_file))
    output_json = os.path.join(tmp_path, "technical_terms_glossary.json")

    # Act
    export_glossary(str(tmp_path), output_json)

    # Assert
    assert os.path.exists(output_json)
    with open(output_json, 'r', encoding='utf-8') as f:
        glossary = json.load(f)
    
    assert glossary["total_terms"] == 1
    assert "manifold" in glossary["glossary_entries"]
    assert glossary["glossary_entries"]["manifold"]["occurrences"] == 1
    assert glossary["glossary_entries"]["manifold"]["dutch_translations"]["spruitstuk"]["count"] == 1

def test_export_glossary_accumulative(tmp_path):
    # Arrange
    fixtures_dir = os.path.join(os.path.dirname(__file__), "fixtures")
    output_json = os.path.join(tmp_path, "technical_terms_glossary.json")

    # Act 1: Create initial glossary with the first file
    shutil.copy(os.path.join(fixtures_dir, "translations_batch_mock_1.json"), tmp_path)
    export_glossary(str(tmp_path), output_json)
    
    # Assert 1
    with open(output_json, 'r', encoding='utf-8') as f:
        glossary1 = json.load(f)
    assert glossary1["total_terms"] == 1
    assert glossary1["glossary_entries"]["manifold"]["occurrences"] == 1

    # Act 2: Run again with a new file to test accumulation
    shutil.copy(os.path.join(fixtures_dir, "translations_batch_mock_2.json"), tmp_path)
    export_glossary(str(tmp_path), output_json)

    # Assert 2
    with open(output_json, 'r', encoding='utf-8') as f:
        glossary2 = json.load(f)

    assert glossary2["total_terms"] == 2
    assert "manifold" in glossary2["glossary_entries"]
    assert "valve" in glossary2["glossary_entries"]
    # The script re-processes all files, so the count for manifold will be 2
    assert glossary2["glossary_entries"]["manifold"]["occurrences"] == 2
    assert glossary2["glossary_entries"]["valve"]["occurrences"] == 1
