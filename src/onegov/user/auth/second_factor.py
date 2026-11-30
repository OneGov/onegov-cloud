import morepath
import pyotp

from abc import ABCMeta, abstractmethod
from datetime import timedelta
from hashlib import sha256
from hmac import compare_digest
from markupsafe import escape
from onegov.core.utils import is_valid_yubikey
from onegov.user.collections import TANCollection
from onegov.user.i18n import _
from onegov.user.models import TAN
from sedate import utcnow


from typing import Any, ClassVar, Literal, Self, TYPE_CHECKING
if TYPE_CHECKING:
    from collections.abc import Collection, Mapping
    from morepath import App
    from onegov.core.request import CoreRequest
    from onegov.user import User
    from onegov.user.auth import Auth
    from typing import TypedDict
    from webob import Response

    class YubikeyConfig(TypedDict):
        yubikey_client_id: str | None
        yubikey_secret_key: str | None

    class MTANConfig(TypedDict):
        mtan_second_factor_enabled: bool
        mtan_automatic_setup: bool

    class TOTPConfig(TypedDict):
        totp_enabled: bool

    class EmailTANConfig(TypedDict):
        email_second_factor_roles: Collection[str]

    type AnySecondFactor = SingleStepSecondFactor | TwoStepSecondFactor


SECOND_FACTORS: dict[str, type[AnySecondFactor]] = {}


class SecondFactor(metaclass=ABCMeta):
    """ Base class and registry for secondary auth factors. """

    __slots__ = ()

    if TYPE_CHECKING:
        # forward declare for type checking, SecondFactor is
        # abstract so this attribute will always exist
        type: ClassVar[str]
        kind: ClassVar[Literal['single_step', 'two_step']]

    self_activation: bool = False

    def __init_subclass__(cls, type: str | None = None, **kwargs: Any):
        global SECOND_FACTORS
        if type is not None:
            assert issubclass(cls, (
                SingleStepSecondFactor,
                TwoStepSecondFactor
            ))
            assert type not in SECOND_FACTORS

            SECOND_FACTORS[type] = cls
            cls.type = type
        else:
            assert cls.kind in ('single_step', 'two_step')

        super().__init_subclass__(**kwargs)

    @classmethod
    @abstractmethod
    def configure(cls, **cfg: Any) -> Self | None:
        """ Initialises the auth factor using a dictionary that may or may
        not contain the configuration values necessary for the auth factor.

        If the configuration is invalid None will be returned, otherwise
        a new instance is created.

        All used configuration values should be popped, not just read.

        """

    @classmethod
    @abstractmethod
    def args_from_app(cls, app: App) -> Mapping[str, Any]:
        """ Copies the required configuration values from the app, returning
        a dictionary with all keys present. The values should be either the
        ones from the application or None.

        """

    def start_activation(
        self,
        request: CoreRequest,
        user: User,
        auth: Auth
    ) -> Response | None:
        """ Initiates the activation of the second factor. """
        return None

    def complete_activation(self, user: User, factor: Any) -> None:
        """ Completes the activation of the second factor. """
        assert factor
        user.second_factor = {'type': self.type, 'data': factor}


class SingleStepSecondFactor(SecondFactor):
    """ Base class for single step secondary auth factors.

    Second factors may be eagerly available like a TOTP, so we can
    ask for it in the initial login form, rather than in a second step.
    """

    kind: ClassVar[Literal['single_step']] = 'single_step'

    @abstractmethod
    def is_valid(
        self,
        request: CoreRequest,
        user: User,
        factor: str
    ) -> bool:
        """ Returns true if the given factor is valid for the given
        user-specific configuration. This is the value stored on the
        user in the `second_factor` column.

        """


class TwoStepSecondFactor(SecondFactor):
    """ Base class for two step secondary auth factors.

    Second factors may involve a challenge response step like sending
    a token to a mobile device.
    """

    kind: ClassVar[Literal['two_step']] = 'two_step'

    @abstractmethod
    def send_challenge(
        self,
        request: CoreRequest,
        user: User,
        auth: Auth
    ) -> Response:
        """ Sends the authentication challenge.

        The response will be checked in a second step using :meth:`is_valid`
        """


