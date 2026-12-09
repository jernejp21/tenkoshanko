import re
from pathlib import Path

from django.conf import settings
from django.template import Context, Template
from django.test import SimpleTestCase
from django.utils import translation

from statistika.translations import PLACEHOLDER, catalog, translate

TEMPLATES_DIR = Path(__file__).resolve().parent.parent / 'templates' / 'statistika'


class TranslationTests(SimpleTestCase):
    def test_languages_have_the_same_texts_and_placeholders(self):
        default = catalog(settings.LANGUAGE_CODE)
        for code, _name in settings.LANGUAGES:
            with self.subTest(language=code):
                texts = catalog(code)
                self.assertEqual(sorted(texts), sorted(default))
                for key, text in texts.items():
                    self.assertEqual(
                        set(PLACEHOLDER.findall(text)), set(PLACEHOLDER.findall(default[key])), key
                    )

    def test_templates_use_existing_keys(self):
        used = {
            key
            for path in TEMPLATES_DIR.glob('*.html')
            for key in re.findall(r'{%\s*t\s+["\']([^"\']+)["\']', path.read_text(encoding='utf-8'))
        }
        self.assertTrue(used)
        self.assertEqual(used - catalog(settings.LANGUAGE_CODE).keys(), set())

    def test_missing_text_falls_back_to_default_language_and_then_to_key(self):
        self.assertEqual(
            translate('site.name', language='de'),
            translate('site.name', language=settings.LANGUAGE_CODE),
        )
        self.assertEqual(translate('no.such.key'), 'no.such.key')

    def test_tag_fills_in_and_escapes_values(self):
        template = Template('{% load statistika_i18n %}{% t "player_detail.rank_of" rank=rank count=4 %}')
        with translation.override('en'):
            self.assertEqual(template.render(Context({'rank': '<b>3</b>'})), '&lt;b&gt;3&lt;/b&gt; of 4')
