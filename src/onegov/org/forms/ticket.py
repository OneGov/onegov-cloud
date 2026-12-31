import sedate

from functools import cached_property
from onegov.chat import MessageFile
from onegov.core.security import Private
from onegov.form import Form
from onegov.form.fields import (
    ChosenSelectField,
    ChosenSelectMultipleEmailField,
    PanelField,
    UploadMultipleFilesWithORMSupport,
)
from onegov.form.fields import MultiCheckboxField
from onegov.form.fields import TextAreaFieldWithTextModules
from onegov.form.fields import UploadFileWithORMSupport
from onegov.form.filters import strip_whitespace
from onegov.form.validators import (
    FileSizeLimit,
    MIME_TYPES_EMAIL,
    MIME_TYPES_PDF,
    StrictOptional,
    WhitelistedMimeType,
)
from onegov.form.widgets import TextAreaWithTextModules
from onegov.org import _
from onegov.pdf.pdf import TABLE_CELL_CHAR_LIMIT
from onegov.user import User
from onegov.user import UserCollection
from sqlalchemy.orm import joinedload
from wtforms.fields import BooleanField
from wtforms.fields import SelectChoice
from wtforms.fields import TextAreaField
from wtforms.validators import DataRequired
from wtforms.validators import InputRequired
from wtforms.validators import Length
from wtforms.validators import Optional
from wtforms.validators import ValidationError


from typing import TYPE_CHECKING
if TYPE_CHECKING:
    from onegov.org.models.ticket import ReservationTicket
    from onegov.org.request import OrgRequest


class TicketNoteForm(Form):

    text = TextAreaFieldWithTextModules(
        label=_('Text'),
        description=_('Your note about this ticket'),
        validators=[
            # NOTE: We need both because of strip_whitespace
            InputRequired(),
            DataRequired(),
            Length(max=TABLE_CELL_CHAR_LIMIT)
        ],
        filters=(strip_whitespace, ),
        render_kw={'rows': 10, 'data-max-length': TABLE_CELL_CHAR_LIMIT})

    files = UploadMultipleFilesWithORMSupport(
        label=_('Attachments'),
        file_class=MessageFile,
        validators=[
            Optional(),
            FileSizeLimit(10 * 1000 * 1000)
        ],
        allowed_mimetypes={*WhitelistedMimeType.whitelist, *MIME_TYPES_EMAIL},
    )


class TicketChatMessageForm(Form):

    text = TextAreaField(
        label=_('Message'),
        description=_('Your message'),
        validators=[
            # NOTE: We need both because of strip_whitespace
            InputRequired(),
            DataRequired(),
            Length(max=TABLE_CELL_CHAR_LIMIT)
        ],
        filters=(strip_whitespace, ),
        render_kw={'rows': 5, 'data-max-length': TABLE_CELL_CHAR_LIMIT})

    files = UploadMultipleFilesWithORMSupport(
        label=_('PDF'),
        file_class=MessageFile,
        validators=[Optional(), FileSizeLimit(10 * 1000 * 1000)],
        allowed_mimetypes=MIME_TYPES_PDF,
    )

    def validate_text(self, field: TextAreaField) -> None:
        if not self.text.data or not self.text.data.strip():
            raise ValidationError(_('The message is empty'))


class InternalTicketChatMessageForm(TicketChatMessageForm):

    if TYPE_CHECKING:
        request: OrgRequest

    allow_file: bool = False

    notify_hint = PanelField(
        label=_('Notify about replies hint'),
        kind='callout',
        text=_(
            'The "Always send email notifications for new ticket messages" '
            'setting is enabled. You will receive an email whenever theres a '
            'reply to your messages. You can change this behaviour in the '
            'general ticket settings.'
        )
    )

    notify = BooleanField(
        label=_('Notify me about replies'),
        default=True,
    )

    def on_request(self) -> None:
        if not self.allow_file:
            self.delete_field('files')
        self.text.widget = TextAreaWithTextModules()
        if self.request.app.org.ticket_always_notify:
            self.delete_field('notify')
        else:
            self.delete_field('notify_hint')


class ReservationTicketChatMessageForm(InternalTicketChatMessageForm):

    allow_file: bool = True


class ExtendedInternalTicketChatMessageForm(InternalTicketChatMessageForm):
    """ Extends the form with Email BCC-Fields. """

    email_bcc = ChosenSelectMultipleEmailField(
        label=_('BCC'),
        fieldset=('Email'),
        description=_('You can send a copy of the message to one or more '
                      'recipients'),
        validators=[StrictOptional()],
        choices=[]
    )

    email_attachment = UploadFileWithORMSupport(
        label=_('Attachment'),
        fieldset=_('Email'),
        file_class=MessageFile,
        validators=[
            Optional(),
            FileSizeLimit(10 * 1000 * 1000)
        ]
    )

    @cached_property
    def internal_email_recipients(self) -> tuple[tuple[str, str], ...]:
        query = self.request.session.query(User.username, User.title)
        query = query.filter(User.active)
        return tuple(
            (username, title) for username, title in query if '@' in username
        )

    def on_request(self) -> None:
        super().on_request()
        self.email_bcc.choices = self.internal_email_recipients  # type:ignore


class TicketAssignmentForm(Form):

    usernames: dict[str, str]

    user = ChosenSelectField(
        _('User'),
        choices=[],
        validators=[
            InputRequired()
        ],
    )

    @property
    def username(self) -> str | None:
        return self.usernames.get(str(self.user.data))

    def on_request(self) -> None:
        query = UserCollection(self.request.session).query()
        query = query.filter(User.active.is_(True))
        query = query.options(joinedload(User.groups))

        users = [
            user
            for user in query
            if self.request.has_permission(self.model, Private, user)
        ]
        self.usernames = {str(user.id): user.username for user in users}
        self.user.choices = [
            SelectChoice(
                str(user.id),
                f'{user.title} ({", ".join(str(g.name) for g in user.groups)})'
                if user.groups
                else user.title
            )
            for user in users
        ]


def tag_choices(
    form: TicketChangeTagForm,
    field: ChosenSelectField
) -> list[SelectChoice]:
    choices = [
        SelectChoice(tag)
        for item in form.request.app.org.ticket_tags
        for tag in (item.keys() if isinstance(item, dict) else (item,))
    ]
    choices.insert(0, SelectChoice(''))
    return choices


class TicketChangeTagForm(Form):

    if TYPE_CHECKING:
        request: OrgRequest

    tag = ChosenSelectField(
        _('Tag'),
        choices=tag_choices,
    )


class RequestCancellationForm(Form):
    """Cancellation request form for reservation tickets.

    Shows reservation checkboxes when there are multiple reservations,
    allowing the user to select which ones to cancel. For a single
    reservation the checkbox field is removed and the form acts as a
    plain confirmation.
    """

    if TYPE_CHECKING:
        model: ReservationTicket

    reservation_ids = MultiCheckboxField(
        label=_('Select reservations to cancel'),
        coerce=int,
        validators=[DataRequired()],
    )

    def on_request(self) -> None:
        now = sedate.utcnow()
        reservations = [
            r for r in self.model.handler.reservations
            if r.start is not None and r.start > now
        ]

        if len(reservations) <= 1:
            self.delete_field('reservation_ids')
            return

        self.reservation_ids.choices = [
            SelectChoice(
                str(r.id),
                self.model.handler.get_reservation_title(r)
            )
            for r in reservations
        ]
        if not self.request.POST:
            self.reservation_ids.data = [r.id for r in reservations]
