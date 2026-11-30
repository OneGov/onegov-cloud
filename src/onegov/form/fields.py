import inspect
import phonenumbers
import re
import sedate

from cssutils.css import CSSStyleSheet  # type:ignore[import-untyped]
from datetime import timedelta
from enum import Enum
from itertools import chain, zip_longest
from email_validator import validate_email, EmailNotValidError
from markupsafe import escape, Markup
from onegov.core.custom import json
from onegov.core.html import sanitize_html
from onegov.core.utils import binary_to_dictionary
from onegov.core.utils import dictionary_to_binary
from onegov.file.utils import as_fileintent
from onegov.file.utils import IMAGE_MIME_TYPES_AND_SVG
from onegov.form import log, _
from onegov.form.errors import FormParsingError
from onegov.form.utils import path_to_filename
from onegov.form.validators import (
    ValidPhoneNumber,
    WhitelistedMimeType,
)
from onegov.form.widgets import ChosenSelectWidget
from onegov.form.widgets import LinkPanelWidget
from onegov.form.widgets import DurationInput
from onegov.form.widgets import HoneyPotWidget
from onegov.form.widgets import IconWidget
from onegov.form.widgets import MultiCheckboxWidget
from onegov.form.widgets import OrderedMultiCheckboxWidget
from onegov.form.widgets import PanelWidget
from onegov.form.widgets import PreviewWidget
from onegov.form.widgets import TableFieldWidget
from onegov.form.widgets import TagsWidget
from onegov.form.widgets import TextAreaWithTextModules
from onegov.form.widgets import TreeSelectWidget
from onegov.form.widgets import TypeAheadInput
from onegov.form.widgets import UploadWidget
from onegov.form.widgets import UploadMultipleWidget
from operator import attrgetter
from webcolors import name_to_hex, normalize_hex
from werkzeug.datastructures import MultiDict
from wtforms.fields import Choice
from wtforms.fields import DateTimeLocalField as DateTimeLocalFieldBase
from wtforms.fields import Field
from wtforms.fields import FieldList
from wtforms.fields import FileField
from wtforms.fields import SelectChoice
from wtforms.fields import SelectField
from wtforms.fields import SelectMultipleField
from wtforms.fields import StringField
from wtforms.fields import TelField
from wtforms.fields import TextAreaField
from wtforms.fields import TimeField as DefaultTimeField
from wtforms.fields.core import UnboundField
from wtforms.utils import unset_value
from wtforms.validators import DataRequired
from wtforms.validators import InputRequired
from wtforms.validators import StopValidation
from wtforms.validators import URL
from wtforms.validators import ValidationError
from wtforms.widgets import CheckboxInput, ColorInput, TextInput


from typing import Any, cast, IO, Literal, TYPE_CHECKING
if TYPE_CHECKING:
    from collections.abc import Callable, Iterable, Iterator, Sequence
    from collections.abc import Collection
    from datetime import datetime
    from onegov.core.types import FileDict as StrictFileDict
    from onegov.file import File
    from onegov.form import Form
    from onegov.form.parser import ParsedForm
    from onegov.form.types import (
        FormT, Filter, PricingRules, RawFormValue,
        SelectChoices, SelectChoicesCallback, Validators, Widget)
    from typing import NotRequired, TypedDict, Self
    from webob.request import _FieldStorageWithFile
    from wtforms.datalist import DataList
    from wtforms.form import BaseForm
    from wtforms.meta import (
        _MultiDictLikeWithGetlist, _SupportsGettextAndNgettext, DefaultMeta)

    type TreeSelectNodes[FieldT: _TreeSelectMixin] = (
        Iterable[TreeSelectNode]
        | Callable[[Any, FieldT], Iterable[TreeSelectNode]]
    )

    class FileDict(TypedDict, total=False):
        data: str
        filename: str | None
        mimetype: str
        size: int

    class TreeSelectNode(TypedDict):
        name: str
        value: str
        children: Sequence[TreeSelectNode]
        disabled: NotRequired[bool]
        isGroupSelectable: NotRequired[bool]
        htmlAttr: NotRequired[dict[str, str]]

    # this is only generic at type checking time
    class UploadMultipleBase(FieldList['UploadField']):
        pass

    _TreeSelectMixinBase = SelectField
else:
    UploadMultipleBase = FieldList
    _TreeSelectMixinBase = object


FIELDS_NO_RENDERED_PLACEHOLDER = (
    'MultiCheckboxField', 'RadioField', 'OrderedMultiCheckboxField',
    'UploadField', 'ChosenSelectField', 'ChosenSelectMultipleField',
    'PreviewField', 'PanelField', 'UploadFileWithORMSupport',
    'TreeSelectField', 'TreeSelectMultipleField', 'FieldTable',
)


class URLField(StringField):
    """
    A non-native version of the URL field that uses a default text field.

    It instead relies on `wtforms.validators.URL` and normalizes URLs with
    missing scheme to use `https://` or a given scheme by default. This
    behavior can be turned off by setting `default_scheme` to `None`.
    """
    def __init__(
        self,
        label: str | None = None,
        validators: Validators[FormT, Self] | None = None,
        filters: Sequence[Filter] = (),
        description: str = '',
        id: str | None = None,
        default: str | None = None,
        invalid_value_message: str | None = None,
        widget: Widget[Self] | None = None,
        render_kw: dict[str, Any] | None = None,
        name: str | None = None,
        datalist: DataList | str | None = None,
        default_scheme: str | None = 'https',
        _form: BaseForm | None = None,
        _prefix: str = '',
        _translations: _SupportsGettextAndNgettext | None = None,
        _meta: DefaultMeta | None = None,
        # onegov specific kwargs that get popped off
        *,
        fieldset: str | None = None,
        depends_on: Sequence[Any] | None = None,
        pricing: PricingRules | None = None,
    ) -> None:

        if validators is None:
            validators = ()

        if not any(isinstance(validator, URL) for validator in validators):
            validators = [
                *validators,
                URL(allow_ip=False)
            ]

        self.default_scheme = default_scheme

        if default_scheme:
            if render_kw is None:
                render_kw = {}

            render_kw.setdefault('placeholder', f'{self.default_scheme}://')

        super().__init__(
            label=label,
            validators=validators,
            filters=filters,
            description=description,
            id=id,
            default=default,
            invalid_value_message=invalid_value_message,
            widget=widget,
            render_kw=render_kw,
            name=name,
            datalist=datalist,
            _form=_form,
            _prefix=_prefix,
            _translations=_translations,
            _meta=_meta,
        )

    def process_formdata(self, valuelist: list[RawFormValue]) -> None:
        if not valuelist:
            return

        # if no scheme was given, use the default scheme
        value = valuelist[0]
        if (
            isinstance(value, str)
            and value
            and self.default_scheme
            and '://' not in value
        ):
            valuelist[0] = f'{self.default_scheme}://{value}'

        super().process_formdata(valuelist)


