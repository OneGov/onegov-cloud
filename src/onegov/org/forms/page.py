from fnmatch import fnmatch
from functools import cached_property
from urllib.parse import urlparse

from onegov.form import Form
from onegov.form.fields import ChosenSelectField
from onegov.form.fields import MultiCheckboxField
from onegov.form.fields import TagsField
from onegov.form.fields import URLField
from onegov.org import _
from onegov.org.forms.fields import HtmlField
from onegov.form.fields import PanelField
from onegov.org.forms.generic import ChangeAdjacencyListUrlForm
from onegov.page.collection import PageCollection
from wtforms.fields import BooleanField
from wtforms.fields import SelectChoice
from wtforms.fields import StringField
from wtforms.fields import TextAreaField
from wtforms.validators import InputRequired
from wtforms.validators import URL
from wtforms.validators import ValidationError


from typing import TYPE_CHECKING
if TYPE_CHECKING:
    from collections.abc import Iterable, Iterator
    from onegov.org.models import NewsCollection
    from onegov.org.request import OrgRequest
    from onegov.page import Page


class PageBaseForm(Form):
    """ Defines the base form for all pages. """
    title = StringField(
        label=_('Title'),
        validators=[InputRequired()],
        render_kw={'autofocus': ''}
    )


class LinkForm(PageBaseForm):
    """ Defines the form for pages with the 'link' trait. """
    url = URLField(
        label=_('URL'),
        default_scheme=None,
        validators=[InputRequired(), URL(require_tld=False)],
        render_kw={'class_': 'image-url file-url internal-url'}
    )

    page_image = StringField(
        label=_('Image'),
        render_kw={'class_': 'image-url'},
        description=_(
            'Will be used as image in the page overview on the parent page')
    )


class PageForm(PageBaseForm):
    """ Defines the form for pages with the 'page' trait. """

    lead = TextAreaField(
        label=_('Lead'),
        description=_('Describes what this page is about'),
        render_kw={'rows': 4})

    text = HtmlField(
        label=_('Text'))

    keywords = TagsField(
        label=_('Keywords'),
        description=_(
            'Additional search terms and synonyms for this page. '
            'Helps visitors find this page even if they use different words.'
        )
    )

    lead_when_child = BooleanField(
        label=_('Show the lead if accessing the parent page'),
    )

    def on_request(self) -> None:
        self.request.include('tags-input')


class IframeForm(PageBaseForm):
    """ Defines the form for pages with the 'iframe' trait. """

    lead = TextAreaField(
        label=_('Lead'),
        description=_('Describes what this page is about'),
        render_kw={'rows': 4})

    allowed_domains: list[str] = []

    domain_hint = PanelField(
        text=_('There are currently no allowed domains for iFrames. To enable '
               'domains for iFrames, please contact info@seantis.ch.'),
        kind='callout alert-warning',
        fieldset=_('URL')
    )

    url = URLField(
        label=_('URL'),
        default_scheme=None,
        validators=[InputRequired(), URL(require_tld=False)],
        fieldset=_('URL')
    )

    height = StringField(
        label=_('Height'),
        description=_('The height of the iFrame in pixels. '
                      'If not set, the iFrame will have a standard height of '
                      '800px.'),
        render_kw={'placeholder': 'auto'},
        fieldset=_('Display')
    )

    as_card = BooleanField(
        label=_('Display as card'),
        description=_('Display the iFrame as a card with a border'),
        fieldset=_('Display')
    )

    def on_request(self) -> None:
        self.allowed_domains = (
            self.request.app.allowed_iframe_domains)  # type: ignore

        for domain in getattr(
            self.request.app.settings.content_security_policy.default,
                'child_src', set()):
            self.allowed_domains.append(domain) if domain != "'self'" else None
        if self.allowed_domains:
            # keep displayed domain order stable
            self.allowed_domains.sort()

            self.domain_hint.text = (
                self.request.translate(
                    _('The following domains are allowed for iFrames:')
                ) + '\n - '
                + '\n - '.join(self.allowed_domains)
                + '\n\n'
                + self.request.translate(
                    _('To allow more domains for iFrames, please contact '
                      'info@seantis.ch.'))
            )

    def validate_url(self, field: URLField) -> None:
        """ Validates the URL against the iFrame allow-list.

        This implements only a subset of CSP source matching: the scheme
        (an ``http`` source also allows ``https``, an empty scheme allows
        any) and the host (with wildcard support, e.g. ``*.vimeo.com``).
        Ports and paths on the allow-list entries are not honoured.
        """

        if not field.data:
            return

        url = urlparse(field.data)
        if url.hostname is None:
            raise ValidationError(
                _('The domain of the URL is not allowed for iFrames.')
            )

        for allowed in self.allowed_domains:
            allowed_url = urlparse(allowed)
            if allowed_url.hostname is None:
                continue
            scheme_matches = (
                not allowed_url.scheme
                or url.scheme == allowed_url.scheme
                # an http source also allows the https upgrade
                or (allowed_url.scheme == 'http' and url.scheme == 'https')
            )
            # CSP child_src entries may use a wildcard host (*.vimeo.com)
            if scheme_matches and fnmatch(url.hostname, allowed_url.hostname):
                return
        raise ValidationError(
            _('The domain of the URL is not allowed for iFrames.')
        )


