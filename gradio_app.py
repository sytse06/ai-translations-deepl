import gradio as gr
import pandas as pd
import json
import markdown
import time
from datetime import datetime
from pathlib import Path
from poc_deepl_translations.src.scraper import scrape_url
from poc_deepl_translations.src.translator import translate_text
from poc_deepl_translations.src.quality_assessor import QualityAssessor
from poc_deepl_translations.src.json_exporter import save_result_to_json, save_batch_results_to_json
from poc_deepl_translations.data_models import URLResult, Translation, QualityAssessment
from poc_deepl_translations.src.batch_processor import process_batch_logic
from poc_deepl_translations.src.file_converter import FileConverter, ColumnDetector
from poc_deepl_translations.src.prompt_parser import PromptParser
from poc_deepl_translations.src.file_translation_processor import FileTranslationProcessor

# Instantiate once
quality_assessor = QualityAssessor()

# Load glossary IDs if available
GLOSSARY_IDS = {}
glossary_config_path = Path(__file__).parent / "glossary_config.json"
if glossary_config_path.exists():
    try:
        with open(glossary_config_path, 'r') as f:
            config = json.load(f)
            GLOSSARY_IDS = config.get('glossaries', {})
            print(f"✓ Loaded glossaries: {', '.join(GLOSSARY_IDS.keys())}")
    except Exception as e:
        print(f"⚠ Warning: Could not load glossary config: {e}")
else:
    print("ℹ No glossary config found. Translations will use default DeepL behavior.")

def format_highlighted_text(quality_assessment):
    highlighted_html = ""
    severity_colors = {
        "minor": "yellow",
        "major": "orange",
        "critical": "red"
    }

    def classify_severity(score):
        if score >= 0.8:
            return None # No highlight
        elif score >= 0.70:
            return "minor"
        elif score >= 0.60:
            return "major"
        else:
            return "critical"

    for segment in quality_assessment['sentence_level']['segments']:
        score = segment['score']
        translation_html = markdown.markdown(segment['translation'])
        severity = classify_severity(score)
        
        if severity:
            color = severity_colors.get(severity, 'lightgray')
            highlighted_html += f"<mark style='display: block; background-color: {color};' title='Score: {score:.2f}'>{translation_html}</mark> "
        else:
            highlighted_html += f"{translation_html} "
            
    return highlighted_html.strip()

def process_single_url(url):
    # 1. Scrape
    scraped_data = scrape_url(url)
    if isinstance(scraped_data, dict) and "error" in scraped_data:
        return f"Failed to scrape URL: {scraped_data['error']['message']}", "", "", "", pd.DataFrame(), url

    source_text = scraped_data.markdown
    source_html = markdown.markdown(source_text)
    source_word_count = len(source_text.split())

    # 2. Translate (with glossaries if available)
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
        return "Failed to translate.", "", "", "", pd.DataFrame(), url

    dutch_text = dutch_translation_response['translations'][0]['text']
    german_text = german_translation_response['translations'][0]['text']
    french_text = french_translation_response['translations'][0]['text']

    # 3. Assess quality
    dutch_quality, _ = quality_assessor.assess_translation(source_text, dutch_text, "nl")
    german_quality, _ = quality_assessor.assess_translation(source_text, german_text, "de")
    french_quality, _ = quality_assessor.assess_translation(source_text, french_text, "fr")

    # 4. Format for display
    metadata = {
        "URL": url,
        "Source Words": source_word_count,
        "Dutch Score": f'{dutch_quality["sentence_level"]["overall_score"]:.2f}',
        "German Score": f'{german_quality["sentence_level"]["overall_score"]:.2f}',
        "French Score": f'{french_quality["sentence_level"]["overall_score"]:.2f}',
    }
    metadata_df = pd.DataFrame([metadata])

    dutch_highlighted = format_highlighted_text(dutch_quality)
    german_highlighted = format_highlighted_text(german_quality)
    french_highlighted = format_highlighted_text(french_quality)

    # 5. Create data models for JSON export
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

    # 6. Save result to JSON
    save_result_to_json(url_result)

    return source_html, dutch_highlighted, german_highlighted, french_highlighted, metadata_df, url