class TimeField(DefaultTimeField):
    """
    Fixes the case for MS Edge Browser that returns the 'valuelist'
    as [08:00:000] instead of [08:00:00]. This is only the case of the time
    is set with the js popup, not when switching the time
    e.g. with the arrow keys on the form.
    """

    def process_formdata(self, valuelist: list[RawFormValue]) -> None:
        if not valuelist:
            return

        valuelist = [t[:8] for t in valuelist]  # type:ignore[index]
        super().process_formdata(valuelist)


# NOTE: For now this is exactly what we use it for: a 5 minute-granularity
#       input field with an hour and minute component. We can make this
#       more flexible in the future, if we need it.
class DurationField(Field):

    widget = DurationInput()

    data: timedelta | None

    def process_formdata(self, valuelist: list[RawFormValue]) -> None:
        if not (len(valuelist) == 2 and valuelist[0] and valuelist[1]):
            self.data = None
            return

        hours, minutes = map(int, valuelist)  # type: ignore[arg-type]
        if not (0 <= hours <= 24):
            self.data = None
            raise ValueError(_('Invalid number of hours'))
        if not (0 <= minutes <= 60) or (minutes % 5 != 0):
            self.data = None
            raise ValueError(_('Invalid number of minutes'))

        if not (hours or minutes):
            self.data = None
            return

        self.data = timedelta(hours=hours, minutes=minutes)


class TranslatedSelectField(SelectField):
    """ A select field which translates the option labels. """

    def __init__(
        self,
        label: str | None = None,
        validators: Validators[FormT, Self] | None = None,
        coerce: Callable[[Any], Any] = str,
        choices: SelectChoices[Self] | None = None,
        choices_sorted: bool = False,
        validate_choice: bool = True,
        invalid_value_message: str | None = None,
        invalid_choice_message: str | None = None,
        *,
        filters: Sequence[Filter] = (),
        description: str = '',
        id: str | None = None,
        default: object | None = None,
        widget: Widget[Self] | None = None,
        option_widget: Widget[SelectField._Option] | None = None,
        render_kw: dict[str, Any] | None = None,
        name: str | None = None,
        datalist: DataList | str | None = None,
        _form: BaseForm | None = None,
        _prefix: str = '',
        _translations: _SupportsGettextAndNgettext | None = None,
        _meta: DefaultMeta | None = None,
        # onegov specific kwargs that get popped off
        fieldset: str | None = None,
        depends_on: Sequence[Any] | None = None,
        pricing: PricingRules | None = None,
        discount: dict[str, float] | None = None,
    ):
        self.choices_sorted = choices_sorted
        super().__init__(
            label=label,
            validators=validators,
            coerce=coerce,
            choices=choices,
            validate_choice=validate_choice,
            invalid_value_message=invalid_value_message,
            invalid_choice_message=invalid_choice_message,
            filters=filters,
            description=description,
            id=id,
            default=default,
            widget=widget,
            option_widget=option_widget,
            render_kw=render_kw,
            name=name,
            datalist=datalist,
            _form=_form,
            _prefix=_prefix,
            _translations=_translations,
            _meta=_meta,
        )

    # TODO: If we ever want to do support optgroups we also need
    #       to override iter_groups
    def iter_choices(self) -> Iterator[Choice]:
        choices = []

        for choice in super().iter_choices():
            choice = choice._replace(
                label=self.meta.request.translate(choice.label))

            if self.choices_sorted:
                choices.append(choice)
            else:
                yield choice

        if self.choices_sorted:
            choices.sort(key=attrgetter('label'))
            for choice in choices:
                yield choice


class MultiCheckboxField(SelectMultipleField):
    widget = MultiCheckboxWidget()
    option_widget = CheckboxInput()
    contains_labels = True


class OrderedMultiCheckboxField(MultiCheckboxField):
    widget = OrderedMultiCheckboxWidget()


