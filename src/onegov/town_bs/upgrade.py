""" Contains upgrade tasks that are executed when the application is being
upgraded on the server. See :class:`onegov.core.upgrade.upgrade_task`.

"""
# pragma: exclude file
from __future__ import annotations

from onegov.core.upgrade import upgrade_task, UpgradeContext
from onegov.org.models import Organisation
from onegov.town_bs.app import TownBsApp
from onegov.town_bs.theme.town_bs_theme import INTER


@upgrade_task('Set Inter as body and header font for town_bs')
def set_inter_as_font_family(context: UpgradeContext) -> None:
    # upgrade tasks run for all applications, only touch town_bs
    if not isinstance(context.app, TownBsApp):
        return

    org = context.session.query(Organisation).first()
    if org is None:
        return

    # assign a new dict so the change is picked up by SQLAlchemy
    org.theme_options = {
        **(org.theme_options or {}),
        'body-font-family-ui': INTER,
        'header-font-family-ui': INTER,
    }
