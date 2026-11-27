# ============================================================
# FRAMEO — Intelligent Movie Discovery Platform
# Developed by CntrlZ
# ============================================================

"""Unit tests for TMDB metadata normalization."""

from copy import deepcopy
import json

import pytest

from frameo.integrations.tmdb import normalization as n
from frameo.integrations.tmdb.exceptions import TMDBResponseError
from frameo.integrations.tmdb.schemas import (
    TMDBGenre, TMDBCastMember, TMDBCrewMember, TMDBVideo,
    TMDBProductionCompany, TMDBMovieMetadata,
)


@pytest.mark.parametrize('value,expected', [(' abc ', 'abc'), ('a  b', 'a  b'), (' ñ ', 'ñ'), ('', ''), ('\t\n', ''), (None, ''), (3, ''), (False, ''), ([], ''), ({}, '')])
def test_text(value, expected):
    assert n.normalize_text(value) == expected
    assert n.normalize_optional_text(value) == (expected or None)
    assert n.normalize_text(value, 'fallback') == (expected or 'fallback')


@pytest.mark.parametrize('value,expected', [(0, 0), (1, 1), (10, 10), (-1, None), (11, None), (True, None), (False, None), (1.0, None), ('1', None), (None, None), ([], None), ({}, None)])
def test_integer(value, expected):
    assert n.normalize_integer(value, 0, 10) == expected
    assert n.normalize_integer(value, 0, 10, default=7) == (7 if expected is None else expected)


@pytest.mark.parametrize('value', [-100, 0, 100, 10**100])
def test_unbounded_integer(value):
    assert n.normalize_integer(value) == value


@pytest.mark.parametrize('value,expected', [(0, 0.0), (10, 10.0), (4.2, 4.2), (-0.1, None), (10.1, None), (True, None), (False, None), ('4', None), (None, None), ([], None), ({}, None), (float('inf'), None), (float('-inf'), None), (float('nan'), None), (10**1000, None)])
def test_float(value, expected):
    result = n.normalize_float(value, 0, 10)
    assert result == expected
    if result is not None:
        assert type(result) is float
    assert n.normalize_float(value, 0, 10, default=7.0) == (7.0 if expected is None else expected)


@pytest.mark.parametrize('value', [-4.5, 0, 100])
def test_unbounded_float(value):
    assert n.normalize_float(value) == float(value)


@pytest.mark.parametrize('value', [True, False, None, 0, 1, 'true', '', [], {}])
@pytest.mark.parametrize('default', [True, False])
def test_boolean(value, default):
    assert n.normalize_boolean(value, default) is (value if type(value) is bool else default)


@pytest.mark.parametrize('value,expected', [('1999-10-15', '1999-10-15'), (' 2000-02-29 ', '2000-02-29'), ('0001-01-01', '0001-01-01'), ('9999-12-31', '9999-12-31'), ('1900-02-29', None), ('2024-02-30', None), ('2024-13-01', None), ('2024-00-01', None), ('0000-01-01', None), ('2024-1-01', None), ('20240101', None), ('2024-01-01T00:00:00', None), ('２０２４-01-01', None), ('', None), (None, None), (123, None)])
def test_date(value, expected):
    assert n.normalize_date(value) == expected


@pytest.mark.parametrize('value,expected', [('2024-01-01T12:00:00Z', '2024-01-01T12:00:00+00:00'), (' 2024-01-01T12:00:00+02:00 ', '2024-01-01T12:00:00+02:00'), ('2024-01-01T12:00:00-05:00', '2024-01-01T12:00:00-05:00'), ('2024-01-01T12:00:00', None), ('2024-01-01', None), ('2024-02-30T12:00:00Z', None), ('bad', None), ('', None), (None, None), (123, None)])
def test_datetime(value, expected):
    assert n.normalize_datetime(value) == expected


@pytest.mark.parametrize('value,expected', [('tt0137523', 'tt0137523'), (' tt12345678 ', 'tt12345678'), ('tt123456', None), ('TT1234567', None), ('tt１２３４５６７', None), ('tt1234567x', None), ('1234567', None), ('', None), (None, None), (123, None)])
def test_imdb_id(value, expected):
    assert n.normalize_imdb_id(value) == expected


@pytest.mark.parametrize('value', ['/abc.jpg', '/Ab_9-2.JPEG', '/a.png', '/a.webp', '/a.svg'])
def test_valid_image_path(value):
    assert n.normalize_image_path(' '+value+' ') == value


@pytest.mark.parametrize('value', [None, 12, '', 'abc.jpg', '//abc.jpg', '/a/b.jpg', '/../a.jpg', '/a%2Fb.jpg', '/a.jpg?x=1', '/a.jpg#x', '/a\\b.jpg', 'https://example.com/a.jpg', '/a.gif', '/a.exe', '/é.jpg', '/a..jpg'])
def test_invalid_image_path(value):
    assert n.normalize_image_path(value) is None


@pytest.mark.parametrize('value', [None, '', 1, True, {}, (), ({'id': 1},)])
def test_invalid_object_list(value):
    assert n.normalize_object_list(value) == []