class UploadField(FileField):
    """ A custom file field that turns the uploaded file into a compressed
    base64 string together with the filename, size and mimetype.

    """

    widget = UploadWidget()
    action: Literal['keep', 'replace', 'delete']
    file: IO[bytes] | None
    filename: str | None

    def __init__(
        self,
        label: str | None = None,
        validators: Validators[FormT, Self] | None = None,
        filters: Sequence[Filter] = (),
        description: str = '',
        id: str | None = None,
        default: StrictFileDict | None = None,
        invalid_value_message: str | None = None,
        widget: Widget[Self] | None = None,
        render_kw: dict[str, Any] | None = None,
        name: str | None = None,
        datalist: DataList | str | None = None,
        allowed_mimetypes: Collection[str] | None = None,
        _form: BaseForm | None = None,
        _prefix: str = '',
        _translations: _SupportsGettextAndNgettext | None = None,
        _meta: DefaultMeta | None = None,
        # onegov specific kwargs that get popped off
        *,
        fieldset: str | None = None,
        depends_on: Sequence[Any] | None = None,
        pricing: PricingRules | None = None,
    ):
        if validators:
            assert not any(isinstance(v, WhitelistedMimeType)
                           for v in validators), (
                'Use parameter "allowed_mimetypes" instead of adding a '
                'WhitelistedMimeType validator directly'
            )
        if allowed_mimetypes:
            self.mimetypes = set(allowed_mimetypes)
        else:
            self.mimetypes = set(WhitelistedMimeType.whitelist)

        super().__init__(
            label=label,
            validators=validators,
            filters=filters,
            description=description,
            id=id,
            default=default,
            invalid_value_message=invalid_value_message,
            widget=widget,
            render_kw=render_kw,
            name=name,
            datalist=datalist,
            _form=_form,
            _prefix=_prefix,
            _translations=_translations,
            _meta=_meta,
        )

    # this is not quite accurate, since it is either a dictionary with all
    # the keys or none of the keys, which would make type narrowing easier
    # unfortunately a union of two TypedDict will narrow to the TypedDict
    # with the fewest shared keys, which would always be an empty dictionary
    @property
    def data(self) -> StrictFileDict | FileDict | None:
        frame = inspect.currentframe()
        assert frame is not None and frame.f_back is not None
        caller = frame.f_back.f_locals.get('self')

        # give the required validators the idea that the data is there
        # when the action was to keep the current file - an evil approach
        if isinstance(caller, (DataRequired, InputRequired)):
            truthy: Any = (
                getattr(self, '_data', None)
                or getattr(self, 'action', None) == 'keep'
            )

            return truthy

        return getattr(self, '_data', None)

    @data.setter
    def data(self, value: FileDict) -> None:
        self._data = value

    @property
    def is_image(self) -> bool:
        if not self.data:
            return False
        return self.data.get('mimetype') in IMAGE_MIME_TYPES_AND_SVG

    def process_formdata(self, valuelist: list[RawFormValue]) -> None:

        if not valuelist:
            self.data = {}
            return

        fieldstorage: RawFormValue
        action: RawFormValue
        if len(valuelist) == 4:
            # resend_upload
            action = valuelist[0]
            fieldstorage = valuelist[1]
            # NOTE: I'm not sure why mypy complains here, a total version
            #       of a TypedDict should be assignable to a non-total version
            self.data = binary_to_dictionary(  # type: ignore[assignment]
                dictionary_to_binary({'data': str(valuelist[3])}),
                str(valuelist[2])
            )
        elif len(valuelist) == 2:
            # force_simple
            action, fieldstorage = valuelist
        else:
            # default
            action = 'replace'
            fieldstorage = valuelist[0]

        if action == 'replace':
            self.action = 'replace'
            self.data = self.process_fieldstorage(fieldstorage)
        elif action == 'delete':
            self.action = 'delete'
            self.data = {}
        elif action == 'keep':
            self.action = 'keep'
        else:
            raise NotImplementedError()

    def process_fieldstorage(
        self,
        fs: RawFormValue
    ) -> FileDict:

        self.file = getattr(fs, 'file', getattr(fs, 'stream', None))
        self.filename = path_to_filename(getattr(fs, 'filename', None))

        if not self.file:
            return {}

        self.file.seek(0)

        try:
            return binary_to_dictionary(self.file.read(), self.filename)  # type: ignore[return-value]
        finally:
            self.file.seek(0)

    def post_validate(
        self,
        form: BaseForm,
        validation_stopped: bool
    ) -> None:
        if validation_stopped:
            return
        if self.data and self.mimetypes:
            if self.data.get('mimetype') not in self.mimetypes:
                raise ValidationError(_(
                    'Files of this type are not supported.'))


class UploadFileWithORMSupport(UploadField):
    """ Extends the upload field with onegov.file support. """

    file_class: type[File]

    def __init__(self, *args: Any, **kwargs: Any):
        self.file_class = kwargs.pop('file_class')
        super().__init__(*args, **kwargs)

    def create(self) -> File | None:
        if not getattr(self, 'file', None):
            return None

        assert self.file is not None
        self.file.filename = self.filename  # type:ignore[attr-defined]
        self.file.seek(0)

        return self.file_class(
            name=self.filename,
            reference=as_fileintent(self.file, self.filename)
        )

    def populate_obj(self, obj: object, name: str) -> None:
        if not getattr(self, 'action', None):
            return

        if self.action == 'keep':
            pass

        elif self.action == 'delete':
            setattr(obj, name, None)

        elif self.action == 'replace':
            setattr(obj, name, self.create())

        else:
            raise NotImplementedError(f'Unknown action: {self.action}')

    def process_data(self, value: File | None) -> None:
        if value:
            try:
                size = value.reference.file.content_length
            except OSError:
                # if the file doesn't exist on disk we try to fail
                # silently for now
                size = -1
            self.data = {
                'filename': value.name,
                'size': size,
                'mimetype': value.reference.content_type
            }
        else:
            super().process_data(value)


