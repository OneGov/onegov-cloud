import logging
import niquests
import os
import port_for
import pytest
import time

from onegov.server.cli import GunicornApplication, WsgiProcess, WsgiServer
from wsgiref.simple_server import demo_app
from multiprocessing import get_start_method, set_start_method, Process


from typing import TYPE_CHECKING
if TYPE_CHECKING:
    from _typeshed.wsgi import StartResponse, WSGIApplication, WSGIEnvironment
    from collections.abc import Iterable, Iterator


@pytest.fixture
def use_spawn_process() -> Iterator[None]:
    # the default start method (fork) might lead to deadlocks if the current
    # process is multi-threaded (which it is due to pytest-rerunfailures).
    start_method = get_start_method(allow_none=True)
    set_start_method('spawn')
    yield
    set_start_method(start_method, force=True)


def app_factory() -> WSGIApplication:
    return demo_app


def test_wsgi_process(use_spawn_process: None) -> None:
    port = port_for.select_random()

    process = WsgiProcess(app_factory, port=port)
    process.start()

    while not process.ready:
        time.sleep(0.1)

    response = niquests.get(f'http://127.0.0.1:{port}', timeout=10)
    assert response.status_code == 200
    assert response.text is not None
    assert "Hello world!" in response.text

    process.terminate()


def test_wsgi_server(use_spawn_process: None) -> None:
    port = port_for.select_random()

    server = WsgiServer(app_factory, port=port)
    server.start()

    while not server.process.ready:
        time.sleep(0.1)

    original_pid = server.process.pid

    response = niquests.get(f'http://127.0.0.1:{port}', timeout=10)
    assert response.status_code == 200
    assert response.text is not None
    assert "Hello world!" in response.text

    class MockEvent:
        src_path: str | None = None
        is_directory = False

    event = MockEvent()
    event.src_path = 'test.py'
    # undo mypy narrowing server.process.ready
    server2 = server
    server.on_any_event(event)  # type: ignore[arg-type]

    while not server2.process.ready:
        time.sleep(0.1)

    assert server.process.pid != original_pid

    response = niquests.get(f'http://127.0.0.1:{port}')
    assert response.status_code == 200
    assert response.text is not None
    assert "Hello world!" in response.text

    server.stop()


def pid_app(
    environ: WSGIEnvironment,
    start_response: StartResponse
) -> Iterable[bytes]:
    start_response('200 OK', [('Content-Type', 'text/plain')])
    return [str(os.getpid()).encode('ascii')]


def pid_app_factory() -> WSGIApplication:
    return pid_app


def run_gunicorn(port: int, workers: int) -> None:
    GunicornApplication(
        pid_app_factory,
        '127.0.0.1',
        port,
        workers=workers,
        reuse_port=True,
    ).run()


def test_gunicorn_load_reenables_error_logger() -> None:
    error_log = logging.getLogger('gunicorn.error')

    def logger_disabling_app_factory() -> WSGIApplication:
        # HACK: So we avoid messing with pytests loggin setup
        #       we manually disable the log that could be disabled
        #       by one of our applications.
        error_log.disabled = True
        return demo_app

    application = GunicornApplication(
        logger_disabling_app_factory,
        '127.0.0.1',
        port_for.select_random()
    )

    try:
        assert application.load() is demo_app
        assert not error_log.disabled
    finally:
        error_log.disabled = False


def test_gunicorn_multiple_workers(use_spawn_process: None) -> None:
    port = port_for.select_random()

    process = Process(target=run_gunicorn, args=(port, 3))
    process.start()

    try:
        pids: set[str] = set()
        deadline = time.monotonic() + 30
        while len(pids) < 3 and time.monotonic() < deadline:
            try:
                # use a new connection each time, so the requests get
                # distributed between the workers
                response = niquests.get(
                    f'http://127.0.0.1:{port}',
                    headers={'Connection': 'close'},
                    timeout=10
                )
            except niquests.ConnectionError:
                # the workers may not be listening yet
                time.sleep(0.1)
                continue

            assert response.status_code == 200
            assert response.text is not None
            pids.add(response.text)

        # every request was handled by a worker, not the arbiter
        assert str(process.pid) not in pids
        assert len(pids) == 3
    finally:
        process.terminate()
        process.join(10)

    assert process.exitcode == 0