class YubikeyFactor(SingleStepSecondFactor, type='yubikey'):
    """ Implements a yubikey factor for the :class:`Auth` class. """

    __slots__ = ('yubikey_client_id', 'yubikey_secret_key')

    def __init__(
        self,
        yubikey_client_id: str,
        yubikey_secret_key: str
    ):
        self.yubikey_client_id = yubikey_client_id
        self.yubikey_secret_key = yubikey_secret_key

    @classmethod
    def configure(cls, **cfg: Any) -> Self | None:
        yubikey_client_id = cfg.pop('yubikey_client_id', None)
        yubikey_secret_key = cfg.pop('yubikey_secret_key', None)
        if not yubikey_client_id or not yubikey_secret_key:
            return None

        return cls(yubikey_client_id, yubikey_secret_key)

    @classmethod
    def args_from_app(cls, app: App) -> YubikeyConfig:
        return {
            'yubikey_client_id': getattr(app, 'yubikey_client_id', None),
            'yubikey_secret_key': getattr(app, 'yubikey_secret_key', None)
        }

    def is_valid(
        self,
        request: CoreRequest,
        user: User,
        factor: str
    ) -> bool:

        if not user.second_factor:
            return False

        return is_valid_yubikey(
            client_id=self.yubikey_client_id,
            secret_key=self.yubikey_secret_key,
            expected_yubikey_id=user.second_factor['data'],
            yubikey=factor
        )


class MTANFactor(TwoStepSecondFactor, type='mtan'):
    """ Implements a mTAN factor for the :class:`Auth` class. """

    __slots__ = ('self_activation', 'expires_after')

    def __init__(self, mtan_automatic_setup: bool) -> None:
        self.self_activation = mtan_automatic_setup
        # TODO: Do we want to make this configurable? For now we want
        #       this to be slightly shorter than the default validity
        #       period of one hour, since the second factor is a little
        #       bit more sensitive.
        self.mtan_expires_after = timedelta(minutes=15)

    @classmethod
    def configure(cls, **cfg: Any) -> Self | None:
        if not cfg.pop('mtan_second_factor_enabled', False):
            return None

        return cls(cfg.pop('mtan_automatic_setup', False))

    @classmethod
    def args_from_app(cls, app: App) -> MTANConfig:
        # if we can't deliver SMS we can't do mTAN authentication
        if not getattr(app, 'can_deliver_sms', False):
            enabled = False
        else:
            enabled = getattr(app, 'mtan_second_factor_enabled', False)

        return {
            'mtan_second_factor_enabled': enabled,
            'mtan_automatic_setup': getattr(app, 'mtan_automatic_setup', False)
        }

    def tans(self, request: CoreRequest) -> TANCollection:
        return TANCollection(
            request.session,
            scope='mtan_second_factor',
            expires_after=self.mtan_expires_after
        )

    def start_activation(
        self,
        request: CoreRequest,
        user: User,
        auth: Auth
    ) -> Response | None:
        if not self.self_activation:
            return None

        request.browser_session['mtan_setup_username'] = user.username
        activation_url = request.link(auth, name='mtan-setup')
        return morepath.redirect(activation_url)

    def send_challenge(
        self,
        request: CoreRequest,
        user: User,
        auth: Auth,
        mobile_number: str | None = None
    ) -> Response:

        if mobile_number is None:
            assert user.second_factor
            mobile_number = user.second_factor['data']
            assert mobile_number is not None

        tans = self.tans(request)
        obj = tans.add(
            client=request.client_addr or 'unknown',
            username=user.username,
            mobile_number=mobile_number
        )
        authenticate_url = request.link(auth, name='mtan')

        app = request.app
        # FIXME: we should define the title on app, so each app can
        #        define how it's defined
        assert hasattr(app, 'org')
        app.send_sms(mobile_number, request.translate(_(
            '${mtan} - mTAN for ${organisation}.',
            mapping={
                'organisation': app.org.title,
                'mtan': obj.tan,
            }
        )))
        request.info(_(
            'We sent an mTAN to the number linked with this account. '
            'Please enter it below.'
        ))
        return morepath.redirect(authenticate_url)

    def is_valid(
        self,
        request: CoreRequest,
        username: str,
        mobile_number: str,
        factor: str
    ) -> bool:

        tans = self.tans(request)
        tan = tans.by_tan(factor)
        if (
            tan is not None
            and tan.meta.get('mobile_number') == mobile_number
            and tan.meta.get('username') == username
        ):
            # expire the TAN we just used
            tan.expire()
            # expire any other TANs issued to the same user
            for tan in tans.query().filter(TAN.meta['username'] == username):
                tan.expire()
            return True
        return False


class TOTPFactor(TwoStepSecondFactor, type='totp'):
    """ Implements a TOTP factor for the :class:`Auth` class. """

    @classmethod
    def configure(cls, **cfg: Any) -> Self | None:
        if not cfg.pop('totp_enabled', False):
            return None

        return cls()

    @classmethod
    def args_from_app(cls, app: App) -> TOTPConfig:
        return {
            'totp_enabled': getattr(app, 'totp_enabled', False)
        }

    def send_challenge(
        self,
        request: CoreRequest,
        user: User,
        auth: Auth,
        mobile_number: str | None = None
    ) -> Response:

        return morepath.redirect(request.link(auth, name='totp'))

    def is_valid(
        self,
        request: CoreRequest,
        user: User,
        factor: str
    ) -> bool:

        if not user.second_factor:
            return False

        assert user.second_factor['type'] == 'totp'
        totp = pyotp.TOTP(user.second_factor['data'])
        return totp.verify(factor)