class UploadMultipleField(UploadMultipleBase, FileField):
    """ A custom file field that turns the uploaded files into a list of
    compressed base64 strings together with the filename, size and mimetype.

    This acts both like a single file field with multiple and like a list
    of :class:`onegov.form.fields.UploadFile` for uploaded files. This way
    we get the best of both worlds.

    """

    widget = UploadMultipleWidget()
    raw_data: list[RawFormValue]

    if TYPE_CHECKING:
        _separator: str

        def _add_entry(self, d: _MultiDictLikeWithGetlist, /) -> UploadField:
            ...

    upload_field_class: type[UploadField] = UploadField
    upload_widget: Widget[UploadField] = UploadWidget()

    def __init__(
        self,
        label: str | None = None,
        validators: Validators[FormT, UploadField] | None = None,
        filters: Sequence[Filter] = (),
        description: str = '',
        id: str | None = None,
        default: Sequence[FileDict] = (),
        invalid_value_message: str | None = None,
        widget: Widget[Self] | None = None,
        render_kw: dict[str, Any] | None = None,
        name: str | None = None,
        datalist: DataList | str | None = None,
        upload_widget: Widget[UploadField] | None = None,
        allowed_mimetypes: Collection[str] | None = None,
        _form: BaseForm | None = None,
        _prefix: str = '',
        _translations: _SupportsGettextAndNgettext | None = None,
        _meta: DefaultMeta | None = None,
        # onegov specific kwargs that get popped off
        *,
        fieldset: str | None = None,
        depends_on: Sequence[Any] | None = None,
        pricing: PricingRules | None = None,
        # if we change the upload_field_class there may be additional
        # parameters that are allowed so we pass them through
        **extra_arguments: Any
    ):
        if upload_widget is None:
            upload_widget = self.upload_widget

        if allowed_mimetypes:
            self.mimetypes = set(allowed_mimetypes)
        else:
            self.mimetypes = set(WhitelistedMimeType.whitelist)

        # a lot of the arguments we just pass through to the subfield
        # FIXME: the mimetype ValidationError raised by a dynamically added
        #        subfield is not localized (renders the English msgid), unlike
        #        the identical check on a plain UploadField - the subfield's
        #        translations are not bound the same way. Localize this, e.g.
        #        by validating mimetypes at this (list) level instead.
        unbound_field = self.upload_field_class(
            filters=filters,
            description=description,
            invalid_value_message=invalid_value_message,
            widget=upload_widget,
            render_kw=render_kw,
            allowed_mimetypes=allowed_mimetypes,
            validators=validators,  # type: ignore[arg-type]
            **extra_arguments
        )
        self.upload_required = any(
            isinstance(validator, (InputRequired, DataRequired))
            for validator in validators or ()
        )
        super().__init__(
            unbound_field,
            label,
            min_entries=0,
            max_entries=None,
            id=id,
            default=default,
            invalid_value_message=invalid_value_message,
            widget=widget,  # type:ignore[arg-type]
            render_kw=render_kw,
            datalist=datalist,
            name=name,
            _form=_form,
            _prefix=_prefix,
            _translations=_translations,
            _meta=_meta
        )

    def __bool__(self) -> Literal[True]:
        # because FieldList implements __len__ this field would evaluate
        # to False if no files have been uploaded, which is not generally
        # what we want
        return True

    def process(
        self,
        formdata: _MultiDictLikeWithGetlist | None,
        data: object = unset_value,
        extra_filters: Sequence[Filter] | None = None
    ) -> None:
        self.process_errors = []

        # process the sub-fields
        super().process(formdata, data=data, extra_filters=extra_filters)

        # process the top-level multiple file field
        if formdata is not None:
            if self.name in formdata:
                self.raw_data = formdata.getlist(self.name)
            else:
                self.raw_data = []

            try:
                self.process_formdata(self.raw_data)
            except ValueError as e:
                self.process_errors.append(e.args[0])

    def append_entry_from_field_storage(
        self,
        fs: _FieldStorageWithFile
    ) -> UploadField:
        # we fake the formdata for the new field
        # we use a werkzeug MultiDict because the WebOb version
        # needs to get wrapped to be usable in WTForms
        formdata: MultiDict[str, RawFormValue] = MultiDict()
        name = f'{self.short_name}{self._separator}{len(self)}'
        formdata.add(name, fs)
        return self._add_entry(formdata)

    def process_formdata(self, valuelist: list[RawFormValue]) -> None:
        if not valuelist:
            return

        # only create entries for valid field storage
        for value in valuelist:
            if isinstance(value, str):
                continue

            if hasattr(value, 'file') or hasattr(value, 'stream'):
                self.append_entry_from_field_storage(value)

    def pre_validate(self, form: BaseForm) -> None:
        if self.upload_required and not any(
            field.action != 'delete'
            for field in self
            if hasattr(field, 'action')
        ):
            raise StopValidation(self.gettext('This field is required.'))


class _DummyFile:
    file: File | None


class UploadMultipleFilesWithORMSupport(UploadMultipleField):
    """ Extends the upload multiple field with onegov.file support. """

    file_class: type[File]
    added_files: list[File]
    upload_field_class = UploadFileWithORMSupport

    def __init__(self, *args: Any, **kwargs: Any):
        self.file_class = kwargs['file_class']
        super().__init__(*args, **kwargs)

    def create(self) -> list[File]:
        output: list[File] = []
        for field in self.entries:
            file = cast('UploadFileWithORMSupport', field).create()
            if file is not None and file not in output:
                output.append(file)
        return output

    def populate_obj(self, obj: object, name: str) -> None:
        self.added_files = []
        files = getattr(obj, name, ())
        output: list[File] = []
        for field, file in zip_longest(self.entries, files):
            if field is None:
                # this generally shouldn't happen, but we should
                # guard against it anyways, since it can happen
                # if people manually call pop_entry()
                break

            dummy = _DummyFile()
            dummy.file = file
            field.populate_obj(dummy, 'file')
            # avoid generating multiple links to the same file
            if dummy.file is not None and dummy.file not in output:
                output.append(dummy.file)
                if (
                    dummy.file is not file
                    # an upload field may mark a file as having already
                    # existed previously, in this case we don't consider
                    # it having being added
                    and getattr(field, 'existing_file', None) is None
                ):
                    # added file
                    self.added_files.append(dummy.file)

        setattr(obj, name, output)


class TextAreaFieldWithTextModules(TextAreaField):
    """ A textfield with text module selection/insertion. """

    widget = TextAreaWithTextModules()


class VideoURLField(URLField):

    pass


class HtmlField(TextAreaField):
    """ A textfield with html with integrated sanitation. """

    data: Markup | None

    if not TYPE_CHECKING:
        # keep the original signature intact
        def __init__(self, *args: Any, **kwargs: Any):
            self.form = kwargs.get('_form')

            if not (render_kw := kwargs.get('render_kw', {})).get('class_'):
                render_kw['class_'] = 'editor'
                kwargs['render_kw'] = render_kw

            super().__init__(*args, **kwargs)

    def pre_validate(self, form: BaseForm) -> None:
        self.data = sanitize_html(self.data)


