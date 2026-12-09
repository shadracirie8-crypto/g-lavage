from django import template

from core.money import format_money


register = template.Library()


@register.filter(name="money")
def money_filter(value, currency_code=""):
    return format_money(value, currency_code)
