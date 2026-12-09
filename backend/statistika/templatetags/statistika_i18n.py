from django import template
from django.conf import settings
from django.urls import reverse
from django.utils import translation

from ..translations import translate

register = template.Library()


@register.simple_tag(name='t')
def translate_tag(key, **values):
    """Text in the active language: ``{% t "event_detail.player_count" count=5 %}``."""
    return translate(key, values)


@register.simple_tag(takes_context=True)
def language_links(context):
    """The current page in each of ``settings.LANGUAGES``."""
    request = context.get('request')
    match = getattr(request, 'resolver_match', None)
    query = request.META.get('QUERY_STRING') if request else ''
    current = translation.get_language()
    links = []
    for code, name in settings.LANGUAGES:
        with translation.override(code):
            if match is not None:
                url = reverse(match.view_name, args=match.args, kwargs=match.kwargs)
            else:
                url = reverse('statistika:event_list')
        if query:
            url = f'{url}?{query}'
        links.append({'code': code, 'name': name, 'url': url, 'current': code == current})
    return links