def process_batch(csv_file):
    if csv_file is None:
        return pd.DataFrame(), []

    summary_df, ui_results = process_batch_logic(csv_file.name)

    full_results = []
    for result in ui_results:
        if "error" in result:
            full_results.append(result)
            continue

        source_html = markdown.markdown(result['source_text'])
        dutch_html = format_highlighted_text(result['dutch_quality'])
        german_html = format_highlighted_text(result['german_quality'])
        french_html = format_highlighted_text(result['french_quality'])

        full_results.append({
            "url": result['url'],
            "source_html": source_html,
            "dutch_html": dutch_html,
            "german_html": german_html,
            "french_html": french_html,
        })

    return summary_df, full_results

def save_feedback(url, lang, feedback, comment):
    if not url:
        return "No URL processed yet."
        
    feedback_data = {
        "timestamp": pd.Timestamp.now().isoformat(),
        "url": url,
        "language": lang,
        "feedback": feedback,
        "comment": comment
    }
    
    with open("src/poc_deepl_translations/results/feedback.jsonl", "a") as f:
        f.write(json.dumps(feedback_data) + "\n")
        
    return f"Feedback ({feedback}) for {lang} submitted for {url}."

def create_interface():
    with gr.Blocks() as demo:
        url_state = gr.State()

        with gr.Tab("Single URL Testing"):
            gr.Markdown("## Input a single URL to test translation quality")
            with gr.Row():
                with gr.Column(scale=1):
                    url_input = gr.Textbox(label="URL to Test", placeholder="https://example.com")
                    translate_button = gr.Button("Translate")
                with gr.Column(scale=2):
                    gr.Markdown(
                        """
                        **Legend & Scoring**
                        *   <span style='background-color: yellow;'>Yellow</span>: Minor issue (score 0.7-0.8)
                        *   <span style='background-color: orange;'>Orange</span>: Major issue (score 0.6-0.7)
                        *   <span style='background-color: red; color: white;'>Red</span>: Critical issue (score < 0.6)

                        *<a href=\"https://huggingface.co/Unbabel/XCOMET-XL\" target=\"_blank\">xCOMET</a> scores range from 0 to 1. A score closer to 1 indicates a more accurate translation.*
                        """
                    )
            
            with gr.Row():
                metadata_output = gr.Dataframe(label="Translation Metadata")

            with gr.Row():
                source_text_output = gr.HTML(label="ENGLISH")
                dutch_text_output = gr.HTML(label="NEDERLANDS")
                german_text_output = gr.HTML(label="DEUTSCH")
                french_text_output = gr.HTML(label="FRANÇAIS")

            translate_button.click(
                fn=process_single_url,
                inputs=url_input,
                outputs=[source_text_output, dutch_text_output, german_text_output, french_text_output, metadata_output, url_state]
            )

            with gr.Row():
                with gr.Column(scale=1):
                    gr.Markdown("Dutch Feedback")
                    with gr.Row():
                        dutch_thumb_up = gr.Button("👍")
                        dutch_thumb_down = gr.Button("👎")
                with gr.Column(scale=1):
                    gr.Markdown("German Feedback")
                    with gr.Row():
                        german_thumb_up = gr.Button("👍")
                        german_thumb_down = gr.Button("👎")
                with gr.Column(scale=1):
                    gr.Markdown("French Feedback")
                    with gr.Row():
                        french_thumb_up = gr.Button("👍")
                        french_thumb_down = gr.Button("👎")

            with gr.Row():
                comment_box = gr.Textbox(label="Comments", placeholder="Provide specific feedback here...")
            
            feedback_status = gr.Textbox(label="Feedback Status", interactive=False)

            dutch_thumb_up.click(save_feedback, inputs=[url_state, gr.Textbox("dutch", visible=False), gr.Textbox("good", visible=False), comment_box], outputs=feedback_status)
            dutch_thumb_down.click(save_feedback, inputs=[url_state, gr.Textbox("dutch", visible=False), gr.Textbox("needs review", visible=False), comment_box], outputs=feedback_status)
            german_thumb_up.click(save_feedback, inputs=[url_state, gr.Textbox("german", visible=False), gr.Textbox("good", visible=False), comment_box], outputs=feedback_status)
            german_thumb_down.click(save_feedback, inputs=[url_state, gr.Textbox("german", visible=False), gr.Textbox("needs review", visible=False), comment_box], outputs=feedback_status)
            french_thumb_up.click(save_feedback, inputs=[url_state, gr.Textbox("french", visible=False), gr.Textbox("good", visible=False), comment_box], outputs=feedback_status)
            french_thumb_down.click(save_feedback, inputs=[url_state, gr.Textbox("french", visible=False), gr.Textbox("needs review", visible=False), comment_box], outputs=feedback_status)

        with gr.Tab("Batch Processing"):
            gr.Markdown("## Process a batch of URLs from a CSV file.")
            
            full_batch_results_state = gr.State([])

            with gr.Row():
                with gr.Column(scale=1):
                    csv_upload = gr.File(label="Upload CSV")
                    process_button = gr.Button("Process Batch")
                with gr.Column(scale=2):
                    gr.Markdown(
                        """
                        **Legend & Scoring**
                        *   <span style='background-color: yellow;'>Yellow</span>: Minor issue (score 0.7-0.8)
                        *   <span style='background-color: orange;'>Orange</span>: Major issue (score 0.6-0.7)
                        *   <span style='background-color: red; color: white;'>Red</span>: Critical issue (score < 0.6)

                        *<a href=\"https://huggingface.co/Unbabel/XCOMET-XL\" target=\"_blank\">xCOMET</a> scores range from 0 to 1. A score closer to 1 indicates a more accurate translation.*
                        """
                    )

            with gr.Row():
                batch_results_output = gr.Dataframe(label="Batch Results", interactive=True)

            detailed_view_heading = gr.Markdown("### Detailed View", visible=False)
            with gr.Row(visible=False) as detailed_view_row:
                detailed_source = gr.HTML(label="ENGLISH")
                detailed_dutch = gr.HTML(label="NEDERLANDS")
                detailed_german = gr.HTML(label="DEUTSCH")
                detailed_french = gr.HTML(label="FRANÇAIS")

            with gr.Row(visible=False) as feedback_row:
                with gr.Column(scale=1):
                    gr.Markdown("Dutch Feedback")
                    with gr.Row():
                        detailed_dutch_up = gr.Button("👍")
                        detailed_dutch_down = gr.Button("👎")
                with gr.Column(scale=1):
                    gr.Markdown("German Feedback")
                    with gr.Row():
                        detailed_german_up = gr.Button("👍")
                        detailed_german_down = gr.Button("👎")
                with gr.Column(scale=1):
                    gr.Markdown("French Feedback")
                    with gr.Row():
                        detailed_french_up = gr.Button("👍")
                        detailed_french_down = gr.Button("👎")

            with gr.Row(visible=False) as comment_row:
                detailed_comment = gr.Textbox(label="Comments", placeholder="Provide specific feedback here...")
            
            detailed_feedback_status = gr.Textbox(label="Feedback Status", interactive=False, visible=False)

            process_button.click(
                fn=process_batch,
                inputs=csv_upload,
                outputs=[batch_results_output, full_batch_results_state]
            )

            def show_details(results_state, evt: gr.SelectData):
                selected_row_data = results_state[evt.index[0]]

                if "error" in selected_row_data:
                    return gr.update(visible=False), gr.update(visible=False), gr.update(visible=False), gr.update(visible=False), gr.update(visible=False), "", "", "", "", selected_row_data["url"]

                return (
                    gr.update(visible=True),
                    gr.update(visible=True),
                    gr.update(visible=True),
                    gr.update(visible=True),
                    gr.update(visible=True),
                    selected_row_data["source_html"],
                    selected_row_data["dutch_html"],
                    selected_row_data["german_html"],
                    selected_row_data["french_html"],
                    selected_row_data["url"]
                )

            batch_results_output.select(
                fn=show_details,
                inputs=[full_batch_results_state],
                outputs=[
                    detailed_view_heading,
                    detailed_view_row,
                    feedback_row,
                    comment_row,
                    detailed_feedback_status,
                    detailed_source,
                    detailed_dutch,
                    detailed_german,
                    detailed_french,
                    url_state
                ]
            )

            detailed_dutch_up.click(save_feedback, inputs=[url_state, gr.Textbox("dutch", visible=False), gr.Textbox("good", visible=False), detailed_comment], outputs=detailed_feedback_status)
            detailed_dutch_down.click(save_feedback, inputs=[url_state, gr.Textbox("dutch", visible=False), gr.Textbox("needs review", visible=False), detailed_comment], outputs=detailed_feedback_status)
            detailed_german_up.click(save_feedback, inputs=[url_state, gr.Textbox("german", visible=False), gr.Textbox("good", visible=False), detailed_comment], outputs=detailed_feedback_status)
            detailed_german_down.click(save_feedback, inputs=[url_state, gr.Textbox("german", visible=False), gr.Textbox("needs review", visible=False), detailed_comment], outputs=detailed_feedback_status)
            detailed_french_up.click(save_feedback, inputs=[url_state, gr.Textbox("french", visible=False), gr.Textbox("good", visible=False), detailed_comment], outputs=detailed_feedback_status)
            detailed_french_down.click(save_feedback, inputs=[url_state, gr.Textbox("french", visible=False), gr.Textbox("needs review", visible=False), detailed_comment], outputs=detailed_feedback_status)

        # File Translation Tab
        with gr.Tab("File Translation"):
            gr.Markdown("## Translate CSV, Excel, or Text Files")
            gr.Markdown("Upload one or more files and specify translation instructions in natural language.")

            with gr.Row():
                with gr.Column(scale=1):
                    file_upload = gr.File(
                        file_count="multiple",
                        file_types=[".csv", ".txt", ".xlsx", ".xls"],
                        label="Upload Files (CSV, TXT, Excel)"
                    )

                    translation_prompt = gr.Textbox(
                        label="Translation Instructions",
                        placeholder="Example: 'Translate Page Title and Meta Description columns to German and Dutch'",
                        lines=3
                    )

                    with gr.Accordion("Advanced Settings", open=False):
                        formality_choice = gr.Dropdown(
                            choices=["default", "more (formal)", "less (informal)"],
                            value="default",
                            label="Formality"
                        )

                        # Glossary selection
                        glossary_choices = ["None"] + [f"{lang.upper()} Glossary" for lang in GLOSSARY_IDS.keys()]
                        glossary_choice = gr.Dropdown(
                            choices=glossary_choices,
                            value="None",
                            label="Glossary",
                            info="Select a glossary for consistent terminology"
                        )

                        context_field = gr.Textbox(
                            label="Translation Context (optional)",
                            placeholder="e.g., 'technical documentation', 'marketing copy'",
                            lines=2
                        )

                    translate_files_btn = gr.Button("Translate Files", variant="primary")

                with gr.Column(scale=2):
                    gr.Markdown(
                        """
                        ### How to use:

                        1. **Upload files**: Select one or more CSV, Excel, or TXT files
                        2. **Specify translation**: Write your request in natural language:
                           - "Translate to German and Dutch"
                           - "Convert Page Title and Meta Description columns to DE"
                           - "Translate all text columns from EN to NL using formal language"
                        3. **Review detection**: See which columns were detected as translatable
                        4. **Confirm and translate**: Confirm selections and start translation

                        **Supported formats:** .csv, .txt, .xlsx, .xls

                        **Output:** Separate files for each target language
                        (e.g., `filename_translated_DE.csv`, `filename_translated_NL.csv`)
                        """
                    )

            # Column detection preview
            with gr.Row():
                detected_columns_output = gr.Dataframe(
                    label="Detected Columns",
                    headers=["Column Name", "Translatable", "Reason", "Sample"],
                    interactive=False
                )

            # Translation request summary
            with gr.Row():
                request_summary = gr.Markdown("### Translation Request Summary", visible=False)

            # Confirmation controls
            with gr.Row(visible=False) as confirmation_row:
                confirm_columns = gr.CheckboxGroup(
                    label="Select columns to translate",
                    choices=[]
                )
                confirm_languages = gr.CheckboxGroup(
                    label="Target languages",
                    choices=[]
                )

            with gr.Row(visible=False) as confirm_button_row:
                confirm_btn = gr.Button("Confirm and Start Translation", variant="primary")
                cancel_btn = gr.Button("Cancel")

            # Results
            with gr.Row():
                translation_status = gr.Textbox(
                    label="Status",
                    interactive=False,
                    lines=3
                )

            with gr.Row():
                output_files_display = gr.File(
                    file_count="multiple",
                    label="Download Translated Files"
                )

            # Results summary
            with gr.Row():
                results_summary = gr.Dataframe(
                    label="Translation Results",
                    headers=["Input File", "Columns Translated", "Languages", "Total Translations", "Duration"],
                    interactive=False
                )

            # File detection logic
            def detect_file_columns(files):
                if not files:
                    return gr.update(value=pd.DataFrame()), ""

                # Take first file for detection
                file_path = files[0].name if hasattr(files[0], 'name') else files[0]

                try:
                    df = FileConverter.read_file(file_path)
                    detection = ColumnDetector.detect_translatable_columns(df)

                    # Create detection DataFrame
                    detection_df = pd.DataFrame([
                        {
                            "Column Name": col,
                            "Translatable": "✓" if meta['translatable'] else "✗",
                            "Reason": meta['reason'],
                            "Sample": meta['sample'][:50] + "..." if len(meta['sample']) > 50 else meta['sample']
                        }
                        for col, meta in detection.items()
                    ])

                    status = f"Detected {len(df)} rows, {len(df.columns)} columns ({sum(1 for m in detection.values() if m['translatable'])} translatable)"

                    return detection_df, status

                except Exception as e:
                    return pd.DataFrame(), f"Error loading file: {str(e)}"

            # Parse translation request
            def parse_translation_request(files, prompt):
                if not files or not prompt:
                    return (
                        gr.update(visible=False),
                        gr.update(visible=False, choices=[]),
                        gr.update(visible=False, choices=[]),
                        gr.update(visible=False),
                        "Please upload files and provide translation instructions."
                    )

                try:
                    # Load first file for column detection
                    file_path = files[0].name if hasattr(files[0], 'name') else files[0]
                    df = FileConverter.read_file(file_path)

                    # Detect columns
                    translatable_cols = ColumnDetector.get_translatable_column_names(df)

                    # Parse prompt
                    request = PromptParser.parse(prompt, available_columns=list(df.columns))

                    # Validate
                    validation = PromptParser.validate_request(request)

                    # If errors or missing info, show confirmation
                    if validation['errors'] or validation['clarifications_needed']:
                        # Prepare choices
                        col_choices = request.columns if request.columns else translatable_cols
                        lang_choices = request.target_languages if request.target_languages else ["NL", "DE", "FR", "ES"]

                        summary = f"""
### Please confirm your translation request:

**Detected columns:** {', '.join(translatable_cols)}

**Your request:**
- Target languages: {', '.join(request.target_languages) if request.target_languages else 'Not specified'}
- Columns: {', '.join(request.columns) if request.columns else 'All translatable columns'}
- Formality: {request.formality}
                        """

                        if validation['clarifications_needed']:
                            summary += "\n\n**Clarifications needed:**\n" + "\n".join(f"- {c}" for c in validation['clarifications_needed'])

                        return (
                            gr.update(value=summary, visible=True),
                            gr.update(choices=col_choices, value=col_choices if request.columns else [], visible=True),
                            gr.update(choices=lang_choices, value=request.target_languages, visible=True),
                            gr.update(visible=True),
                            "Please confirm your selections above."
                        )
                    else:
                        # Request is complete, show summary
                        summary = f"""
### Translation request confirmed:

- **Columns:** {', '.join(request.columns if request.columns else translatable_cols)}
- **Target languages:** {', '.join(request.target_languages)}
- **Formality:** {request.formality}
                        """

                        return (
                            gr.update(value=summary, visible=True),
                            gr.update(choices=request.columns if request.columns else translatable_cols, value=request.columns if request.columns else translatable_cols, visible=False),
                            gr.update(choices=request.target_languages, value=request.target_languages, visible=False),
                            gr.update(visible=False),
                            "Ready to translate. Click 'Translate Files' again to start."
                        )

                except Exception as e:
                    return (
                        gr.update(visible=False),
                        gr.update(visible=False, choices=[]),
                        gr.update(visible=False, choices=[]),
                        gr.update(visible=False),
                        f"Error parsing request: {str(e)}"
                    )

            # Actual translation
            def translate_files(files, prompt, formality, glossary, context, columns=None, languages=None):
                if not files or not prompt:
                    return [], pd.DataFrame(), "Please provide files and translation instructions."

                try:
                    # Parse formality
                    formality_map = {
                        "default": "default",
                        "more (formal)": "more",
                        "less (informal)": "less"
                    }
                    formality_val = formality_map.get(formality, "default")

                    # Parse glossary selection
                    glossary_id = None
                    if glossary and glossary != "None":
                        # Extract language from glossary choice (e.g., "NL Glossary" -> "nl")
                        lang = glossary.split()[0].lower()
                        glossary_id = GLOSSARY_IDS.get(lang)

                    # Create processor
                    processor = FileTranslationProcessor(
                        glossary_id=glossary_id,
                        rate_limit_delay=2.0
                    )

                    # Get file paths
                    file_paths = [f.name if hasattr(f, 'name') else f for f in files]

                    # Process files
                    results = processor.process_multiple_files(
                        file_paths=file_paths,
                        prompt=prompt,
                        selected_columns=columns if columns else None,
                        selected_languages=languages if languages else None,
                        formality=formality_val,
                        context=context if context else None
                    )

                    # Collect output files
                    all_output_files = []
                    for result in results:
                        all_output_files.extend(result.output_files)

                    # Create results summary
                    results_df = pd.DataFrame([
                        {
                            "Input File": Path(r.input_file).name,
                            "Columns Translated": ', '.join(r.columns_translated),
                            "Languages": ', '.join(r.target_languages),
                            "Total Translations": r.total_translations,
                            "Duration": f"{r.duration_seconds:.1f}s"
                        }
                        for r in results
                    ])

                    status = f"✅ Translation complete!\n\nProcessed {len(files)} file(s), generated {len(all_output_files)} output file(s)."

                    return all_output_files, results_df, status

                except Exception as e:
                    return [], pd.DataFrame(), f"❌ Translation failed: {str(e)}"

            # Wire up events
            file_upload.change(
                fn=detect_file_columns,
                inputs=[file_upload],
                outputs=[detected_columns_output, translation_status]
            )

            translate_files_btn.click(
                fn=parse_translation_request,
                inputs=[file_upload, translation_prompt],
                outputs=[request_summary, confirm_columns, confirm_languages, confirm_button_row, translation_status]
            )

            confirm_btn.click(
                fn=translate_files,
                inputs=[file_upload, translation_prompt, formality_choice, glossary_choice, context_field, confirm_columns, confirm_languages],
                outputs=[output_files_display, results_summary, translation_status]
            )

            cancel_btn.click(
                fn=lambda: (gr.update(visible=False), gr.update(visible=False), gr.update(visible=False), gr.update(visible=False), "Cancelled"),
                outputs=[request_summary, confirm_columns, confirm_languages, confirm_button_row, translation_status]
            )

    return demo

if __name__ == "__main__":
    app = create_interface()
    app.launch(share=True)  # Creates public shareable link (expires in 72 hours)