class PageUrlForm(ChangeAdjacencyListUrlForm):

    def get_model(self) -> Page:
        return self.model.page


def parent_choices(
    form: MovePageForm,
    field: ChosenSelectField
) -> list[SelectChoice]:
    pages = PageCollection(form.request.session)
    choices = list(form.iterate_page_tree(pages.roots))
    choices.insert(0, SelectChoice('0', form.request.translate(_('- Root -'))))
    return choices


class MovePageForm(Form):
    """ Form to move a page including its subpages. """

    # FIXME: We should switch to a TreeSelectField and pre-disable
    #        the choices which aren't allowed, then we also don't
    #        need to add a separate validation function for it.
    #        See ResourceBaseForm for an multi-select example of
    #        the same thing.
    parent_id = ChosenSelectField(
        label=_('Destination'),
        coerce=int,
        choices=parent_choices,
        validators=[
            InputRequired()
        ]
    )

    def iterate_page_tree(
        self,
        pages: Iterable[Page],
        indent: str = '',
    ) -> Iterator[SelectChoice]:
        """
        Iterates over the page tree and lists the elements with ident
        to show the page hierarchy in the choices list
        """
        from onegov.org.models import News

        for page in pages:
            if isinstance(page, News):
                continue  # prevent pages to be moved under a news page

            yield SelectChoice(str(page.id), f'{indent} {page.title}')

            yield from self.iterate_page_tree(
                page.children,
                indent=indent + ' -'
            )

    def validate_parent_id(self, field: ChosenSelectField) -> None:
        """
        As a new destination (parent page) every menu item is valid except
        yourself or a child of yourself.
        """
        if self.parent_id.data:
            new_parent_id = int(self.parent_id.data)

            # prevent selecting yourself as new parent
            if self.model.page_id == new_parent_id:
                raise ValidationError(_('Invalid destination selected'))

            # prevent selecting a child node
            if any(
                choice.value == str(new_parent_id)
                for choice in self.iterate_page_tree(self.model.page.children)
            ):
                raise ValidationError(_('Invalid destination selected'))

    def update_model(self, model: Page) -> None:
        session = self.request.session
        pages = PageCollection(session)

        new_parent_id = None
        new_parent = None
        if self.parent_id.data:
            new_parent_id = self.parent_id.data
            new_parent = pages.by_id(new_parent_id)

        model.name = pages.get_unique_child_name(model.title, new_parent)
        model.parent_id = new_parent_id


class NewsFilterForm(Form):

    model: NewsCollection
    request: OrgRequest

    filter_tags = MultiCheckboxField(
        label=_('Hashtags'),
        choices=lambda form, field: [
            SelectChoice(tag, f'#{tag}')
            for tag in form.model.all_tags
        ]
    )

    filter_years = MultiCheckboxField(
        label=_('Years'),
        choices=lambda form, field: [
            SelectChoice(str(year), str(year))
            for year in form.model.all_years
        ],
        coerce=int
    )

    @cached_property
    def requires_multi_expand(self) -> bool:
        return sum(1 for field in self if field.data) > 1

    def on_request(self) -> None:
        if not self.filter_tags.choices:
            self.delete_field('filter_tags')

        # only show years if there is more than one year
        if len(self.filter_years.choices) < 2:
            self.delete_field('filter_years')