class CssField(TextAreaField):
    """ A textfield with css validation. """

    def post_validate(
        self,
        form: BaseForm,
        validation_stopped: bool
    ) -> None:
        if self.data:
            try:
                CSSStyleSheet().cssText = self.data
            except Exception as exception:
                raise ValidationError(str(exception)) from exception


class MarkupField(TextAreaField):
    """
    A textfield with markup with no sanitation.

    This field is inherently unsafe and should be avoided, use with care!
    """

    data: Markup | None

    def process_formdata(self, valuelist: list[RawFormValue]) -> None:
        if valuelist:
            assert isinstance(valuelist[0], str)
            self.data = Markup(valuelist[0])  # nosec: B704
        else:
            self.data = None

    def process_data(self, value: str | None) -> None:
        # NOTE: For regular data we do the escape, just to ensure
        #       that we use this field consistenly and don't pass
        #       in raw strings
        self.data = escape(value) if value is not None else None


class TagsField(StringField):
    """ A tags field for use in conjunction with this library:

    https://github.com/developit/tags-input

    """

    widget = TagsWidget()
    # mirrors the client-side sanitation of tags-input.js: keep alphanumerics
    # and latin-1 accented characters, everything else becomes whitespace
    _sanitize = re.compile(r'[^A-Za-z0-9À-ÿ]+')
    data: list[str]  # type:ignore[assignment]

    def _value(self) -> str:
        return ','.join(self.data) if self.data else ''

    def process_formdata(self, valuelist: list[RawFormValue]) -> None:
        if not valuelist:
            self.data = []
            return

        values_str = valuelist[0]
        if isinstance(values_str, str) and values_str != '':
            values = (
                self._sanitize.sub(' ', v).strip()
                for v in values_str.split(',')
            )
            self.data = [v for v in values if v]
        else:
            self.data = []

    def process_data(self, value: list[str] | None) -> None:
        self.data = list(value) if value else []


class DeliveryTimesField(StringField):
    """ Comma-separated HH:MM times rendered as a plain text field.

    Stores its data as ``list[str]``; the HH:MM validation is done by the
    form. Unlike a tags field it does not sanitize input, so ``:`` survives.
    """

    data: list[str]  # type:ignore[assignment]

    def _value(self) -> str:
        return ', '.join(self.data) if self.data else ''

    def process_formdata(self, valuelist: list[RawFormValue]) -> None:
        if valuelist and isinstance(valuelist[0], str) and valuelist[0]:
            self.data = [
                v.strip() for v in valuelist[0].split(',') if v.strip()
            ]
        else:
            self.data = []

    def process_data(self, value: list[str] | None) -> None:
        self.data = list(value) if value else []


class IconField(StringField):
    """ Selects an icon out of a number of icons. """

    widget = IconWidget()


class PhoneNumberField(TelField):
    """ A string field with support for phone numbers. """

    # maps the human-readable number types to phonenumbers.PhoneNumberType
    number_types = {
        'mobile': phonenumbers.PhoneNumberType.MOBILE,
        'fixed_line': phonenumbers.PhoneNumberType.FIXED_LINE,
    }

    def __init__(
        self,
        *args: Any,
        country: str = 'CH',
        number_type: str | None = None,
        **kwargs: Any
    ):

        self.country = country
        super().__init__(*args, **kwargs)

        allowed_types = {None, *self.number_types}
        assert number_type in allowed_types, (
            'Invalid number type: {}. Allowed are: {}'.format(
                number_type, sorted(allowed_types, key=str)
            )
        )

        # add a ValidPhoneNumber validator, unless one was passed in
        if not any(isinstance(v, ValidPhoneNumber) for v in self.validators):
            if not isinstance(self.validators, list):
                self.validators = list(self.validators)

            self.validators.append(
                ValidPhoneNumber(
                    self.country,
                    number_type=(
                        self.number_types[number_type]
                        if number_type else None
                    ),
                )
            )

    @property
    def formatted_data(self) -> str | None:
        try:
            return phonenumbers.format_number(
                phonenumbers.parse(self.data or '', self.country),
                phonenumbers.PhoneNumberFormat.E164
            )
        except Exception:
            return self.data


class _TreeSelectMixin(_TreeSelectMixinBase):

    widget: TreeSelectWidget

    def __init__(
        self,
        label: str | None = None,
        validators: Validators[FormT, Self] | None = None,
        coerce: Callable[[Any], Any] = str,
        choices: TreeSelectNodes[Self] | None = None,
        validate_choice: bool = True,
        *,
        filters: Sequence[Filter] = (),
        description: str = '',
        id: str | None = None,
        default: object | None = None,
        invalid_value_message: str | None = None,
        widget: Widget[Self] | None = None,
        option_widget: Widget[SelectField._Option] | None = None,
        render_kw: dict[str, Any] | None = None,
        name: str | None = None,
        datalist: DataList | str | None = None,
        _form: BaseForm | None = None,
        _prefix: str = '',
        _translations: _SupportsGettextAndNgettext | None = None,
        _meta: DefaultMeta | None = None,
        # onegov specific kwargs that get popped off
        fieldset: str | None = None,
        depends_on: Sequence[Any] | None = None,
        pricing: PricingRules | None = None,
        discount: dict[str, float] | None = None,
    ) -> None:

        if choices is not None:
            choices_callback = self._generate_choices_callback(choices)
        else:
            choices_callback = None

        super().__init__(
            label=label,
            validators=validators,
            coerce=coerce,
            choices=choices_callback,
            validate_choice=validate_choice,
            filters=filters,
            description=description,
            id=id,
            default=default,
            invalid_value_message=invalid_value_message,
            widget=widget,
            option_widget=option_widget,
            render_kw=render_kw,
            name=name,
            datalist=datalist,
            _form=_form,
            _prefix=_prefix,
            _translations=_translations,
            _meta=_meta,
        )

    def _generate_choices_callback(
        self,
        choices: TreeSelectNodes[Self]
    ) -> SelectChoicesCallback[Self]:
        def choices_callback(
            form: object,
            field: Self
        ) -> list[SelectChoice]:
            c = choices(form, field) if callable(choices) else choices
            if not self.render_kw:
                self.render_kw = {}
            self.render_kw['data-choices'] = json.dumps(c)
            return list(self.flatten_choices(c))
        return choices_callback

    def flatten_choices(
        self,
        choices: Iterable[TreeSelectNode],
        _root: bool = True
    ) -> Iterator[SelectChoice]:
        if _root and not self.widget.multiple:
            # yield an empty fallback choice
            yield SelectChoice('')
        for choice in choices:
            if not choice.get('disabled', False):
                if choice.get('isGroupSelectable', True):
                    yield SelectChoice(choice['value'], choice['name'])
                elif self.widget.multiple and self.render_kw is not None:
                    # NOTE: Make sure we don't summarize values
                    self.render_kw['data-grouped'] = 'false'
            yield from self.flatten_choices(choice['children'], _root=False)

    def set_choices(self, choices: Iterable[TreeSelectNode]) -> None:
        if not self.render_kw:
            self.render_kw = {}

        self.render_kw['data-choices'] = json.dumps(choices)
        self.choices = list(self.flatten_choices(choices))


