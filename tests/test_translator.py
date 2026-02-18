import pytest
from unittest.mock import patch, MagicMock
from poc_deepl_translations.src.translator import translate_text

import requests

@pytest.fixture
def mock_requests_post():
    """Fixture to mock requests.post."""
    with patch('requests.post') as mock_post:
        yield mock_post

def test_translate_text_success(mock_requests_post):
    """Tests successful translation with quality parameters."""
    # Configure the mock to return a successful response
    mock_response = MagicMock()
    mock_response.status_code = 200
    mock_response.json.return_value = {
        'translations': [{'text': 'Hallo, wereld!'}]
    }
    mock_requests_post.return_value = mock_response

    text = "Hello, world!"
    target_lang = "NL"
    result = translate_text(text, target_lang)

    # Assert that requests.post was called
    mock_requests_post.assert_called_once()

    # Verify quality parameters are included in the request
    call_args = mock_requests_post.call_args
    assert call_args[1]['json']['model_type'] == 'prefer_quality_optimized'
    assert call_args[1]['json']['formality'] == 'prefer_more'
    assert call_args[1]['json']['source_lang'] == 'EN'
    assert call_args[1]['json']['target_lang'] == 'NL'
    assert call_args[1]['json']['text'] == [text]

    # Assert that the result is the mocked response
    assert result is not None
    assert result['translations'][0]['text'] == 'Hallo, wereld!'


def test_translate_text_failure(mock_requests_post):
    """Tests failed translation."""
    # Configure the mock to raise an exception
    mock_requests_post.side_effect = requests.exceptions.RequestException("API Error")

    text = "Hello, world!"
    target_lang = "DE"
    result = translate_text(text, target_lang)

    # Assert that requests.post was called
    mock_requests_post.assert_called_once()

    # Assert that the result is None
    assert result is None


def test_translate_text_with_context(mock_requests_post):
    """Tests translation with context parameter."""
    # Configure the mock to return a successful response
    mock_response = MagicMock()
    mock_response.status_code = 200
    mock_response.json.return_value = {
        'translations': [{'text': 'Verteiler'}]
    }
    mock_requests_post.return_value = mock_response

    text = "Manifold"
    context = "This hydraulic manifold is used in CNC machining applications."
    target_lang = "DE"
    result = translate_text(text, target_lang, context=context)

    # Assert that requests.post was called
    mock_requests_post.assert_called_once()

    # Verify context parameter is included in the request
    call_args = mock_requests_post.call_args
    assert call_args[1]['json']['context'] == context
    assert call_args[1]['json']['model_type'] == 'prefer_quality_optimized'
    assert call_args[1]['json']['formality'] == 'prefer_more'

    # Assert that the result is the mocked response
    assert result is not None
    assert result['translations'][0]['text'] == 'Verteiler'


def test_translate_text_custom_formality(mock_requests_post):
    """Tests translation with custom formality parameter."""
    # Configure the mock to return a successful response
    mock_response = MagicMock()
    mock_response.status_code = 200
    mock_response.json.return_value = {
        'translations': [{'text': 'Hoi daar!'}]
    }
    mock_requests_post.return_value = mock_response

    text = "Hello there!"
    target_lang = "NL"
    result = translate_text(text, target_lang, formality="prefer_less")

    # Assert that requests.post was called
    mock_requests_post.assert_called_once()

    # Verify formality parameter is set correctly
    call_args = mock_requests_post.call_args
    assert call_args[1]['json']['formality'] == 'prefer_less'

    # Assert that the result is the mocked response
    assert result is not None


def test_translate_text_french(mock_requests_post):
    """Tests French translation with quality parameters."""
    # Configure the mock to return a successful response
    mock_response = MagicMock()
    mock_response.status_code = 200
    mock_response.json.return_value = {
        'translations': [{'text': 'Bonjour, le monde!', 'detected_source_language': 'EN'}]
    }
    mock_requests_post.return_value = mock_response

    text = "Hello, world!"
    target_lang = "FR"
    result = translate_text(text, target_lang)

    # Assert that requests.post was called
    mock_requests_post.assert_called_once()

    # Verify quality parameters and French target language
    call_args = mock_requests_post.call_args
    assert call_args[1]['json']['model_type'] == 'prefer_quality_optimized'
    assert call_args[1]['json']['formality'] == 'prefer_more'
    assert call_args[1]['json']['source_lang'] == 'EN'
    assert call_args[1]['json']['target_lang'] == 'FR'
    assert call_args[1]['json']['text'] == [text]

    # Assert that the result is the mocked response
    assert result is not None
    assert result['translations'][0]['text'] == 'Bonjour, le monde!'
    assert result['translations'][0]['detected_source_language'] == 'EN'


def test_translate_text_with_glossary(mock_requests_post):
    """Tests translation with glossary_id parameter."""
    # Configure the mock to return a successful response
    mock_response = MagicMock()
    mock_response.status_code = 200
    mock_response.json.return_value = {
        'translations': [{'text': 'hydraulisch manifold', 'detected_source_language': 'EN'}]
    }
    mock_requests_post.return_value = mock_response

    text = "hydraulic manifold"
    target_lang = "NL"
    glossary_id = "test-glossary-123"
    result = translate_text(text, target_lang, glossary_id=glossary_id)

    # Assert that requests.post was called
    mock_requests_post.assert_called_once()

    # Verify glossary_id is included in the request
    call_args = mock_requests_post.call_args
    assert call_args[1]['json']['glossary_id'] == glossary_id
    assert call_args[1]['json']['target_lang'] == 'NL'
    assert call_args[1]['json']['text'] == [text]

    # Assert that the result is the mocked response
    assert result is not None
    assert result['translations'][0]['text'] == 'hydraulisch manifold'