def test_object_list_filters_non_objects():
    assert n.normalize_object_list([None, {'id': 1}, [], {}, 0]) == [{'id': 1}, {}]


COLLECTION_NORMALIZERS = (n.normalize_genres, n.normalize_cast, n.normalize_crew, n.normalize_videos, n.normalize_production_companies)


@pytest.mark.parametrize('normalize', COLLECTION_NORMALIZERS)
@pytest.mark.parametrize('value', [None, '', 1, {}, (), [], [None, 1, 'bad', {}]])
def test_empty_or_invalid_collection(normalize, value):
    assert normalize(value) == ()


@pytest.mark.parametrize('normalize', [n.normalize_genres, n.normalize_cast, n.normalize_crew, n.normalize_production_companies])
@pytest.mark.parametrize('bad_id', [None, 0, -1, True, 1.0, '1'])
def test_invalid_collection_id(normalize, bad_id):
    assert normalize([{'id': bad_id, 'name': 'Valid'}]) == ()


@pytest.mark.parametrize('normalize', [n.normalize_genres, n.normalize_cast, n.normalize_crew, n.normalize_production_companies])
@pytest.mark.parametrize('bad_name', [None, '', '  ', 123])
def test_invalid_collection_name(normalize, bad_name):
    assert normalize([{'id': 1, 'name': bad_name}]) == ()


def test_genres_keep_first_valid_id_and_order():
    assert n.normalize_genres([{'id': 2, 'name': ' B '}, {'id': 1, 'name': 'A'}, {'id': 2, 'name': 'Other'}]) == (TMDBGenre(2, 'B'), TMDBGenre(1, 'A'))


def test_cast_order_and_distinct_characters():
    data = [{'id': 1, 'name': ' A ', 'character': 'X', 'order': 3, 'profile_path': '/a.jpg'}, {'id': 2, 'name': 'B', 'order': 0}, {'id': 1, 'name': 'Duplicate', 'character': 'X', 'order': 1}, {'id': 1, 'name': 'A', 'character': 'Y', 'order': 2}]
    assert n.normalize_cast(data) == (TMDBCastMember(2, 'B', order=0), TMDBCastMember(1, 'A', 'Y', order=2), TMDBCastMember(1, 'A', 'X', '/a.jpg', 3))


@pytest.mark.parametrize('bad_order', [None, -1, True, '2', 2.0])
def test_cast_fallback_order(bad_order):
    assert n.normalize_cast([{'id': 1, 'name': 'A'}, {'id': 2, 'name': 'B', 'order': bad_order}])[1].order == 1


def test_cast_sort_is_stable():
    assert [m.person_id for m in n.normalize_cast([{'id': 2, 'name': 'B', 'order': 1}, {'id': 1, 'name': 'A', 'order': 1}])] == [2, 1]


def test_crew_deduplicates_case_insensitive_credits():
    data = [{'id': 1, 'name': ' A ', 'job': ' Director ', 'department': 'Directing', 'profile_path': '/a.jpg'}, {'id': 1, 'name': 'A', 'job': 'director', 'department': 'DIRECTING'}, {'id': 1, 'name': 'A', 'job': 'Writer', 'department': 'Writing'}, {'id': 2, 'name': 'B'}]
    assert n.normalize_crew(data) == (TMDBCrewMember(1, 'A', 'Director', 'Directing', '/a.jpg'), TMDBCrewMember(1, 'A', 'Writer', 'Writing'), TMDBCrewMember(2, 'B'))


VIDEO = {'id': 'v1', 'key': 'example1234', 'name': 'Trailer', 'site': 'YouTube', 'type': 'Trailer'}


@pytest.mark.parametrize('field', list(VIDEO))
@pytest.mark.parametrize('value', [None, '', '  ', 123])
def test_video_required_fields(field, value):
    assert n.normalize_videos([{**VIDEO, field: value}]) == ()


def test_video_normalization_and_deduplication():
    raw = {**VIDEO, 'official': True, 'iso_639_1': ' en ', 'published_at': '2024-01-01T00:00:00Z'}
    assert n.normalize_videos([raw, {**raw, 'name': 'Duplicate'}]) == (TMDBVideo('v1', 'example1234', 'Trailer', 'YouTube', 'Trailer', True, 'en', '2024-01-01T00:00:00+00:00'),)


def test_video_optional_fields_and_unsupported_site():
    assert n.normalize_videos([{**VIDEO, 'site': 'Vimeo', 'official': 1, 'published_at': 'bad'}]) == (TMDBVideo('v1', 'example1234', 'Trailer', 'Vimeo', 'Trailer'),)


def test_companies_preserve_first_valid_id():
    assert n.normalize_production_companies([{'id': 1, 'name': ' A ', 'origin_country': ' US ', 'logo_path': '/a.svg'}, {'id': 1, 'name': 'Other'}, {'id': 2, 'name': 'B', 'logo_path': 'bad'}]) == (TMDBProductionCompany(1, 'A', 'US', '/a.svg'), TMDBProductionCompany(2, 'B'))


