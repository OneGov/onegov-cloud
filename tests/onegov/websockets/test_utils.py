import pytest

from onegov.websockets.utils import param_from_path


def test_param_from_path() -> None:
    assert param_from_path(
        'schema', '/?schema=onegov_town6-meggen'
    ) == 'onegov_town6-meggen'


def test_param_from_path_missing() -> None:
    with pytest.raises(ValueError):
        param_from_path('schema', '/?foo=bar')


def test_param_from_path_multiple() -> None:
    with pytest.raises(ValueError):
        param_from_path('schema', '/?schema=a&schema=b')
