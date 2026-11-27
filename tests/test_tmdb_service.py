# ============================================================
# FRAMEO — Intelligent Movie Discovery Platform
# Developed by CntrlZ
# ============================================================

"""Test on-demand enrichment with isolated cache and simulated HTTP."""

from copy import deepcopy
from dataclasses import replace
from unittest.mock import Mock
import json

import httpx
import pytest

from frameo.storage.repository import MovieRepository
from frameo.integrations.tmdb import service as module
from frameo.integrations.tmdb.cache import TMDBCache, TMDBCacheError
from frameo.integrations.tmdb.client import TMDBClient
from frameo.integrations.tmdb.config import TMDBConfig
from frameo.integrations.tmdb.schemas import TMDBMovieMetadata
from frameo.integrations.tmdb.exceptions import TMDBError, TMDBConfigurationError
from frameo.integrations.tmdb.service import (
    MovieEnrichmentService, MovieEnrichmentError, MovieIdentityError,
)

CATALOG = dict(movie_id=1, tmdb_id=862, imdb_id='tt0114709',
               title='Toy Story', release_year=1995, average_rating=3.92,
               rating_count=215, genres=['Animation', 'Comedy'])
RAW = dict(id=862, title='Toy Story', imdb_id='tt0114709',
           release_date='1995-10-30', vote_average=8.0,
           credits={'crew': [{'id': 1, 'name': 'Director', 'job': 'Director'}]},
           videos={'results': [{'id': 'v', 'key': 'example1234', 'name': 'Trailer',
                                'site': 'YouTube', 'type': 'Trailer', 'official': True}]})


@pytest.fixture
def setup_service(tmp_path):
    """Use a repository double and a real temporary SQLite cache."""
    repo = Mock(spec=MovieRepository)
    repo.get_movie_by_id.return_value = deepcopy(CATALOG)
    cache = TMDBCache(tmp_path / 'cache.db', ttl_seconds=60)
    requests, clients = [], []
    response = {'status': 200, 'payload': deepcopy(RAW), 'error': None}

    def handler(request):
        requests.append(request)
        if response['error'] is not None:
            raise response['error']('Synthetic network error', request=request)
        return httpx.Response(response['status'], json=response['payload'])

    def factory():
        client = TMDBClient(
            config=TMDBConfig(read_access_token='test-token', max_retries=0, retry_delay=0),
            transport=httpx.MockTransport(handler),
        )
        clients.append(client)
        return client

    service = MovieEnrichmentService(repository=repo, cache=cache, client_factory=factory)
    return service, repo, cache, requests, clients, response


@pytest.mark.parametrize('value', [None, True, False, 0, -1, 1.0, '1', [], {}, 2**63])
def test_invalid_movie_id(setup_service, value):
    service, repo, _, requests, _, _ = setup_service
    with pytest.raises(ValueError):
        service.enrich_movie(value)
    repo.get_movie_by_id.assert_not_called()
    assert not requests


@pytest.mark.parametrize('value', [None, True, 1, [], {}, '', '  ', '\t'])
def test_invalid_language(setup_service, value):
    with pytest.raises(ValueError):
        setup_service[0].enrich_movie(1, language=value)


@pytest.mark.parametrize('parameter', ['force_refresh', 'allow_stale'])
@pytest.mark.parametrize('value', [None, 0, 1, 'true', [], {}])
def test_invalid_flags(setup_service, parameter, value):
    with pytest.raises(ValueError):
        setup_service[0].enrich_movie(1, **{parameter: value})


@pytest.mark.parametrize('value', [None, True, -1, 1.0, '1', []])
def test_invalid_year_tolerance(setup_service, value):
    _, repo, cache, *_ = setup_service
    with pytest.raises(ValueError):
        MovieEnrichmentService(repository=repo, cache=cache, year_tolerance=value)