class TreeSelectField(_TreeSelectMixin, SelectField):
    """ A select field with treeselectjs support. """

    widget = TreeSelectWidget()


class TreeSelectMultipleField(_TreeSelectMixin, SelectMultipleField):
    """ A select field with treeselectjs support. """

    widget = TreeSelectWidget(multiple=True)


class ChosenSelectField(SelectField):
    """ A select field with chosen.js support. """

    widget = ChosenSelectWidget()


class ChosenSelectMultipleField(SelectMultipleField):
    """ A multiple select field with chosen.js support. """

    widget = ChosenSelectWidget(multiple=True)


class ChosenSelectMultipleEmailField(SelectMultipleField):

    widget = ChosenSelectWidget(multiple=True)

    def pre_validate(self, form: BaseForm) -> None:
        super().pre_validate(form)
        if not self.data:
            return
        for email in self.data:
            try:
                validate_email(email)
            except EmailNotValidError as e:
                raise ValidationError(_('Not a valid email')) from e


class PreviewField(Field):

    fields: Sequence[str]
    events: Sequence[str]
    url: Callable[[DefaultMeta], str | None] | str | None
    display: str

    widget = PreviewWidget()

    def __init__(
        self,
        *args: Any,
        fields: Sequence[str] = (),
        url: Callable[[DefaultMeta], str | None] | str | None = None,
        events: Sequence[str] = (),
        display: str = 'inline',
        **kwargs: Any
    ):
        self.fields = fields
        self.url = url
        self.events = events
        self.display = display

        super().__init__(*args, **kwargs)

    def populate_obj(self, obj: object, name: str) -> None:
        pass


class PanelField(Field):
    """ Shows a panel as part of the form (no input, no label). """

    widget = PanelWidget()

    def __init__(
        self,
        *args: Any,
        text: str,
        kind: str,
        hide_label: bool = True,
        **kwargs: Any
    ):
        self.text = text
        self.kind = kind
        self.hide_label = hide_label
        super().__init__(*args, **kwargs)

    def populate_obj(self, obj: object, name: str) -> None:
        pass


class URLPanelField(PanelField):

    widget = LinkPanelWidget()


class DateTimeLocalField(DateTimeLocalFieldBase):
    """ A custom implementation of the DateTimeLocalField to fix issues with
    the format and the datetimepicker plugin.

    """

    def __init__(
        self,
        label: str | None = None,
        validators: Validators[FormT, Self] | None = None,
        format: str = '%Y-%m-%dT%H:%M',
        **kwargs: Any
    ):
        super().__init__(
            label=label,
            validators=validators,
            format=format,
            **kwargs
        )

    def process_formdata(self, valuelist: list[RawFormValue]) -> None:
        if valuelist:
            date_str = 'T'.join(valuelist).replace(' ', 'T')  # type:ignore
            valuelist = [date_str[:16]]
        super().process_formdata(valuelist)


class TimezoneDateTimeField(DateTimeLocalField):
    """ A datetime field data returns the date with the given timezone
    and expects dateime values with a timezone.

    Used together with :class:`onegov.core.orm.types.UTCDateTime`.

    """

    data: datetime | None

    def __init__(self, *args: Any, timezone: str, **kwargs: Any):
        self.timezone = timezone
        super().__init__(*args, **kwargs)

    def process_data(self, value: datetime | None) -> None:
        if value:
            value = sedate.to_timezone(value, self.timezone)
            # FIXME: This statement has no effect. replace() returns a new
            # datetime.
            value.replace(tzinfo=None)

        super().process_data(value)

    def process_formdata(self, valuelist: list[RawFormValue]) -> None:
        super().process_formdata(valuelist)

        if self.data:
            self.data = sedate.replace_timezone(self.data, self.timezone)


class HoneyPotField(StringField):
    """ A field to identify bots.

    A honey pot field is hidden using CSS and therefore not visible for users
    but bots (probably). We therefore expect this field to be empty at any
    time and throw an error if provided as well as adding a log message to
    optionally ban the IP.

    To add honey pot fields to your (public) forms, give it a reasonable name,
    but not one that might be autofilled by browsers, e.g.:

        delay = HoneyPotField()

    """

    widget = HoneyPotWidget()

    def __init__(self, *args: Any, **kwargs: Any):
        kwargs['label'] = ''
        kwargs['validators'] = ''
        kwargs['description'] = ''
        kwargs['default'] = ''
        super().__init__(*args, **kwargs)
        self.type = 'LazyWolvesField'

    def post_validate(
        self,
        form: Form,  # type:ignore[override]
        validation_stopped: bool
    ) -> None:
        if self.data:
            log.info(f'Honeypot used by {form.request.client_addr}')
            raise ValidationError('Invalid value')


