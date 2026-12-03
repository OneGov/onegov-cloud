from onegov.core.utils import module_path
from onegov.town_bs.theme import TownBsTheme


class ElectionDayTheme(TownBsTheme):
    name = 'onegov.election_day.bootstrap'

    @property
    def post_imports(self) -> list[str]:
        return [
            *super().post_imports,
            'election_day'
        ]

    @property
    def extra_search_paths(self) -> list[str]:
        return [
            *super().extra_search_paths,
            module_path('onegov.election_day.theme', 'styles')
        ]