@pytest.mark.parametrize('parameter', ['repository', 'cache', 'client_factory'])
def test_invalid_dependencies(setup_service, parameter):
    _, repo, cache, *_ = setup_service
    kwargs = dict(repository=repo, cache=cache)
    kwargs[parameter] = object()
    with pytest.raises(ValueError):
        MovieEnrichmentService(**kwargs)


def test_default_client_is_lazy(setup_service):
    _, repo, cache, *_ = setup_service
    service = MovieEnrichmentService(repository=repo, cache=cache)
    assert service.client_factory is TMDBClient
    assert service.year_tolerance == 1


def test_exception_hierarchy():
    assert issubclass(MovieIdentityError, MovieEnrichmentError)
    assert issubclass(MovieEnrichmentError, TMDBError)


@pytest.mark.parametrize('value', [None, True, False, 0, -1, '862', 862.0, [], {}, 2**63])
def test_missing_tmdb_id(setup_service, value):
    service, repo, cache, requests, *_ = setup_service
    repo.get_movie_by_id.return_value['tmdb_id'] = value
    result = service.enrich_movie(1)
    assert result['tmdb_enrichment_status'] == 'missing_tmdb_id'
    assert not result['tmdb_metadata_available']
    assert not requests
    assert cache.get_stats()['total_entries'] == 0


def test_unknown_catalog_movie(setup_service):
    service, repo, _, requests, *_ = setup_service
    repo.get_movie_by_id.return_value = None
    assert service.enrich_movie(999) is None
    assert not requests


def test_fresh_response_and_cache_hit(setup_service):
    service, repo, cache, requests, clients, _ = setup_service
    original = deepcopy(repo.get_movie_by_id.return_value)
    first = service.enrich_movie(1)
    assert first['tmdb_metadata_source'] == 'tmdb'
    assert first['tmdb_enrichment_status'] == 'available'
    assert first['tmdb_identity_validation'] == 'imdb_id'
    assert first['tmdb_cache_saved'] is True
    assert first['tmdb_metadata_available'] is True
    assert first['tmdb_error'] is None
    assert first['average_rating'] == 3.92
    assert first['tmdb_metadata']['vote_average'] == 8.0
    assert first['tmdb_directors'] == ['Director']
    assert first['tmdb_trailer_url'] == 'https://www.youtube.com/watch?v=example1234'
    assert json.loads(json.dumps(first))['movie_id'] == 1
    assert requests[0].url.path == '/3/movie/862'
    assert requests[0].url.params['append_to_response'] == 'credits,videos'
    assert all(c.is_closed for c in clients)
    second = service.enrich_movie(1)
    assert second['tmdb_metadata_source'] == 'cache'
    assert second['tmdb_cache_saved'] is False
    assert second['tmdb_metadata'] == first['tmdb_metadata']
    assert len(requests) == len(clients) == 1
    assert cache.get_raw(862) == RAW
    assert repo.get_movie_by_id.return_value == original


def test_language_and_refresh(setup_service):
    service, _, cache, requests, _, response = setup_service
    service.enrich_movie(1)
    response['payload']['title'] = 'Spanish title'
    spanish = service.enrich_movie(1, language=' es-ES ')
    assert spanish['tmdb_metadata']['language'] == 'es-ES'
    assert requests[-1].url.params['language'] == 'es-ES'
    assert cache.get(862).title == 'Toy Story'
    assert cache.get(862, 'es-ES').title == 'Spanish title'
    response['payload']['title'] = 'Updated title'
    fresh = service.enrich_movie(1, force_refresh=True)
    assert fresh['tmdb_metadata']['title'] == 'Updated title'
    assert len(requests) == 3
    assert service.get_cache_stats()['total_entries'] == 2