class EmailTANFactor(TwoStepSecondFactor, type='email'):
    """ Implements an e-mail TAN factor for the :class:`Auth` class.

    Unlike the other factors this one is not configured per user, it is
    enforced for every user with one of the configured roles who has no
    other second factor set up. The TAN is sent to the username, which is
    the e-mail address of the user.

    After a successful verification the browser is remembered for
    :attr:`trusted_device_duration`, during which no further TANs are
    requested for this user.

    """

    __slots__ = ('roles', 'tan_expires_after', 'trusted_device_duration')

    cookie_name = 'trusted_device'
    cookie_salt = 'email-second-factor-trusted-device'

    def __init__(self, roles: Collection[str]) -> None:
        self.roles = frozenset(roles)
        self.tan_expires_after = timedelta(minutes=15)
        self.trusted_device_duration = timedelta(days=30)

    @classmethod
    def configure(cls, **cfg: Any) -> Self | None:
        roles = cfg.pop('email_second_factor_roles', None)
        if not roles:
            return None

        return cls(roles)

    @classmethod
    def args_from_app(cls, app: App) -> EmailTANConfig:
        return {
            'email_second_factor_roles': getattr(
                app, 'email_second_factor_roles', ()
            )
        }

    def is_required_for(self, user: User) -> bool:
        return user.role in self.roles

    def tans(self, request: CoreRequest) -> TANCollection:
        return TANCollection(
            request.session,
            scope='email_second_factor',
            expires_after=self.tan_expires_after
        )

    def send_challenge(
        self,
        request: CoreRequest,
        user: User,
        auth: Auth
    ) -> Response:

        tans = self.tans(request)
        obj = tans.add(
            client=request.client_addr or 'unknown',
            username=user.username
        )

        app = request.app
        # FIXME: we should define the title on app, so each app can
        #        define how it's defined
        assert hasattr(app, 'org')
        organisation = app.org.title
        subject = request.translate(_(
            'Login code for ${organisation}',
            mapping={'organisation': organisation}
        ))
        text = request.translate(_(
            'Your login code is: ${tan}',
            mapping={'tan': obj.tan}
        ))
        hint = request.translate(_(
            'The code is valid for 15 minutes. If you did not try to '
            'log in, please change your password immediately.'
        ))
        app.send_transactional_email(
            receivers=(user.username, ),
            subject=subject,
            plaintext=f'{text}\n\n{hint}',
            content=f'<p>{escape(text)}</p><p>{escape(hint)}</p>'
        )
        request.info(_(
            'We sent a login code to the e-mail address of this account. '
            'Please enter it below.'
        ))
        return morepath.redirect(request.link(auth, name='email-tan'))

    def is_valid(
        self,
        request: CoreRequest,
        user: User,
        factor: str
    ) -> bool:

        tans = self.tans(request)
        tan = tans.by_tan(factor)
        if tan is not None and tan.meta.get('username') == user.username:
            # expire the TAN we just used
            tan.expire()
            # expire any other TANs issued to the same user
            for tan in tans.query().filter(
                TAN.meta['username'].astext == user.username
            ):
                tan.expire()
            return True
        return False

    def password_fingerprint(self, user: User) -> str:
        """ Changing the password invalidates all trusted devices. """
        return sha256(user.password_hash.encode('utf-8')).hexdigest()[:16]

    def remember_device(
        self,
        request: CoreRequest,
        response: Response,
        user: User
    ) -> None:
        """ Marks the current browser as trusted for the given user. """

        expires = int((utcnow() + self.trusted_device_duration).timestamp())
        value = request.app.sign(
            f'{user.id.hex}:{self.password_fingerprint(user)}:{expires}',
            salt=self.cookie_salt
        )
        response.set_cookie(
            self.cookie_name,
            value,
            max_age=int(self.trusted_device_duration.total_seconds()),
            secure=request.app.identity_secure,
            httponly=True,
            samesite=request.app.same_site_cookie_policy  # type:ignore
        )

    def is_trusted_device(self, request: CoreRequest, user: User) -> bool:
        """ Returns True if the current browser has been marked as trusted
        for the given user within the last 30 days.

        """
        signed = request.cookies.get(self.cookie_name)
        if not signed:
            return False

        value = request.app.unsign(signed, salt=self.cookie_salt)
        if not value:
            return False

        try:
            user_id, fingerprint, expires = value.split(':')
            expired = int(expires) < utcnow().timestamp()
        except ValueError:
            return False

        return (
            not expired
            and compare_digest(user_id, user.id.hex)
            and compare_digest(fingerprint, self.password_fingerprint(user))
        )
