#: Describes the states which are visible to the given role (not taking
# ownership in account!)
VISIBLE_ACTIVITY_STATES = {
    'admin': (
        'preview',
        'proposed',
        'accepted',
        'archived'
    ),
    'editor': (
        'accepted',
    ),
    'member': (
        'accepted',
    ),
    'anonymous': (
        'accepted',
    )
}


#: Describes the states an owner editor can edit
OWNER_EDITABLE_STATES = ('preview', 'proposed')


#: Default donation amounts
DEFAULT_DONATION_AMOUNTS = (10, 30, 50)


#: Inactivity after which a user is reminded that the account will be deleted
INACTIVITY_YEARS = 2
INACTIVITY_DAYS = INACTIVITY_YEARS * 365

#: Grace period (in days) a user has to log in after the reminder before the
#: account is deleted
INACTIVITY_REMINDER_GRACE_DAYS = 30

#: Salt and maximum age (seconds) for the magic login link in the reminder
MAGIC_LINK_SALT = 'feriennet-magic-login'
MAGIC_LINK_MAX_AGE_S = INACTIVITY_REMINDER_GRACE_DAYS * 24 * 60 * 60

#: Key under which the reminder timestamp is stored in ``User.data``
INACTIVITY_REMINDER_KEY = 'inactivity_reminder_sent'