class ColorField(StringField):
    """ A string field that renders a html5 color picker and coerces
    to a normalized six digit hex string.

    It will result in a process_error for invalid colors.
    """

    widget = ColorInput()

    def coerce(self, value: object) -> str | None:
        if not isinstance(value, str) or value == '':
            return None

        try:
            if not value.startswith('#'):
                value = name_to_hex(value)
            return normalize_hex(value)
        except ValueError:
            msg = _('Not a valid color.')
            raise ValueError(self.gettext(msg)) from None

    def process_data(self, value: object) -> None:
        self.data = self.coerce(value)

    def process_formdata(self, valuelist: list[RawFormValue]) -> None:
        if not valuelist:
            self.data = None
            return

        self.data = self.coerce(valuelist[0])


class TypeAheadField(StringField):
    """ A string field with typeahead.

    Requires an url with the placeholder `%QUERY` for the search term.

    """

    url: Callable[[DefaultMeta], str | None] | str | None

    widget = TypeAheadInput()

    def __init__(
        self,
        *args: Any,
        url: Callable[[DefaultMeta], str | None] | str | None = None,
        **kwargs: Any
    ):
        self.url = url

        super().__init__(*args, **kwargs)


class MapboxPlaceDetail(Enum):
    """Determines the level of geographical precision of autofill. """

    # Line levels (specific parts of the street address)
    STREET_NUMBER = 'address-line1'  # Street number and name
    APPARTMENT_OR_FLOOR = 'address-line2'  # Apartment, suite, floor, etc.

    # Administrative levels (geographic areas)
    # Use this to match canton in CH:
    LEAST_SPECIFIC = 'address-level1'

    # Use this to match place municipality
    MORE_SPECIFIC = 'address-level2'

    # The most specific area, not commonly used.
    MOST_SPECIFIC = 'address-level3'


class PlaceAutocompleteField(StringField):
    """Provides address completion for places (via mapbox_address_autofill.js).
    """

    widget = TextInput()

    def __init__(self,
                 autocomplete_attribute: MapboxPlaceDetail | None = None,
                 *args: Any,
                 **kwargs: Any):

        form = kwargs.get('_form')
        if form is not None:
            form.meta.request.include('mapbox_address_autofill')
        if 'render_kw' not in kwargs:
            kwargs['render_kw'] = {}

        effective_autocomplete_attribute = (
            autocomplete_attribute or MapboxPlaceDetail.MORE_SPECIFIC
        )
        kwargs['render_kw']['autocomplete'] = (
                effective_autocomplete_attribute.value
        )
        super().__init__(*args, **kwargs)


class FormcodeField(TextAreaField):

    data: ParsedForm | None  # type: ignore[assignment]
    default: ParsedForm | Callable[[], ParsedForm] | None  # type: ignore[assignment]

    def __init__(
        self,
        label: str | None = None,
        validators: Validators[FormT, Self] | None = None,
        filters: Sequence[Filter] = (),
        description: str = '',
        id: str | None = None,
        default: ParsedForm | Callable[[], ParsedForm] | None = None,
        invalid_value_message: str | None = None,
        widget: Widget[Self] | None = None,
        render_kw: dict[str, Any] | None = None,
        name: str | None = None,
        datalist: DataList | str | None = None,
        reserved_fields: Collection[str] | None = None,
        require_email_field: bool = True,
        require_title_fields: bool = False,
        validate_prices: bool = True,
        _form: BaseForm | None = None,
        _prefix: str = '',
        _translations: _SupportsGettextAndNgettext | None = None,
        _meta: DefaultMeta | None = None,
        # onegov specific kwargs that get popped off
        *,
        fieldset: str | None = None,
        depends_on: Sequence[Any] | None = None,
        pricing: PricingRules | None = None,
    ):

        if render_kw is None:
            render_kw = {}

        render_kw.setdefault('data-editor', 'form')
        render_kw.setdefault('rows', 32)

        super().__init__(
            label=label,
            validators=validators,
            filters=filters,
            description=description,
            id=id,
            default=default,  # type: ignore[arg-type]
            invalid_value_message=invalid_value_message,
            widget=widget,
            render_kw=render_kw,
            name=name,
            datalist=datalist,
            _form=_form,
            _prefix=_prefix,
            _translations=_translations,
            _meta=_meta,
        )
        self.reserved_fields = reserved_fields or set()
        self.require_email_field = require_email_field
        self.require_title_fields = require_title_fields
        self.validate_prices = validate_prices

    def _value(self) -> str:
        # NOTE: Make sure to always show what the user submitted
        if self.raw_data:
            return self.raw_data[0]
        return '' if self.data is None else self.data.safe_formcode

    def process_formdata(self, valuelist: list[RawFormValue]) -> None:
        if not valuelist or not valuelist[0]:
            self.data = None
            return

        if not isinstance(valuelist[0], str):
            raise TypeError

        # FIXME: circular import
        from onegov.form.parser import ParsedForm
        try:
            self.data = ParsedForm.from_formcode(
                valuelist[0],
                enable_edit_checks=True
            )
        except FormParsingError as exc:
            if hasattr(exc, 'line'):
                self.render_kw['data-highlight-line'] = str(exc.line)
            raise ValueError(exc.field_message(self)) from exc
        # FIXME: Where is this coming from? We should prevent it
        #        at the source and ensure we raise a FormParsingError
        #        instead
        except AttributeError as exc:
            raise ValueError(
                self.gettext('The form could not be parsed.')
            ) from exc

    def pre_validate(self, form: BaseForm) -> None:
        if self.data is None:
            return

        parsed_form = self.data.form_class()()

        if (
            self.require_email_field
            and not parsed_form.has_required_email_field
        ):
            raise ValidationError(self.gettext(
                "Define at least one required e-mail field ('E-Mail * = @@@')"
            ))

        if self.require_title_fields and not parsed_form.title_fields:
            raise ValidationError(self.gettext(
                'Define at least one required field'
            ))

        if self.reserved_fields:
            for formfield_id, formfield in parsed_form._fields.items():
                if formfield_id in self.reserved_fields:
                    raise ValidationError(
                        self.gettext(
                            "'{label}' is a reserved name. "
                            "Please use a different name."
                        ).format(label=formfield.label.text)
                    )

        if self.validate_prices and 'payment_method' in form:
            for formfield in parsed_form:
                if not hasattr(formfield, 'pricing'):
                    continue

                if not formfield.pricing.has_payment_rule:
                    continue

                # NOTE: If we end up allowing 'manual' in addition to
                #       'free' we should also check if the application
                #       has a payment_provider set.
                if form['payment_method'].data != 'free':
                    # add the error message to both affected fields
                    error = self.gettext(
                        "The field '{label}' contains a price that requires a "
                        "credit card payment. This is only allowed if credit "
                        "card payments are optional."
                    ).format(label=formfield.label.text)
                    # if the payment_method field is below the form
                    # definition field, then validate will not have
                    # been run yet and we can only add process_errors
                    errors = form['payment_method'].errors
                    if not isinstance(errors, list):
                        errors = form['payment_method'].process_errors
                        assert isinstance(errors, list)

                    errors.append(error)
                    raise ValidationError(error)

        if self.validate_prices and 'minimum_price_total' in form:
            has_pricing = 'currency' in form and form['currency'].data or any(
                hasattr(formfield, 'pricing')
                for formfield in parsed_form._fields.values()
            )

            if form['minimum_price_total'].data and not has_pricing:
                # add the error message to all affected fields
                error = self.gettext(
                    'A minimum price total can only be set if at least one '
                    'priced field is defined.'
                )
                # if the minimum_price_total field is below the form
                # definition field, then validate will not have
                # been run yet and we can only add process_errors
                errors = form['minimum_price_total'].errors
                if not isinstance(errors, list):
                    errors = form['minimum_price_total'].process_errors
                    assert isinstance(errors, list)

                errors.append(error)
                raise ValidationError(error)


