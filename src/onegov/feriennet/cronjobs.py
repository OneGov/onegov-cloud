from onegov.feriennet import FeriennetApp
from onegov.feriennet.data_retention import apply_data_retention


from typing import TYPE_CHECKING
if TYPE_CHECKING:
    from onegov.feriennet.request import FeriennetRequest


@FeriennetApp.cronjob(hour=3, minute=30, timezone='Europe/Zurich')
def data_retention(request: FeriennetRequest) -> None:
    apply_data_retention(request)
