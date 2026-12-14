"""Texts of the public pages in all languages.

Each language has its own file ``templates/i18n/<language code>.json``. Nested objects are
flattened into dotted keys, e.g. ``{"site": {"name": "..."}}`` gives the key ``site.name``.
Texts may contain named placeholders such as ``{count}``.
"""

import json
import re
from functools import cache
from pathlib import Path

from django.conf import settings
from django.utils import translation
from django.utils.functional import lazy

I18N_DIR = Path(__file__).parent / 'templates' / 'i18n'
PLACEHOLDER = re.compile(r'\{(\w+)\}')


@cache
def catalog(language):
    """Return ``{dotted key: text}`` for the language, or ``{}`` if it has no file."""
    try:
        # utf-8-sig also accepts files saved with a BOM (e.g. by Notepad).
        with open(I18N_DIR / f'{language}.json', encoding='utf-8-sig') as file:
            texts = json.load(file)
    except FileNotFoundError:
        return {}
    return dict(_flatten(texts))


def _flatten(texts, prefix=''):
    for key, value in texts.items():
        if isinstance(value, dict):
            yield from _flatten(value, f'{prefix}{key}.')
        else:
            yield prefix + key, value


def translate(key, values=None, language=None):
    """Return the text for ``key`` in the language (by default the active one).

    Missing texts fall back to ``LANGUAGE_CODE`` and then to the key itself. Placeholders are
    replaced with ``values``; placeholders without a value are left as they are.
    """
    language = language or translation.get_language() or settings.LANGUAGE_CODE
    text = catalog(language).get(key)
    if text is None:
        text = catalog(settings.LANGUAGE_CODE).get(key, key)
    if values:
        text = PLACEHOLDER.sub(
            lambda match: str(values[match[1]]) if match[1] in values else match[0], text
        )
    return text


# For texts defined at import time (model fields, admin titles); resolved when displayed.
translate_lazy = lazy(translate, str)


def clear_on_change(sender, file_path, **kwargs):
    """Let the development server pick up edited translations without a restart."""
    if file_path.suffix == '.json':
        catalog.cache_clear()
