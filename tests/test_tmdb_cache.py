# ============================================================
# FRAMEO — Intelligent Movie Discovery Platform
# Developed by CntrlZ
# ============================================================

"""Unit tests for the persistent TMDB SQLite cache."""

import json
import sqlite3
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
from unittest.mock import patch

import pytest

from frameo.integrations.tmdb.cache import (
    DEFAULT_CACHE_PATH, DEFAULT_TTL_SECONDS, TMDBCache, TMDBCacheError,
)
from frameo.integrations.tmdb.exceptions import TMDBResponseError
from frameo.integrations.tmdb.schemas import TMDBMovieMetadata


@pytest.fixture
def cache(tmp_path):
    return TMDBCache(tmp_path / 'cache.db', ttl_seconds=60)


@pytest.fixture
def raw():
    return {'id': 550, 'title': 'Example Movie', 'runtime': 139,
            'genres': [{'id': 18, 'name': 'Drama'}]}


def test_defaults(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    cache = TMDBCache()
    assert cache.database_path == DEFAULT_CACHE_PATH
    assert cache.ttl_seconds == DEFAULT_TTL_SECONDS == 604800
    assert (tmp_path / DEFAULT_CACHE_PATH).is_file()


@pytest.mark.parametrize('as_string', [True, False])
def test_nested_directory(tmp_path, as_string):
    path = tmp_path / 'nested' / 'other' / 'cache.db'
    cache = TMDBCache(str(path) if as_string else path)
    assert cache.database_path == path
    assert path.is_file()


@pytest.mark.parametrize('value', [None, True, False, 0, -1, 1.5, '60', [], {}, float('inf'), 10**400])
def test_invalid_constructor_ttl(tmp_path, value):
    path = tmp_path / 'cache.db'
    with pytest.raises(ValueError):
        TMDBCache(path, ttl_seconds=value)
    assert not path.exists()


@pytest.mark.parametrize('value', [None, True, 42, [], {}, '', '   ', ':memory:'])
def test_invalid_path(value):
    with pytest.raises(ValueError):
        TMDBCache(value)


@pytest.mark.parametrize('value', [True, False, None, 0, -1, 1.0, '550', [], {}, 2**63])
@pytest.mark.parametrize('method', ['set', 'get', 'get_raw', 'exists', 'delete'])
def test_invalid_movie_id(cache, raw, value, method):
    args = (value, raw) if method == 'set' else (value,)
    with pytest.raises(ValueError):
        getattr(cache, method)(*args)
    assert cache.get_stats()['total_entries'] == 0


@pytest.mark.parametrize('value', [None, True, 1, [], {}, '', ' \t '])
@pytest.mark.parametrize('method', ['set', 'get', 'get_raw', 'exists', 'delete'])
def test_invalid_language(cache, raw, value, method):
    args = (550, raw) if method == 'set' else (550,)
    with pytest.raises(ValueError):
        getattr(cache, method)(*args, language=value)
    assert cache.get_stats()['total_entries'] == 0


@pytest.mark.parametrize('value', [None, 0, 1, 'true', [], {}])
@pytest.mark.parametrize('method', ['get', 'get_raw', 'exists'])
def test_invalid_allow_expired(cache, value, method):
    with pytest.raises(ValueError):
        getattr(cache, method)(550, allow_expired=value)


@pytest.mark.parametrize('value', [True, False, 0, -1, 1.5, '60', [], {}, 10**400])
def test_invalid_override_ttl(cache, raw, value):
    with pytest.raises(ValueError):
        cache.set(550, raw, ttl_seconds=value)
    assert not cache.exists(550)


def test_schema_and_wal(cache):
    with closing(sqlite3.connect(cache.database_path)) as con:
        assert con.execute('PRAGMA journal_mode').fetchone()[0] == 'wal'
        columns = con.execute('PRAGMA table_info(tmdb_movie_cache)').fetchall()
        assert [col[1] for col in columns] == ['tmdb_id', 'language', 'payload', 'cached_at', 'expires_at']
        assert [col[5] for col in columns] == [1, 2, 0, 0, 0]
        assert 'idx_tmdb_cache_expiration' in {row[1] for row in con.execute('PRAGMA index_list(tmdb_movie_cache)')}
        assert con.execute('PRAGMA integrity_check').fetchone()[0] == 'ok'


@pytest.mark.parametrize('row', [(0,'en-US','{}',1,2), (1,'','{}',1,2), (1,'en-US','{}',2,2), (1,'en-US','{}',2,1), (1,'en-US',None,1,2)])
def test_database_constraints(cache, row):
    with closing(sqlite3.connect(cache.database_path)) as con:
        with pytest.raises(sqlite3.IntegrityError), con:
            con.execute('INSERT INTO tmdb_movie_cache VALUES (?, ?, ?, ?, ?)', row)
    assert cache.get_stats()['total_entries'] == 0


def test_empty_cache(cache):
    assert cache.get(550) is None
    assert cache.get_raw(550) is None
    assert not cache.exists(550)
    assert not cache.delete(550)
    assert cache.clear() == cache.delete_expired() == 0
    stats = cache.get_stats()
    for name in ['total_entries','unique_movies','unique_languages','active_entries','expired_entries']:
        assert stats[name] == 0
    assert stats['oldest_cached_at'] is None
    assert stats['newest_cached_at'] is None
    assert stats['ttl_seconds'] == 60
    assert stats['database_path'] == str(cache.database_path)


def test_round_trip(cache, raw):
    saved = cache.set(550, raw)
    assert isinstance(saved, TMDBMovieMetadata)
    assert saved.genre_names == ('Drama',)
    assert cache.get(550) == saved
    assert cache.get_raw(550) == raw
    assert cache.exists(550)
    assert TMDBCache(cache.database_path).get(550) == saved


def test_unicode(cache, raw):
    raw['title'] = 'Película 日本語 🎬'
    assert cache.set(550, raw).title == raw['title']
    assert cache.get_raw(550) == raw


def test_independent_payloads(cache, raw):
    cache.set(550, raw)
    raw['genres'][0]['name'] = 'Changed'
    retrieved = cache.get_raw(550)
    retrieved['title'] = 'Changed'
    assert cache.get(550).genre_names == ('Drama',)
    assert cache.get(550).title == 'Example Movie'


def test_multilingual_and_trimmed_key(cache, raw):
    cache.set(550, raw)
    translated = {**raw, 'title': 'Ejemplo'}
    assert cache.set(550, translated, language=' es-ES ').language == 'es-ES'
    assert cache.get(550, 'es-ES').title == 'Ejemplo'
    assert cache.get(550, ' es-ES ').language == 'es-ES'
    assert cache.get(550).title == raw['title']
    assert cache.get(550, 'fr-FR') is None
    assert cache.get_stats()['unique_languages'] == 2
    assert cache.delete(550, ' es-ES ')
    assert not cache.exists(550, 'es-ES')
    assert cache.exists(550)


@pytest.mark.parametrize('movie_id', [1, 2**63-1])
def test_valid_id_boundaries(cache, movie_id):
    cache.set(movie_id, {'id': movie_id, 'title': 'Example'})
    assert cache.get(movie_id).tmdb_id == movie_id


@pytest.mark.parametrize('bad', [None, [], {}, {'id': 550}, {'id': 551, 'title': 'Wrong'}, {'id': True, 'title': 'Wrong'}, {'id': 550, 'title': 'Example', 'success': False}])
def test_invalid_response_preserves_previous_entry(cache, raw, bad):
    cache.set(550, raw)
    with pytest.raises(TMDBResponseError):
        cache.set(550, bad)
    assert cache.get_raw(550) == raw


@pytest.mark.parametrize('bad', [float('nan'), float('inf'), -float('inf'), object(), {1, 2}, b'bytes', '\ud800'])
def test_serialization_error_preserves_previous_entry(cache, raw, bad):
    cache.set(550, raw)
    with pytest.raises(TMDBCacheError, match='serialized'):
        cache.set(550, {**raw, 'extra': bad})
    assert cache.get_raw(550) == raw


def test_circular_payload(cache, raw):
    raw['extra'] = raw
    with pytest.raises(TMDBCacheError, match='serialized'):
        cache.set(550, raw)
    assert not cache.exists(550)


@pytest.mark.parametrize('elapsed,active', [(0, True), (59.999, True), (60, False), (61, False)])
def test_expiration_boundary(cache, raw, elapsed, active):
    with patch('frameo.integrations.tmdb.cache.time.time', return_value=1000.0):
        cache.set(550, raw)
    with patch('frameo.integrations.tmdb.cache.time.time', return_value=1000.0+elapsed):
        assert cache.exists(550) is active
        assert (cache.get(550) is not None) is active
        assert (cache.get_raw(550) is not None) is active
        assert cache.exists(550, allow_expired=True)
        assert cache.get_raw(550, allow_expired=True) == raw
        assert cache.get_stats()['active_entries'] == int(active)
        assert cache.get_stats()['expired_entries'] == int(not active)


def test_upsert_renews_expiration(cache, raw):
    with patch('frameo.integrations.tmdb.cache.time.time', return_value=1000.0):
        cache.set(550, raw)
    with patch('frameo.integrations.tmdb.cache.time.time', return_value=1060.0):
        assert not cache.exists(550)
        cache.set(550, {**raw, 'runtime': 140}, ttl_seconds=120)
    with patch('frameo.integrations.tmdb.cache.time.time', return_value=1179.0):
        assert cache.get(550).runtime == 140
        stats = cache.get_stats()
        assert stats['total_entries'] == 1
        assert stats['oldest_cached_at'] == stats['newest_cached_at'] == 1060.0
    with patch('frameo.integrations.tmdb.cache.time.time', return_value=1180.0):
        assert not cache.exists(550)


def test_selective_cleanup_and_stats(cache, raw):
    with patch('frameo.integrations.tmdb.cache.time.time', return_value=1000.0):
        cache.set(550, raw)
    with patch('frameo.integrations.tmdb.cache.time.time', return_value=1010.0):
        cache.set(550, raw, language='es-ES', ttl_seconds=120)
        cache.set(551, {'id':551, 'title':'Other'})
    with patch('frameo.integrations.tmdb.cache.time.time', return_value=1060.0):
        stats = cache.get_stats()
        assert (stats['total_entries'],stats['unique_movies'],stats['unique_languages']) == (3,2,2)
        assert (stats['active_entries'],stats['expired_entries']) == (2,1)
        assert (stats['oldest_cached_at'],stats['newest_cached_at']) == (1000.0,1010.0)
        assert cache.delete_expired() == 1
        assert cache.delete_expired() == 0
        assert not cache.exists(550, allow_expired=True)
        assert cache.exists(550,'es-ES') and cache.exists(551)
        assert cache.clear() == 2
        assert cache.clear() == 0


@pytest.mark.parametrize('payload', ['not json', '{', 'null', '[]', '42', '"text"', 'true'])
def test_corrupt_json(cache, raw, payload):
    cache.set(550, raw)
    with closing(sqlite3.connect(cache.database_path)) as con, con:
        con.execute('UPDATE tmdb_movie_cache SET payload = ?', (payload,))
    for method in [cache.get_raw, cache.get, cache.exists]:
        with pytest.raises(TMDBCacheError):
            method(550)


@pytest.mark.parametrize('payload', [{}, {'id':551,'title':'Wrong'}, {'id':550}, {'id':550,'title':'Example','success':False}])
def test_invalid_cached_metadata(cache, raw, payload):
    cache.set(550, raw)
    with closing(sqlite3.connect(cache.database_path)) as con, con:
        con.execute('UPDATE tmdb_movie_cache SET payload = ?', (json.dumps(payload),))
    assert cache.get_raw(550) == payload
    with pytest.raises(TMDBCacheError, match='failed validation'):
        cache.get(550)
    with pytest.raises(TMDBCacheError):
        cache.exists(550)


def test_sql_parameters(cache, raw):
    language = "en-US'; DROP TABLE tmdb_movie_cache; --"
    cache.set(550, raw, language=language)
    assert cache.exists(550, language)
    assert not cache.exists(550)
    assert cache.delete(550, language)
    assert cache.get_stats()['total_entries'] == 0


def test_transaction_rollback_and_connection_closure(cache, raw):
    cache.set(550, raw)
    with pytest.raises(RuntimeError, match='rollback'):
        with cache._connection() as con:
            con.execute('DELETE FROM tmdb_movie_cache')
            raise RuntimeError('rollback')
    assert cache.exists(550)
    with pytest.raises(sqlite3.ProgrammingError):
        con.execute('SELECT 1')


def test_successful_connection_closed(cache):
    with cache._connection() as con:
        assert con.execute('SELECT 1').fetchone()[0] == 1
    with pytest.raises(sqlite3.ProgrammingError):
        con.execute('SELECT 1')


def test_sql_error_wrapped(cache):
    with pytest.raises(TMDBCacheError):
        with cache._connection() as con:
            con.execute('SELECT * FROM nonexistent_table')
    assert cache.get_stats()['total_entries'] == 0


def test_failed_write_rollback(cache, raw):
    cache.set(550, raw)
    with closing(sqlite3.connect(cache.database_path)) as con, con:
        con.execute("CREATE TRIGGER reject_update BEFORE UPDATE ON tmdb_movie_cache BEGIN SELECT RAISE(ABORT, 'blocked'); END")
    with pytest.raises(TMDBCacheError):
        cache.set(550, {**raw,'title':'Changed'})
    assert cache.get_raw(550) == raw


def test_invalid_database(tmp_path):
    path = tmp_path / 'bad.db'
    path.write_text('not a database', encoding='utf-8')
    with pytest.raises(TMDBCacheError):
        TMDBCache(path)


def test_directory_creation_failure(tmp_path):
    parent = tmp_path / 'file'
    parent.write_text('file', encoding='utf-8')
    with pytest.raises(TMDBCacheError, match='directory'):
        TMDBCache(parent / 'cache.db')


@pytest.mark.parametrize('clock', [float('inf'), float('nan'), 1e100])
def test_invalid_expiration_timestamp(cache, raw, clock):
    with patch('frameo.integrations.tmdb.cache.time.time', return_value=clock):
        with pytest.raises(ValueError, match='expiration'):
            cache.set(550, raw)
    assert not cache.exists(550)


def test_concurrent_distinct_writes(cache):
    def save(i):
        cache.set(i, {'id':i,'title':f'Movie {i}'})
        return cache.get(i).title
    with ThreadPoolExecutor(max_workers=4) as pool:
        assert list(pool.map(save, range(1,17))) == [f'Movie {i}' for i in range(1,17)]
    assert cache.get_stats()['total_entries'] == 16


def test_concurrent_same_key_upserts(cache):
    def save(i):
        return cache.set(550, {'id':550,'title':f'Version {i}'}).title
    with ThreadPoolExecutor(max_workers=4) as pool:
        titles = list(pool.map(save, range(12)))
    assert cache.get_stats()['total_entries'] == 1
    assert cache.get(550).title in titles
    with closing(sqlite3.connect(cache.database_path)) as con:
        assert con.execute('PRAGMA integrity_check').fetchone()[0] == 'ok'
