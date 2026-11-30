from onegov.form import Form
from onegov.user import _
from wtforms.fields import StringField
from wtforms.validators import InputRequired


class EmailTANForm(Form):

    tan = StringField(
        label=_('Code'),
        # the TAN alphabet is all uppercase so we're nice and just
        # auto uppercase the entered data, as well as strip any
        # whitespace introduced through copy-pasta
        filters=[lambda x: '' if x is None else x, str.strip, str.upper],
        validators=[InputRequired()],
        render_kw={'autocomplete': 'one-time-code'}
    )
