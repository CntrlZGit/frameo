# ============================================================
# FRAMEO — Intelligent Movie Discovery Platform
# Developed by CntrlZ
# ============================================================

"""Offline tests for the TMDB HTTP client."""

from datetime import datetime, timedelta, timezone
from email.utils import format_datetime
from unittest.mock import Mock, call

import httpx
import pytest

from frameo.integrations.tmdb import client as client_module
from frameo.integrations.tmdb.client import TMDBClient
from frameo.integrations.tmdb.config import TMDBConfig
from frameo.integrations.tmdb.exceptions import (
    TMDBAPIError,
    TMDBAuthenticationError,
    TMDBConfigurationError,
    TMDBConnectionError,
    TMDBNotFoundError,
    TMDBRateLimitError,
    TMDBResponseError,
    TMDBServerError,
    TMDBTimeoutError,
)

TOKEN = "fictional-test-token"
MOVIE_METHODS = [
    "get_movie_details", "get_movie_credits",
    "get_movie_videos", "get_movie_metadata",
]


@pytest.fixture
def make_client():
    """Create isolated clients and record outgoing requests."""
    clients = []

    def factory(handler=None, **options):
        requests = []
        config = TMDBConfig(read_access_token=TOKEN, **options)

        def dispatch(request):
            requests.append(request)
            if handler is None:
                return httpx.Response(200, json={"id": 550})
            return handler(request)

        client = TMDBClient(config, httpx.MockTransport(dispatch))
        clients.append(client)
        return client, requests

    yield factory
    for client in clients:
        client.close()


@pytest.fixture
def sleep(monkeypatch):
    """Record retry delays without sleeping."""
    mock = Mock()
    monkeypatch.setattr(client_module.time, "sleep", mock)
    return mock


def test_explicit_configuration(make_client):
    client, _ = make_client(timeout=7.0)
    assert client.config.timeout == 7.0
    assert not client.is_closed


def test_load_default_configuration(monkeypatch):
    config = TMDBConfig(read_access_token=TOKEN)
    loader = Mock(return_value=config)
    monkeypatch.setattr(client_module, "load_tmdb_config", loader)
    with TMDBClient(transport=httpx.MockTransport(lambda r: httpx.Response(200))) as client:
        assert client.config is config
    loader.assert_called_once_with()


def test_configuration_error(monkeypatch):
    monkeypatch.setattr(client_module, "load_tmdb_config", Mock(side_effect=ValueError("missing")))
    with pytest.raises(TMDBConfigurationError):
        TMDBClient()


@pytest.mark.parametrize("config", [False, 1, {}, "token", object()])
def test_invalid_configuration(config):
    with pytest.raises(TMDBConfigurationError):
        TMDBClient(config)


def test_close_is_idempotent(make_client):
    client, _ = make_client()
    client.close()
    client.close()
    assert client.is_closed


def test_context_manager(make_client):
    client, _ = make_client()
    with client as entered:
        assert entered is client
        assert not client.is_closed
    assert client.is_closed


def test_context_manager_preserves_exception(make_client):
    client, _ = make_client()
    with pytest.raises(RuntimeError, match="test failure"):
        with client:
            raise RuntimeError("test failure")
    assert client.is_closed


def test_closed_client_rejects_requests(make_client):
    client, requests = make_client()
    client.close()
    with pytest.raises(TMDBConnectionError, match="closed"):
        client.get_movie_details(550)
    assert not requests


@pytest.mark.parametrize("method,path,append", [
    ("get_movie_details", "/3/movie/550", None),
    ("get_movie_credits", "/3/movie/550/credits", None),
    ("get_movie_videos", "/3/movie/550/videos", None),
    ("get_movie_metadata", "/3/movie/550", "credits,videos"),
])
@pytest.mark.parametrize("language", [None, "es-ES"])
def test_movie_endpoints(make_client, method, path, append, language):
    client, requests = make_client()
    assert getattr(client, method)(550, language) == {"id": 550}
    assert len(requests) == 1
    request = requests[0]
    assert request.method == "GET"
    assert request.url.scheme == "https"
    assert request.url.host == "api.themoviedb.org"
    assert request.url.path == path
    assert request.url.params["language"] == (language or "en-US")
    assert request.url.params.get("append_to_response") == append
    assert request.headers["Authorization"] == f"Bearer {TOKEN}"
    assert request.headers["Accept"] == "application/json"
    assert TOKEN not in str(request.url)