class FieldTable[FieldT: Field](Field):

    widget = TableFieldWidget()

    entries: list[list[FieldT]]

    def __init__(
        self,
        unbound_field: FieldT | UnboundField[FieldT],
        column_labels: Sequence[str],
        row_labels: Sequence[str],
        label: str | None = None,
        validators: Validators[FormT, Self] | None = None,
        *,
        separator: str = '-',
        description: str = '',
        id: str | None = None,
        invalid_value_message: str | None = None,
        widget: Widget[Self] | None = None,
        cell_widget: Widget[FieldT] | None = None,
        render_kw: dict[str, Any] | None = None,
        name: str | None = None,
        datalist: DataList | str | None = None,
        _form: BaseForm | None = None,
        _prefix: str = '',
        _translations: _SupportsGettextAndNgettext | None = None,
        _meta: DefaultMeta | None = None,
        # onegov specific kwargs that get popped off
        fieldset: str | None = None,
        depends_on: Sequence[Any] | None = None,
        pricing: PricingRules | None = None,
        discount: dict[str, float] | None = None,
    ) -> None:

        assert isinstance(
            unbound_field, UnboundField
        ), 'Field must be unbound, not a field class'
        self.unbound_field = unbound_field
        self.column_labels = column_labels
        self.row_labels = row_labels
        self._separator = separator

        super().__init__(
            label=label,
            validators=validators,
            description=description,
            id=id,
            invalid_value_message=invalid_value_message,
            widget=widget,
            render_kw=render_kw,
            name=name,
            datalist=datalist,
            _form=_form,
            _prefix=_prefix,
            _translations=_translations,
            _meta=_meta,
        )

    @property
    def data(self) -> list[list[Any]]:
        return [
            [field.data for field in row_entries]
            for row_entries in self.entries
        ]

    @data.setter
    def data(self, value: list[list[Any]] | None) -> None:
        if value is None:
            value = []

        for row, row_entries in enumerate(self.entries):
            for col, field in enumerate(row_entries):
                try:
                    field.data = value[row][col]
                except IndexError:
                    if callable(field.default):
                        field.data = field.default()
                    else:
                        field.data = field.default

    def process(
        self,
        formdata: _MultiDictLikeWithGetlist | None,
        data: object = unset_value,
        extra_filters: Sequence[Filter] | None = None
    ) -> None:

        sep = self._separator
        self.entries = [
            [
                self.unbound_field.bind(
                    form=None,  # type: ignore[arg-type]
                    name=f'{self.short_name}{sep}{row}{sep}{col}',
                    id=f'{self.id}{sep}{row}{sep}{col}',
                    _meta=self.meta,
                    translations=getattr(self, '_translations', None),
                )
                for col in range(len(self.column_labels))
            ]
            for row in range(len(self.row_labels))
        ]
        if data is unset_value or data is None:
            data = [
                [
                    field.default()
                    if callable(field.default)
                    else field.default
                    for field in row
                ]
                for row in self.entries
            ]

        self.object_data = data

        for row, row_entries in enumerate(self.entries):
            for col, field in enumerate(row_entries):
                # HACK: Kind of a hack but we copy the flags from the
                #       first field
                if not row and not col:
                    self.flags = field.flags
                try:
                    field_data = data[row][col]  # type: ignore[index]
                except IndexError:
                    field_data = unset_value
                field.process(formdata, field_data)

    def validate[_FormT: BaseForm](  # ruff:ignore[private-type-parameter]
        self,
        form: BaseForm,
        extra_validators: Validators[_FormT, Self] = ()  # type: ignore[type-var]
    ) -> bool:
        self.errors = []
        for row_entries in self.entries:
            for field in row_entries:
                field.validate(form)
                for error in field.errors:
                    if error not in self.errors:
                        self.errors.append(error)

        self._run_validation_chain(  # type: ignore[attr-defined]
            form,
            chain(self.validators, extra_validators)
        )

        return len(self.errors) == 0
