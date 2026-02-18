# DeepL Translation Quality Assessment POC

> Automated quality assessment for DeepL translations of technical content using xCOMET and Firecrawl MCP.

[![Python 3.10+](https://img.shields.io/badge/python-3.10+-blue.svg)](https://www.python.org/downloads/)
[![License](https://img.shields.io/badge/license-MIT-green.svg)](LICENSE)

---

## Overview

This POC evaluates DeepL translation quality for domain-specific technical content (hydraulic manifolds, CNC machining, engineering terminology). It provides:

- **Web Scraping:** Firecrawl MCP integration for content extraction
- **Translation:** DeepL API for Dutch, German, and French translations
- **Quality Assessment:** xCOMET (Hugging Face) with sentence-level scores + word-level error detection
- **Interactive UI:** Gradio interface for single URL testing and batch processing
- **Analysis:** Aggregation scripts and technical terms glossary export

**Key Feature:** Word-level error detection with individual problematic words, severity labels, and character positions.

---

## Quick Start

### Prerequisites

- Python 3.10+
- Node.js 18+ and npx (for Firecrawl MCP)
- 8GB RAM minimum (16GB recommended for xCOMET)
- API keys: DeepL and Firecrawl

### Installation

```bash
# 1. Navigate to project root
cd /path/to/ai-translations-deepl

# 2. Activate virtual environment (or create one)
source .venv/bin/activate  # Linux/Mac
# .venv\Scripts\activate   # Windows

# 3. Install dependencies using uv
uv sync

# 4. Verify Node.js/npx available
npx --version

# 5. Configure API credentials
cp .env.example .env
# Edit .env and add your API keys:
# DEEPL_API_KEY=your_deepl_key
# FIRECRAWL_API_KEY=your_firecrawl_key

# 6. Verify setup
make check-env
```

### Run the POC

**Interactive UI (Recommended for first-time users):**
```bash
make run-gradio
# Open browser to http://localhost:7860
# Enter a URL and click "Translate"
```

**Batch Processing:**
```bash
# 1. Create CSV with URLs
echo "url" > data/urls.csv
echo "https://your-site.com/your-page" >> data/urls.csv

# 2. Run batch processing
make run-batch

# 3. View results
cat data/translations_batch_*.json | jq '.[] | {url, dutch_score: .translations.dutch.quality_assessment.sentence_level.overall_score}'
```

---

## Features

### 1. Web Scraping (Firecrawl MCP)
- Scrapes content from staging websites
- Uses Model Context Protocol (MCP) via stdio transport
- Filters out cookie consent banners
- Retry logic with exponential backoff

### 2. Translation (DeepL API)
- Translates to Dutch (NL), German (DE), and French (FR)
- Preserves formatting and structure
- Captures translation metadata
- Rate limiting and quota monitoring

### 3. Quality Assessment (xCOMET)
- **Sentence-level:** Overall quality scores (0-1 scale, higher = better)
- **Word-level:** Individual error spans with:
  - Exact problematic words
  - Character positions
  - Severity labels (minor/major/critical)
  - Confidence scores
- **Technical term detection:** Automatic identification of domain vocabulary
- **Completeness:** Omission detection

### 4. Gradio Interface
- **Single URL Tab:** Real-time testing with side-by-side comparison
- **Batch Processing Tab:** CSV upload and batch translation
- **File Translation Tab:** Upload CSV/Excel/TXT files for column-based translation
  - Auto-detect translatable columns using text density heuristics
  - Natural language prompt parsing (e.g., "Translate Page Title and Meta Description to German")
  - Glossary and formality support
  - One output file per target language
- Error span visualization with color coding
- Quality metrics dashboard
- JSON export

### 5. File Translation Pipeline
- **File Format Support:** CSV, Excel (.xlsx, .xls), TXT
- **Column Auto-Detection:** Identifies translatable text columns based on text density, URL filtering, and ID filtering
- **Prompt Parser:** Parses natural language instructions to extract target languages, columns, formality, and context
- **Batch Column Translation:** Translate specific columns with caching to avoid duplicates

### 6. SEO Metadata Tools
- **SEO Scraper (`scrape_seo_metadata.py`):** Crawl websites to extract page titles and meta descriptions using Firecrawl MCP
  - Crawl mode: discover URLs automatically
  - URL file mode: read URLs from text file
  - Dutch CSV mode: extract from existing NL CSV
- **SEO Generator (`generate_seo_metadata.py`):** Generate optimized SEO metadata using AI (OpenRouter API)
  - Primary/fallback model pattern
  - Extracts page headings and content for context
  - Outputs CSV for Statamic CMS import

### 7. Analysis Tools
- **Aggregation Script:** Pattern analysis across batches
- **Technical Terms Glossary:** Translation variant tracking
- **Quality Reports:** Average scores, error counts, problematic URLs

### 8. DeepL Glossaries
- **Pre-defined Terminology:** Control how technical terms are translated
- **Multi-word Support:** Handle compound terms like "hydraulic manifold"
- **Entity Protection:** Ensure brand names and product names stay untranslated
- **TSV Format:** Easy-to-edit glossary files
- **Automatic Loading:** Glossaries apply automatically in translations

**Important:** DeepL Free API allows **only 1 glossary** (1000 entries). DeepL Pro allows multiple glossaries (10,000 entries each).

---

## Glossary Setup & Management

### Quick Setup

Create your glossaries with one command:

```bash
# Creates Dutch, German, and/or French glossaries from TSV files
PYTHONPATH=src uv run python src/poc_deepl_translations/setup_glossaries.py
```

This will:
- ✅ Create glossaries in DeepL from `glossaries/hydraulic_terms_*.tsv`
- ✅ Save glossary IDs to `glossary_config.json`
- ✅ Handle existing glossaries (prompt to delete/recreate)

**Note:** On DeepL Free, only one glossary can be created (choose Dutch, German, or French) due to the 1-glossary limit.

### Glossary File Format

Edit the TSV files to customize your terminology:

**`glossaries/hydraulic_terms_nl.tsv`:**
```tsv
hydraulic manifold	hydraulisch manifold
manifold block	manifoldblok
valve block	kleppenblok
pressure relief valve	overdrukventiel
CNC machining	CNC-bewerking
YourBrand	YourBrand
```

**Format Rules:**
- One term per line
- Tab-separated (source[TAB]target)
- UTF-8 encoding
- Case-insensitive matching
- Multi-word terms supported

### Using Glossaries in Translations

Glossaries are automatically loaded when available:

```python
import json
from poc_deepl_translations.src.translator import translate_text

# Load glossary IDs (do once at startup)
with open('src/poc_deepl_translations/glossary_config.json', 'r') as f:
    config = json.load(f)
    glossary_id = config['glossaries'].get('nl')

# Use in translation
result = translate_text(
    text="The hydraulic manifold connects to the valve block.",
    target_lang="NL",
    glossary_id=glossary_id  # Forces correct terminology
)
```

**Result with glossary:**
- "hydraulic manifold" → "hydraulisch manifold" ✓
- "valve block" → "kleppenblok" ✓

**Result without glossary:**
- "hydraulic manifold" → "hydraulisch spruitstuk" ❌ (incorrect for your domain)

### Glossary Management Commands

```python
from poc_deepl_translations.src.glossary_manager import GlossaryManager

manager = GlossaryManager()

# List all glossaries
glossaries = manager.list_glossaries()

# Get glossary details
details = manager.get_glossary('glossary-id-here')

# Get glossary entries (TSV format)
entries = manager.get_glossary_entries('glossary-id-here')
print(entries)  # Shows all term pairs

# Delete a glossary
manager.delete_glossary('glossary-id-here')

# Create from file
result = manager.create_glossary_from_file(
    name="My Custom Glossary",
    source_lang="en",
    target_lang="nl",
    tsv_file_path="path/to/terms.tsv"
)
```

### Adding/Editing Terms

1. **Edit the TSV file:**
```bash
# Open in text editor
nano src/poc_deepl_translations/glossaries/hydraulic_terms_nl.tsv

# Add new terms (tab-separated)
flow control valve	stroombegrenzingsklep
hydraulic pump	hydraulische pomp
```

2. **Recreate the glossary:**
```bash
PYTHONPATH=src uv run python src/poc_deepl_translations/setup_glossaries.py
# Choose "yes" to delete and recreate
```

3. **Verify the update:**
```python
manager = GlossaryManager()
entries = manager.get_glossary_entries('your-glossary-id')
print(entries)  # Should show new terms
```

### DeepL Free vs Pro Limitations

| Feature | Free API | Pro API |
|---------|----------|---------|
| **Max Glossaries** | 1 | Multiple |
| **Entries per Glossary** | 1,000 | 10,000 |
| **Language Pairs** | All supported | All supported |
| **Cost** | Free (500K chars/month) | Paid |

**Recommendation:** Start with Dutch (NL) glossary on Free tier as it's the primary target language. Upgrade to Pro if you need multiple glossaries (Dutch, German, and French) simultaneously.

---

## Project Structure

```
src/poc_deepl_translations/
├── gradio_app.py                    # Main Gradio interface
├── setup_glossaries.py              # One-command glossary setup
├── glossary_config.json             # Glossary IDs (auto-generated)
├── data/
│   ├── urls.csv                     # Input URLs
│   ├── translations_batch_*.json    # Results
│   ├── aggregated_results_*.csv     # Analysis
│   └── technical_terms_glossary.json
├── glossaries/
│   ├── hydraulic_terms_nl.tsv       # Dutch terminology (editable)
│   ├── hydraulic_terms_de.tsv       # German terminology (editable)
│   └── hydraulic_terms_fr.tsv       # French terminology (editable)
├── logs/
│   ├── processing.log               # Processing logs
│   └── errors.log                   # Error logs
├── src/
│   ├── scraper.py                   # Firecrawl MCP integration
│   ├── translator.py                # DeepL API integration (with glossary support)
│   ├── quality_assessor.py          # xCOMET quality assessment
│   ├── batch_processor.py           # CSV batch processing
│   ├── json_exporter.py             # JSON output
│   ├── glossary_manager.py          # DeepL glossary management
│   ├── technical_term_detector.py   # Technical term detection
│   ├── file_converter.py            # Multi-format file reader + column detection
│   ├── prompt_parser.py             # NLP translation instruction parser
│   ├── file_translation_processor.py # File translation orchestrator
│   ├── scrape_seo_metadata.py       # SEO metadata scraper (crawl mode)
│   ├── generate_seo_metadata.py     # AI-powered SEO metadata generator
│   ├── translate_csv_columns.py     # CSV column translation utility
│   ├── generate_german_csv_from_dutch.py  # DE URL generator from NL CSV
│   └── generate_localized_url_seo.py     # Localized URL SEO data
├── scripts/
│   ├── aggregate_results.py         # Aggregation analysis
│   └── export_glossary.py           # Glossary export
├── docs/
│   ├── Product Requirements Document.md
│   ├── Explainer.md
│   ├── Error_Span_Enhancement.md
│   ├── Phase_6_Quality_Control_Guide.md
│   └── POC_Completion_Summary.md
└── tests/
    ├── test_scraper.py
    ├── test_translator.py
    ├── test_quality_assessor.py
    ├── test_batch_processor.py
    ├── test_aggregate_results.py
    └── test_export_glossary.py
```

---

## Usage Examples

### Single URL Testing

```bash
# Launch Gradio interface
make run-gradio
```

1. Enter URL: `https://your-site.com/your-page`
2. Select target language: Dutch or German
3. Click "Translate"
4. Review quality scores and error spans

### Batch Processing

```bash
# Create input CSV
cat > data/urls.csv << EOF
url
https://your-site.com/your-page
https://your-site.com/another-page
https://your-site.com/pricing
EOF

# Run batch processing
make run-batch

# Analyze results
make aggregate

# View aggregated CSV
cat data/aggregated_results_*.csv

# View technical terms glossary
cat data/technical_terms_glossary.json | jq '.glossary_entries | keys'
```

### File Translation

```bash
# Launch Gradio interface
make run-gradio
```

1. Switch to the **File Translation** tab
2. Upload a CSV or Excel file with text columns
3. Columns are auto-detected — review the detected translatable columns
4. Enter a prompt: `Translate Page Title and Meta Description to German`
5. Optionally select a glossary and formality level
6. Click "Confirm & Translate"
7. Download the translated file(s)

**Supported formats:** CSV, Excel (.xlsx, .xls), TXT

### SEO Metadata Tools

```bash
# Scrape existing SEO metadata from a site
PYTHONPATH=src uv run python -m poc_deepl_translations.src.scrape_seo_metadata \
  --mode crawl --url https://example.com --output seo_data.csv

# Generate AI-powered SEO metadata
PYTHONPATH=src uv run python -m poc_deepl_translations.src.generate_seo_metadata \
  --input seo_data.csv --output seo_generated.csv
```

### Programmatic Usage

```python
from poc_deepl_translations.src.scraper import scrape_url
from poc_deepl_translations.src.translator import translate_text
from poc_deepl_translations.src.quality_assessor import QualityAssessor

# Scrape content
content = await scrape_url("https://your-site.com/your-page")

# Translate
dutch_translation = translate_text(content, target_lang="NL")

# Assess quality
assessor = QualityAssessor(model_name="Unbabel/XCOMET-XL")
result, warning = assessor.assess_translation(
    source_text=content,
    translation=dutch_translation,
    target_language="nl"
)

print(f"Quality Score: {result['sentence_level']['overall_score']:.2f}")
print(f"Errors: {result['word_level']['error_span_count']}")
```

---

## Quality Score Interpretation

| Score Range | Quality Band | Recommended Action |
|-------------|--------------|-------------------|
| 0.90 - 1.00 | Excellent | Accept, spot-check only |
| 0.80 - 0.89 | Good | Review technical terms |
| 0.70 - 0.79 | Acceptable | Engineer review required |
| 0.60 - 0.69 | Poor | Full review and correction needed |
| 0.00 - 0.59 | Very Poor | Retranslate or manual translation |

**Note:** For technical content, focus on error span analysis rather than relying solely on overall scores.

---

## JSON Output Schema

```json
{
  "url": "https://your-site.com/your-page",
  "source_text": "Flawless manifold production...",
  "translations": {
    "dutch": {
      "text": "Foutloze spruitstuk productie...",
      "quality_assessment": {
        "model": "xcomet-xl",
        "sentence_level": {
          "overall_score": 0.87,
          "segments": [...]
        },
        "word_level": {
          "error_span_count": 4,
          "error_breakdown": {"minor": 3, "major": 1, "critical": 0},
          "error_density_per_100_words": 0.12,
          "error_spans": [
            {
              "text": "spruitstuk",
              "position": [9, 19],
              "source_text": "manifold",
              "severity": "minor",
              "confidence": 0.85,
              "is_technical_term": true,
              "context": "Foutloze spruitstuk productie"
            }
          ]
        },
        "completeness": {
          "score": 1.0,
          "omissions_detected": false
        }
      }
    }
  }
}
```

---

## Makefile Commands

| Command | Description |
|---------|-------------|
| `make setup` | Initial setup (dependencies, directories) |
| `make check-env` | Verify .env file and API keys |
| `make test` | Run all unit tests |
| `make run-gradio` | Launch Gradio interface |
| `make run-batch` | Process URLs from CSV file |
| `make aggregate` | Run aggregation analysis and export glossary |
| `make logs` | Display recent processing and error logs |
| `make clean` | Remove Python cache files |
| `make quality-check` | Run quality control checks |

---

## Testing

```bash
# Run all tests
make test

# Run specific test file
PYTHONPATH=src uv run pytest src/poc_deepl_translations/tests/test_quality_assessor.py -v

# Run with detailed logging
PYTHONPATH=src uv run pytest src/poc_deepl_translations/tests/ -v --log-cli-level=INFO
```

**Test Coverage:**
- Scraping (Firecrawl MCP mocking)
- Translation (DeepL API mocking)
- Quality assessment (xCOMET mocking)
- Batch processing
- Aggregation
- Glossary export

---

## Configuration

### Environment Variables (.env)

**Location:** Project root directory

```bash
# Required
DEEPL_API_KEY=your_deepl_api_key_here
FIRECRAWL_API_KEY=your_firecrawl_api_key_here

# Optional
OPENROUTER_API_KEY=your_openrouter_api_key_here  # For AI-powered SEO metadata generation
DEEPL_API_URL=https://api.deepl.com/v2/translate
LOG_LEVEL=INFO
```

### Model Selection

Edit `src/quality_assessor.py` to change xCOMET model:

```python
# Default: xCOMET-XL (balanced speed/accuracy)
QualityAssessor(model_name="Unbabel/XCOMET-XL")

# Alternative: xCOMET-XXL (higher accuracy, slower)
QualityAssessor(model_name="Unbabel/XCOMET-XXL")
```

---

## Architecture

### Component Flow

```
Input (URL/CSV)
    ↓
Firecrawl MCP (Web Scraping)
    ↓
DeepL API (Translation: EN → NL, DE)
    ↓
xCOMET (Quality Assessment)
    ↓
JSON Export + Gradio UI
    ↓
Aggregation Scripts
```

### Key Technical Decisions

1. **MCP stdio Transport:** Uses Node.js subprocess for Firecrawl MCP (reliable for POC)
2. **xCOMET-XL Model:** Balanced speed/accuracy (4GB RAM, ~3-5s per assessment)
3. **Sequential Processing:** No parallelization (simplicity over performance)
4. **Accumulative Glossary:** Grows with each batch run (translation variant tracking)

---

## Common Issues

### Issue: xCOMET Model Download Fails

**Symptom:** `Failed to download model from Hugging Face`

**Solution:**
```bash
# Manually download model
python -c "from comet import download_model; download_model('Unbabel/XCOMET-XL')"
```

### Issue: Firecrawl MCP Connection Error

**Symptom:** `Failed to spawn Firecrawl MCP server`

**Solution:**
```bash
# Verify Node.js and npx installed
node --version  # Should be 18+
npx --version

# Test Firecrawl MCP manually
FIRECRAWL_API_KEY=xxx npx -y firecrawl-mcp
```

### Issue: DeepL API Quota Exceeded

**Symptom:** `Character limit exceeded (456)`

**Solution:**
```bash
# Check current usage
curl -X GET "https://api.deepl.com/v2/usage" \
  -H "Authorization: DeepL-Auth-Key $DEEPL_API_KEY"

# Process smaller batches or wait for quota reset
```

---

## Performance

### Processing Speed

- **Single URL:** ~8-12 seconds (excluding first model load)
- **Batch (10 URLs):** ~2-3 minutes
- **First Run:** +2-5 minutes for xCOMET model download (~2GB)

### Resource Requirements

- **Memory:** 8GB RAM minimum (16GB recommended)
- **Storage:** 5GB (models + results)
- **Network:** Stable internet for API calls
- **CPU:** 4+ cores recommended (GPU optional but faster)

---

## API Costs

### DeepL API
- **Free Tier:** 500,000 characters/month
- **Typical URL:** ~1,500 characters (both languages)
- **Estimated:** ~330 URLs per month on free tier

### Firecrawl
- **Free Tier:** 500 credits/month
- **Per Scrape:** 1 credit
- **Estimated:** 500 URLs per month on free tier

---

## Contributing

### Development Setup

```bash
# 1. Clone repository
git clone <repository-url>
cd ai-translations-deepl

# 2. Install uv (if not already installed)
curl -LsSf https://astral.sh/uv/install.sh | sh

# 3. Setup virtual environment
uv venv
source .venv/bin/activate

# 4. Install dependencies with dev tools
uv sync --group poc-dev

# 5. Run tests
make test
```

### Code Style

- **Type Hints:** Use type hints on all public functions
- **Docstrings:** Google-style docstrings
- **Imports:** Absolute imports from `src/` directory
- **Testing:** Write tests for all new features

### Git Workflow

```bash
# Create feature branch
git checkout -b feature/your-feature-name

# Make changes and test
make test

# Commit with descriptive message
git commit -m "feat: Add feature description"

# Push and create PR
git push origin feature/your-feature-name
```

---

## Documentation

- **[Product Requirements Document](docs/Product%20Requirements%20Document.md)** - Complete project requirements
- **[Explainer](docs/Explainer.md)** - Architecture and design decisions
- **[Error Span Enhancement](docs/Error_Span_Enhancement.md)** - Word-level error detection details
- **[Phase 6 Quality Control Guide](docs/Phase_6_Quality_Control_Guide.md)** - QC procedures and validation
- **[POC Completion Summary](docs/POC_Completion_Summary.md)** - Project overview and sign-off

---

## Known Limitations

1. **Languages:** Dutch, German, and French (easily extensible to other DeepL-supported languages)
2. **Processing:** Sequential, no parallelization
3. **Deployment:** Local only, no cloud deployment
4. **Authentication:** Single user, no auth system
5. **DeepL Free Tier:** Only 1 glossary allowed (upgrade to Pro for multiple)
6. **Model Size:** xCOMET requires significant RAM
7. **Glossary Updates:** Require manual recreation (delete + create)

---

## Future Enhancements

### Short-Term
- ✅ ~~Additional language support (French)~~ (Completed!)
- ✅ ~~File-based translation (CSV/Excel)~~ (Completed!)
- ✅ ~~SEO metadata generation tools~~ (Completed!)
- Parallel batch processing
- Custom quality thresholds per content type

### Medium-Term
- ✅ ~~DeepL Glossary API integration~~ (Completed!)
- ✅ ~~Natural language translation prompts~~ (Completed!)
- Inline translation editing
- CMS integration (WordPress, Statamic)
- Glossary auto-sync from detected terms

### Long-Term
- Cloud deployment (AWS/GCP)
- Multi-user authentication
- Translation memory integration
- ML-based term categorization

---

## License

MIT License

---

## Support

### Technical Issues
- Check `logs/errors.log` for error details
- Run `make logs` for recent processing logs
- Verify API credentials: `make check-env`

### Questions
- Technical questions: See documentation in `docs/` directory
- API issues: Check DeepL/Firecrawl documentation
- Setup help: Review this README and `CLAUDE.md` in project root

### External Resources
- [DeepL API Documentation](https://www.deepl.com/docs-api)
- [Firecrawl MCP Server](https://docs.firecrawl.dev/mcp-server)
- [xCOMET Model Hub](https://huggingface.co/Unbabel)
- [Gradio Documentation](https://www.gradio.app/docs)

---

## Changelog

### v1.1.0 (2025-01-12) - File Translation & SEO Tools
- ✅ File Translation tab in Gradio (CSV, Excel, TXT upload)
- ✅ Column auto-detection with text density heuristics
- ✅ Natural language prompt parser for translation instructions
- ✅ File translation processor with glossary support
- ✅ SEO metadata scraper with crawl mode (Firecrawl MCP)
- ✅ AI-powered SEO metadata generator (OpenRouter API)
- ✅ CSV column translation utility
- ✅ German URL generator from Dutch CSV
- ✅ French language support added

### v1.0.0 (2025-10-09) - Initial Release
- ✅ Web scraping via Firecrawl MCP (stdio transport)
- ✅ DeepL translation for Dutch and German
- ✅ xCOMET quality assessment (sentence + word-level)
- ✅ Gradio interface with single URL and batch processing
- ✅ JSON export with detailed error spans
- ✅ Aggregation scripts and technical terms glossary
- ✅ Comprehensive test suite
- ✅ Complete documentation

---

**Made with ❤️ by Sytse van der Schaaf**