def test_custom_default_language(make_client):
    client, requests = make_client(language="fr-FR")
    client.get_movie_metadata(1)
    assert requests[0].url.params["language"] == "fr-FR"


def test_api_configuration_endpoint(make_client):
    client, requests = make_client(lambda r: httpx.Response(200, json={"images": {}}))
    assert client.get_api_configuration() == {"images": {}}
    assert requests[0].url.path == "/3/configuration"
    assert not requests[0].url.params


@pytest.mark.parametrize("method", MOVIE_METHODS)
@pytest.mark.parametrize("movie_id", [0, -1, True, False, 1.5, "550", None, []])
def test_invalid_movie_id(make_client, method, movie_id):
    client, requests = make_client()
    with pytest.raises(ValueError, match="positive integer"):
        getattr(client, method)(movie_id)
    assert not requests


@pytest.mark.parametrize("method", MOVIE_METHODS)
@pytest.mark.parametrize("language", ["", "   ", 1, True, []])
def test_invalid_language(make_client, method, language):
    client, requests = make_client()
    with pytest.raises(ValueError, match="nonempty string"):
        getattr(client, method)(550, language)
    assert not requests


@pytest.mark.parametrize("status,error_type", [
    (400, TMDBAPIError), (401, TMDBAuthenticationError),
    (403, TMDBAuthenticationError), (404, TMDBNotFoundError),
    (405, TMDBAPIError), (422, TMDBAPIError),
    (429, TMDBRateLimitError), (500, TMDBServerError),
    (501, TMDBServerError), (502, TMDBServerError),
    (503, TMDBServerError), (504, TMDBServerError),
])
def test_http_error_mapping(make_client, sleep, status, error_type):
    client, requests = make_client(lambda r: httpx.Response(status), max_retries=0)
    with pytest.raises(error_type) as caught:
        client.get_movie_details(550)
    assert type(caught.value) is error_type
    assert caught.value.status_code == status
    assert len(requests) == 1
    sleep.assert_not_called()


@pytest.mark.parametrize("status", [301, 302, 307, 308, 400, 401, 403, 404, 422, 501])
def test_permanent_errors_are_not_retried(make_client, sleep, status):
    client, requests = make_client(lambda r: httpx.Response(status, headers={"Location": "https://example.invalid"}))
    with pytest.raises(TMDBAPIError):
        client.get_movie_details(550)
    assert len(requests) == 1
    sleep.assert_not_called()


@pytest.mark.parametrize("status", [429, 500, 502, 503, 504])
def test_retry_recovers(make_client, sleep, status):
    responses = iter([httpx.Response(status), httpx.Response(200, json={"id": 550})])
    client, requests = make_client(lambda r: next(responses))
    assert client.get_movie_details(550) == {"id": 550}
    assert len(requests) == 2
    sleep.assert_called_once_with(1.0)


@pytest.mark.parametrize("status,error_type", [(429, TMDBRateLimitError), (503, TMDBServerError)])
@pytest.mark.parametrize("retries", [0, 1, 3])
def test_retry_exhaustion(make_client, sleep, status, error_type, retries):
    client, requests = make_client(lambda r: httpx.Response(status), max_retries=retries)
    with pytest.raises(error_type):
        client.get_movie_details(550)
    assert len(requests) == retries + 1
    assert sleep.call_args_list == [call(float(2 ** i)) for i in range(retries)]


@pytest.mark.parametrize("error_type,expected", [
    (httpx.ConnectError, TMDBConnectionError),
    (httpx.ReadError, TMDBConnectionError),
    (httpx.ConnectTimeout, TMDBTimeoutError),
    (httpx.ReadTimeout, TMDBTimeoutError),
    (httpx.WriteTimeout, TMDBTimeoutError),
    (httpx.PoolTimeout, TMDBTimeoutError),
])
def test_transport_error_exhaustion(make_client, sleep, error_type, expected):
    def handler(request):
        raise error_type("simulated", request=request)
    client, requests = make_client(handler, max_retries=2)
    with pytest.raises(expected) as caught:
        client.get_movie_details(550)
    assert type(caught.value) is expected
    assert len(requests) == 3
    assert sleep.call_args_list == [call(1.0), call(2.0)]