@pytest.mark.parametrize('data', [None, [], '', 1, True])
def test_invalid_root(data):
    with pytest.raises(TMDBResponseError, match='JSON object'):
        n.normalize_movie_metadata(data)


@pytest.mark.parametrize('value', [None, 0, -1, True, False, 1.0, '550', [], {}])
def test_invalid_movie_id(value):
    with pytest.raises(TMDBResponseError, match='invalid TMDB ID'):
        n.normalize_movie_metadata({'id': value, 'title': 'Movie'})


@pytest.mark.parametrize('value', [0, -1, True, 1.0, '550', [], {}])
def test_invalid_expected_id(value):
    with pytest.raises(ValueError, match='positive integer'):
        n.normalize_movie_metadata({'id': 550, 'title': 'Movie'}, expected_tmdb_id=value)


@pytest.mark.parametrize('language', [None, '', '  ', 1, True, []])
def test_invalid_language(language):
    with pytest.raises(ValueError, match='Language'):
        n.normalize_movie_metadata({'id': 550, 'title': 'Movie'}, language=language)


def test_unsuccessful_response():
    with pytest.raises(TMDBResponseError, match='unsuccessful'):
        n.normalize_movie_metadata({'id': 550, 'title': 'Movie', 'success': False})


def test_mismatched_movie_id():
    with pytest.raises(TMDBResponseError, match='does not match'):
        n.normalize_movie_metadata({'id': 550, 'title': 'Movie'}, expected_tmdb_id=551)


@pytest.mark.parametrize('title', [None, '', '  ', 123])
def test_title_fallback(title):
    assert n.normalize_movie_metadata({'id': 550, 'title': title, 'original_title': ' Original '}).title == 'Original'


@pytest.mark.parametrize('title', [None, '', '  ', 123])
def test_missing_title(title):
    with pytest.raises(TMDBResponseError, match='valid title'):
        n.normalize_movie_metadata({'id': 550, 'title': title})


def test_minimal_movie():
    assert n.normalize_movie_metadata({'id': 550, 'title': 'Movie'}) == TMDBMovieMetadata(550, 'Movie')


@pytest.mark.parametrize('value', [None, [], '', 1, True])
def test_malformed_nested_objects(value):
    movie = n.normalize_movie_metadata({'id': 550, 'title': 'Movie', 'credits': value, 'videos': value})
    assert movie.cast == movie.crew == movie.videos == ()


@pytest.mark.parametrize('field,value,expected', [('runtime', 0, None), ('runtime', -1, None), ('runtime', 139, 139), ('budget', 0, None), ('budget', 100, 100), ('revenue', 0, None), ('revenue', 100, 100), ('vote_average', 0, 0.0), ('vote_average', 10, 10.0), ('vote_average', 11, None), ('vote_average', float('nan'), None), ('vote_count', -1, 0), ('vote_count', 12, 12), ('vote_count', True, 0), ('popularity', -1, None), ('popularity', 4.2, 4.2), ('adult', True, True), ('adult', 'true', False), ('release_date', '2024-02-30', None), ('poster_path', 'https://example.com/a.jpg', None), ('imdb_id', 'bad', None), ('overview', ' text ', 'text'), ('tagline', None, ''), ('original_language', ' en ', 'en'), ('status', ' Released ', 'Released')])
def test_movie_field_normalization(field, value, expected):
    movie = n.normalize_movie_metadata({'id': 550, 'title': 'Movie', field: value})
    assert getattr(movie, field) == expected


def test_complete_movie_and_input_preservation():
    raw = {'id': 550, 'title': ' Movie ', 'original_title': ' Original ', 'release_date': '1999-10-15', 'runtime': 139, 'imdb_id': 'tt0137523', 'poster_path': '/poster.jpg', 'backdrop_path': '/backdrop.jpg', 'genres': [{'id': 18, 'name': 'Drama'}], 'credits': {'cast': [{'id': 1, 'name': 'Actor'}], 'crew': [{'id': 2, 'name': 'Director', 'job': 'Director'}]}, 'videos': {'results': [VIDEO.copy()]}, 'production_companies': [{'id': 3, 'name': 'Studio'}]}
    original = deepcopy(raw)
    movie = n.normalize_movie_metadata(raw, language=' es-ES ', expected_tmdb_id=550)
    assert movie == TMDBMovieMetadata(550, 'Movie', original_title='Original', release_date='1999-10-15', runtime=139, imdb_id='tt0137523', poster_path='/poster.jpg', backdrop_path='/backdrop.jpg', language='es-ES', genres=(TMDBGenre(18, 'Drama'),), cast=(TMDBCastMember(1, 'Actor'),), crew=(TMDBCrewMember(2, 'Director', job='Director'),), videos=(TMDBVideo('v1', 'example1234', 'Trailer', 'YouTube', 'Trailer'),), production_companies=(TMDBProductionCompany(3, 'Studio'),))
    assert raw == original
    assert json.loads(json.dumps(movie.to_dict()))['tmdb_id'] == 550
    assert movie.trailer_url == 'https://www.youtube.com/watch?v=example1234'