@pytest.mark.parametrize('status,expected', [(404,'tmdb_not_found'),(401,'tmdb_error'),(403,'tmdb_error'),(400,'tmdb_error'),(429,'temporarily_unavailable'),(500,'temporarily_unavailable'),(502,'temporarily_unavailable'),(503,'temporarily_unavailable'),(504,'temporarily_unavailable')])
def test_http_failure(setup_service, status, expected):
    service, _, cache, requests, clients, response = setup_service
    response.update(status=status, payload={})
    result = service.enrich_movie(1)
    assert result['tmdb_enrichment_status'] == expected
    assert result['tmdb_metadata'] is None
    assert result['tmdb_metadata_available'] is False
    assert result['tmdb_metadata_source'] is None
    assert result['tmdb_cache_saved'] is False
    assert result['tmdb_directors'] == []
    assert result['tmdb_trailer_url'] is None
    assert result['tmdb_error']
    assert result['average_rating'] == CATALOG['average_rating']
    assert cache.get_stats()['total_entries'] == 0
    assert len(requests) == 1 and clients[0].is_closed


@pytest.mark.parametrize('error', [httpx.ConnectError, httpx.ReadTimeout, httpx.ConnectTimeout])
def test_network_failure(setup_service, error):
    service, _, cache, _, clients, response = setup_service
    response['error'] = error
    assert service.enrich_movie(1)['tmdb_enrichment_status'] == 'temporarily_unavailable'
    assert clients[0].is_closed
    assert cache.get_stats()['total_entries'] == 0


@pytest.mark.parametrize('payload', [{}, {'id':862}, {'id':999,'title':'Other'}, {'success':False}, [], None])
def test_invalid_response(setup_service, payload):
    service, _, cache, _, clients, response = setup_service
    response['payload'] = payload
    assert service.enrich_movie(1)['tmdb_enrichment_status'] == 'invalid_response'
    assert cache.get_stats()['total_entries'] == 0
    assert clients[0].is_closed


@pytest.mark.parametrize('catalog_id,external_id,year,expected', [
    ('tt0114709','tt0114709',2000,'imdb_id'),
    ('tt0114709','tt9999999',1995,'identity_mismatch'),
    ('tt0114709',None,1994,'tmdb_id_and_release_year'),
    (None,'tt0114709',1996,'tmdb_id_and_release_year'),
    (None,None,1993,'identity_mismatch'),
    (None,None,1997,'identity_mismatch'),
    (None,None,None,'tmdb_id'),
    ('invalid','invalid',1995,'tmdb_id_and_release_year'),
])
def test_identity_evidence(setup_service, catalog_id, external_id, year, expected):
    service, repo, cache, _, _, response = setup_service
    repo.get_movie_by_id.return_value['imdb_id'] = catalog_id
    response['payload'].update(imdb_id=external_id, release_date=None if year is None else f'{year}-01-01')
    result = service.enrich_movie(1)
    if expected == 'identity_mismatch':
        assert result['tmdb_enrichment_status'] == expected
        assert cache.get_stats()['total_entries'] == 0
    else:
        assert result['tmdb_identity_validation'] == expected
        assert result['tmdb_metadata_available']


@pytest.mark.parametrize('tolerance,expected', [(0,False),(1,True),(2,True)])
def test_custom_year_tolerance(setup_service, tolerance, expected):
    service, _, _, *_ = setup_service
    service.year_tolerance = tolerance
    movie = dict(CATALOG, imdb_id=None)
    metadata = TMDBMovieMetadata(862, 'Example', release_date='1996-01-01')
    if expected:
        assert service._validate_movie_identity(movie, metadata) == 'tmdb_id_and_release_year'
    else:
        with pytest.raises(MovieIdentityError):
            service._validate_movie_identity(movie, metadata)


def test_direct_tmdb_identity_mismatch(setup_service):
    with pytest.raises(MovieIdentityError):
        setup_service[0]._validate_movie_identity(CATALOG, TMDBMovieMetadata(999, 'Other'))


