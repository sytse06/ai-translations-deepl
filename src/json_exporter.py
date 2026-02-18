import json
from datetime import datetime
import os
from dataclasses import asdict, dataclass
from typing import List, Dict
from poc_deepl_translations.data_models import URLResult

@dataclass
class BatchResult:
    session_id: str
    urls_processed: int
    total_processing_time_seconds: float
    results: List[URLResult]
    summary: Dict

def save_result_to_json(result: URLResult):
    """Saves a single URLResult to a timestamped JSON file."""
    timestamp = datetime.now().strftime("%Y-%m-%d_%H-%M-%S")
    # Correct the path to be relative to the project root
    results_dir = "src/poc_deepl_translations/results"
    if not os.path.exists(results_dir):
        os.makedirs(results_dir)
    
    file_path = os.path.join(results_dir, f"translations_{timestamp}.json")
    
    with open(file_path, 'w', encoding='utf-8') as f:
        json.dump(asdict(result), f, ensure_ascii=False, indent=2)
        
    print(f"Result saved to {file_path}")

def save_batch_results_to_json(results: List[URLResult], summary: Dict, session_id: str, total_time: float):
    """Saves a batch of URLResults to a single timestamped JSON file."""
    results_dir = "src/poc_deepl_translations/results"
    if not os.path.exists(results_dir):
        os.makedirs(results_dir)
    
    file_path = os.path.join(results_dir, f"translations_batch_{session_id}.json")
    
    batch_result = BatchResult(
        session_id=session_id,
        urls_processed=len(results),
        total_processing_time_seconds=total_time,
        results=[asdict(r) for r in results],
        summary=summary
    )
    
    with open(file_path, 'w', encoding='utf-8') as f:
        json.dump(asdict(batch_result), f, ensure_ascii=False, indent=2)
        
    print(f"Batch results saved to {file_path}")
