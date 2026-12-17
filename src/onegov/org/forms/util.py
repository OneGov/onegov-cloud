import re
from dateutil.rrule import MO, TU, WE, TH, FR, SA, SU

from onegov.org import _


WEEKDAYS = (
    (MO.weekday, _('Mo')),
    (TU.weekday, _('Tu')),
    (WE.weekday, _('We')),
    (TH.weekday, _('Th')),
    (FR.weekday, _('Fr')),
    (SA.weekday, _('Sa')),
    (SU.weekday, _('Su')),
)

TIMESPANS = (
    (0, _('Disabled')),
    (182, _('6 months')),
    (365, _('1 year')),
    (712, _('2 years')),
    (1068, _('3 years')),
)

KABA_CODE_RE = re.compile(r'^[0-9]{4,6}$')

PRICING_METHODS = (
    ('free', _('Free of charge')),
    ('per_item', _('Per item')),
    ('per_hour', _('Per hour')),
    ('pricing_scheme', _('Custom pricing scheme'))
)


def coerce_first_value(value: object) -> str | None:
    """ Coerce function for keyword filter radio fields, which receive the
    same list of values as data as their multi checkbox counterparts. """

    if isinstance(value, list):
        value = value[0] if value else None
    return str(value) if value is not None else None