@pytest.mark.parametrize('status', [429,500,503])
@pytest.mark.parametrize('allow_stale', [False,True])
def test_expired_fallback(setup_service, monkeypatch, status, allow_stale):
    service, _, cache, requests, _, response = setup_service
    monkeypatch.setattr('frameo.integrations.tmdb.cache.time.time', lambda: 1000.0)
    cache.set(862, RAW)
    monkeypatch.setattr('frameo.integrations.tmdb.cache.time.time', lambda: 1060.0)
    response['status'] = status
    result = service.enrich_movie(1, allow_stale=allow_stale)
    assert result['tmdb_enrichment_status'] == ('stale' if allow_stale else 'temporarily_unavailable')
    assert result['tmdb_metadata_available'] is allow_stale
    assert result['tmdb_metadata_source'] == ('stale_cache' if allow_stale else None)
    assert result['tmdb_error'] and not result['tmdb_cache_saved']
    assert cache.get_stats()['expired_entries'] == 1
    assert len(requests) == 1


@pytest.mark.parametrize('status', [401,403,404])
def test_no_stale_on_permanent_failure(setup_service, monkeypatch, status):
    service, _, cache, _, _, response = setup_service
    monkeypatch.setattr('frameo.integrations.tmdb.cache.time.time', lambda: 1000.0)
    cache.set(862, RAW)
    monkeypatch.setattr('frameo.integrations.tmdb.cache.time.time', lambda: 1060.0)
    response['status'] = status
    assert not service.enrich_movie(1, allow_stale=True)['tmdb_metadata_available']


def test_no_stale_when_cache_empty(setup_service):
    service, _, _, _, _, response = setup_service
    response['status'] = 503
    assert service.enrich_movie(1, allow_stale=True)['tmdb_enrichment_status'] == 'temporarily_unavailable'


def test_wrong_cached_identity_refetched(setup_service):
    service, _, cache, requests, _, _ = setup_service
    cache.set(862, dict(RAW, imdb_id='tt9999999'))
    assert service.enrich_movie(1)['tmdb_metadata_source'] == 'tmdb'
    assert cache.get(862).imdb_id == RAW['imdb_id']
    assert len(requests) == 1


def test_wrong_stale_identity_rejected(setup_service, monkeypatch):
    service, _, cache, _, _, response = setup_service
    monkeypatch.setattr('frameo.integrations.tmdb.cache.time.time', lambda: 1000.0)
    cache.set(862, dict(RAW, imdb_id='tt9999999'))
    monkeypatch.setattr('frameo.integrations.tmdb.cache.time.time', lambda: 1060.0)
    response['status'] = 503
    assert not service.enrich_movie(1, allow_stale=True)['tmdb_metadata_available']


def test_cache_read_failure(setup_service, monkeypatch, caplog):
    service, _, cache, requests, *_ = setup_service
    monkeypatch.setattr(cache, 'get', Mock(side_effect=TMDBCacheError('secret detail')))
    result = service.enrich_movie(1)
    assert result['tmdb_metadata_source'] == 'tmdb'
    assert result['tmdb_cache_saved']
    assert len(requests) == 1
    assert 'Unable to read TMDB cache' in caplog.text
    assert 'secret detail' not in caplog.text


def test_cache_write_failure(setup_service, monkeypatch, caplog):
    service, _, cache, *_ = setup_service
    monkeypatch.setattr(cache, 'set', Mock(side_effect=TMDBCacheError('secret detail')))
    result = service.enrich_movie(1)
    assert result['tmdb_metadata_available']
    assert not result['tmdb_cache_saved']
    assert 'Unable to store TMDB cache' in caplog.text
    assert 'secret detail' not in caplog.text


def test_configuration_failure(setup_service):
    service, _, cache, *_ = setup_service
    service.client_factory = Mock(side_effect=TMDBConfigurationError('secret detail'))
    result = service.enrich_movie(1)
    assert result['tmdb_enrichment_status'] == 'tmdb_error'
    assert 'secret detail' not in result['tmdb_error']
    assert cache.get_stats()['total_entries'] == 0
