from decimal import ROUND_HALF_UP, Decimal
from fractions import Fraction

from django import template
from django.utils.formats import number_format

register = template.Library()


@register.filter
def format_score(value):
    """Show a score (in points) in thousands with one decimal and a sign, e.g. 17400 -> "+17,4"."""
    if value is None or value == '':
        return ''
    thousands = Fraction(value) / 1000
    rounded = (Decimal(thousands.numerator) / Decimal(thousands.denominator)).quantize(
        Decimal('0.1'), rounding=ROUND_HALF_UP
    )
    if rounded == 0:
        rounded = abs(rounded)
        
    if rounded >= 0:
        formatted = number_format(rounded, decimal_pos=1, force_grouping=True)
        formatted = f'+ {formatted}'
    elif rounded < 0:
        formatted = number_format(-rounded, decimal_pos=1, force_grouping=True)
        formatted = f'▲ {formatted}'
    return formatted


@register.filter
def format_points(value):
    """Show raw points with a thousands separator, e.g. 32400 -> "32.400"."""
    if value is None or value == '':
        return ''
    return number_format(value, force_grouping=True)


@register.filter
def score_class(value):
    """CSS class for the sign of a score as it is displayed."""
    formatted = format_score(value)
    if formatted.startswith('+'):
        return 'pos'
    if formatted.startswith('▲'):
        return 'neg'
    return ''