@pytest.mark.parametrize("error_type", [httpx.ConnectError, httpx.ReadTimeout])
def test_transport_error_recovery(make_client, sleep, error_type):
    def handler(request):
        if len(requests) == 1:
            raise error_type("simulated", request=request)
        return httpx.Response(200, json={"id": 550})
    client, requests = make_client(handler)
    assert client.get_movie_details(550) == {"id": 550}
    assert len(requests) == 2
    sleep.assert_called_once_with(1.0)


@pytest.mark.parametrize("header,expected", [(None, None), ("", None), ("0", 0.0), ("5", 5.0), ("2.5", 2.5), ("-1", None), ("nan", None), ("inf", None), ("invalid", None)])
def test_parse_retry_after(header, expected):
    response = httpx.Response(429, headers={} if header is None else {"Retry-After": header})
    assert TMDBClient._parse_retry_after(response) == expected


def test_retry_after_future_date():
    date = datetime.now(timezone.utc) + timedelta(seconds=30)
    response = httpx.Response(429, headers={"Retry-After": format_datetime(date, usegmt=True)})
    assert 25 <= TMDBClient._parse_retry_after(response) <= 30


def test_retry_after_past_date():
    date = datetime.now(timezone.utc) - timedelta(days=1)
    response = httpx.Response(429, headers={"Retry-After": format_datetime(date, usegmt=True)})
    assert TMDBClient._parse_retry_after(response) == 0.0


@pytest.mark.parametrize("attempt,header,expected", [(0,None,1.0),(1,None,2.0),(2,None,4.0),(100,None,60.0),(0,5.0,5.0),(2,1.0,4.0),(0,120.0,120.0)])
def test_backoff(make_client, attempt, header, expected):
    client, _ = make_client()
    assert client._get_retry_delay(attempt, header) == expected


@pytest.mark.parametrize("status", [429, 503])
@pytest.mark.parametrize("header,expected", [("0",1.0),("5",5.0),("60",60.0),("invalid",1.0)])
def test_retry_after_is_respected(make_client, sleep, status, header, expected):
    responses = iter([httpx.Response(status, headers={"Retry-After":header}), httpx.Response(200,json={})])
    client, requests = make_client(lambda r: next(responses))
    assert client.get_movie_details(550) == {}
    assert len(requests) == 2
    sleep.assert_called_once_with(expected)


@pytest.mark.parametrize("status,error_type", [(429,TMDBRateLimitError),(503,TMDBServerError)])
def test_excessive_retry_after_stops_requests(make_client, sleep, status, error_type):
    client, requests = make_client(lambda r: httpx.Response(status, headers={"Retry-After":"120"}))
    with pytest.raises(error_type) as caught:
        client.get_movie_details(550)
    assert len(requests) == 1
    sleep.assert_not_called()
    if status == 429:
        assert caught.value.retry_after == 120.0


@pytest.mark.parametrize("payload", [[], [1], None, 1, True, "text", {"success":False}])
def test_invalid_json_structure(make_client, sleep, payload):
    import json
    client, requests = make_client(lambda r: httpx.Response(200, content=json.dumps(payload)))
    with pytest.raises(TMDBResponseError):
        client.get_movie_details(550)
    assert len(requests) == 1
    sleep.assert_not_called()


@pytest.mark.parametrize("content", [b"", b"not json", b"{broken", b"<html>error</html>"])
def test_invalid_json(make_client, sleep, content):
    client, requests = make_client(lambda r: httpx.Response(200, content=content))
    with pytest.raises(TMDBResponseError, match="invalid JSON"):
        client.get_movie_details(550)
    assert len(requests) == 1
    sleep.assert_not_called()


@pytest.mark.parametrize("payload", [{}, {"success":True}, {"id":550,"credits":{"cast":[]},"videos":{"results":[]}}])
def test_valid_json_object(make_client, payload):
    client, _ = make_client(lambda r: httpx.Response(200,json=payload))
    assert client.get_movie_metadata(550) == payload


def test_error_message_does_not_echo_response_secrets(make_client):
    client, _ = make_client(lambda r: httpx.Response(401,json={"status_message":TOKEN}))
    with pytest.raises(TMDBAuthenticationError) as caught:
        client.get_movie_details(550)
    assert TOKEN not in str(caught.value)
