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

# tickets are archived two years after they were closed and deleted one
# year later, the values are days as offered in the data retention settings
DEFAULT_TICKET_RETENTION = {
    'auto_archive_timespan': 712,
    'auto_delete_timespan': 365,
}
