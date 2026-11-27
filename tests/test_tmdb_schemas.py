# ============================================================
# FRAMEO — Intelligent Movie Discovery Platform
# Developed by CntrlZ
# ============================================================

"""Unit tests for standardized TMDB metadata models."""

import json
from dataclasses import FrozenInstanceError, fields, is_dataclass, replace

import pytest

from frameo.integrations.tmdb.schemas import (
    TMDBGenre, TMDBCastMember, TMDBCrewMember, TMDBVideo,
    TMDBProductionCompany, TMDBMovieMetadata,
)


def video(**kwargs):
    """Build a synthetic video without external dependencies."""
    return replace(TMDBVideo('v1', 'example1234', 'Example', 'YouTube', 'Trailer'), **kwargs)


MODELS = (
    TMDBGenre(18, 'Drama'),
    TMDBCastMember(1, 'Actor'),
    TMDBCrewMember(2, 'Director'),
    video(),
    TMDBProductionCompany(3, 'Studio'),
    TMDBMovieMetadata(550, 'Example Movie'),
)


@pytest.mark.parametrize('model', MODELS, ids=lambda m: type(m).__name__)
def test_dataclass(model):
    assert is_dataclass(model)


@pytest.mark.parametrize('model', MODELS, ids=lambda m: type(m).__name__)
def test_slots(model):
    assert not hasattr(model, '__dict__')


@pytest.mark.parametrize('model,field_name', [(m, f.name) for m in MODELS for f in fields(m)])
def test_frozen_fields(model, field_name):
    with pytest.raises(FrozenInstanceError):
        setattr(model, field_name, getattr(model, field_name))


@pytest.mark.parametrize('model', MODELS, ids=lambda m: type(m).__name__)
def test_value_equality(model):
    assert replace(model) == model
    assert replace(model) is not model
    assert hash(replace(model)) == hash(model)


@pytest.mark.parametrize('model,expected', [
    (MODELS[0], {'genre_id': 18, 'name': 'Drama'}),
    (MODELS[1], {'person_id': 1, 'name': 'Actor', 'character': '', 'profile_path': None, 'order': 0}),
    (MODELS[2], {'person_id': 2, 'name': 'Director', 'job': '', 'department': '', 'profile_path': None}),
    (MODELS[3], {'video_id': 'v1', 'key': 'example1234', 'name': 'Example', 'site': 'YouTube', 'video_type': 'Trailer', 'official': False, 'language': None, 'published_at': None}),
    (MODELS[4], {'company_id': 3, 'name': 'Studio', 'origin_country': None, 'logo_path': None}),
])
def test_nested_model_fields(model, expected):
    assert {f.name: getattr(model, f.name) for f in fields(model)} == expected


@pytest.mark.parametrize('name,expected', list({
    'tmdb_id': 550, 'title': 'Example Movie', 'original_title': '', 'overview': '',
    'tagline': '', 'imdb_id': None, 'release_date': None, 'runtime': None,
    'original_language': None, 'status': None, 'poster_path': None, 'backdrop_path': None,
    'vote_average': None, 'vote_count': 0, 'popularity': None, 'budget': None,
    'revenue': None, 'adult': False, 'language': 'en-US', 'genres': (), 'cast': (),
    'crew': (), 'videos': (), 'production_companies': (),
}.items()))
def test_movie_defaults(name, expected):
    assert getattr(MODELS[5], name) == expected


@pytest.mark.parametrize('date,expected', [
    ('1999-10-15', 1999), ('2026-01-01', 2026), ('0001-01-01', 1),
    ('2000-02-29', 2000), (None, None), ('', None), ('99', None),
    ('abcd-01-01', None), ('0000-01-01', None), ('-001-01-01', None),
    ('２０２４-01-01', None), ('٢٠٢٤-01-01', None), (' 999-01-01', None),
])
def test_release_year(date, expected):
    assert replace(MODELS[5], release_date=date).release_year == expected


def test_genre_names_preserve_order():
    movie = replace(MODELS[5], genres=(TMDBGenre(53, 'Thriller'), TMDBGenre(18, 'Drama')))
    assert movie.genre_names == ('Thriller', 'Drama')


def test_empty_genres():
    assert MODELS[5].genre_names == ()


@pytest.mark.parametrize('job,expected', [('Director', True), ('director', True), ('DIRECTOR', True), ('Assistant Director', False), ('Writer', False), ('', False)])
def test_director_filter(job, expected):
    member = TMDBCrewMember(1, 'Person', job=job)
    movie = replace(MODELS[5], crew=(member,))
    assert movie.directors == ((member,) if expected else ())


def test_director_names_deduplicate_in_source_order():
    crew = (TMDBCrewMember(1, 'B', job='Director'), TMDBCrewMember(2, 'A', job='Director'), TMDBCrewMember(1, 'B', job='director'), TMDBCrewMember(3, 'C', job='Writer'))
    movie = replace(MODELS[5], crew=crew)
    assert movie.directors == crew[:3]
    assert movie.director_names == ('B', 'A')


def test_empty_directors():
    assert MODELS[5].directors == MODELS[5].director_names == ()


@pytest.mark.parametrize('field_name,property_name', [('poster_path', 'has_poster'), ('backdrop_path', 'has_backdrop')])
@pytest.mark.parametrize('path,expected', [(None, False), ('', False), ('/example.jpg', True)])
def test_image_availability(field_name, property_name, path, expected):
    assert getattr(replace(MODELS[5], **{field_name: path}), property_name) is expected


@pytest.mark.parametrize('site', ['YouTube', 'youtube', 'YOUTUBE', 'Youtube'])
@pytest.mark.parametrize('key', ['example1234', 'a-b_c123456', 'ABC123'])
def test_youtube_url(site, key):
    assert video(site=site, key=key).youtube_url == f'https://www.youtube.com/watch?v={key}'


@pytest.mark.parametrize('site', ['Vimeo', '', 'Other', 'YouTube.com'])
def test_unsupported_video_site(site):
    assert video(site=site).youtube_url is None


@pytest.mark.parametrize('key', ['', 'a b', 'a&b', 'a?b', 'a/b', 'a#b', 'a=b', 'a.b', 'a%20b', 'ábc', '１２３', 'abc\n', 'abc\\def', '<script>'])
def test_invalid_video_key(key):
    assert video(key=key).youtube_url is None


@pytest.mark.parametrize('kind,expected', [('Trailer', True), ('TRAILER', True), ('trailer', True), ('Teaser', False), ('Clip', False), ('', False)])
def test_trailer_filter(kind, expected):
    item = video(video_type=kind)
    assert replace(MODELS[5], videos=(item,)).trailers == ((item,) if expected else ())


@pytest.mark.parametrize('videos,selected', [
    ((), None),
    ((video(site='Vimeo'),), None),
    ((video(key='bad&key'),), None),
    ((video(video_type='Teaser'),), None),
    ((video(),), 0),
    ((video(), video(video_id='v2', official=True)), 1),
    ((video(official=True), video(video_id='v2', official=True)), 0),
    ((video(), video(video_id='v2')), 0),
    ((video(official=True, site='Vimeo'), video(video_id='v2')), 1),
    ((video(official=True, key=''), video(video_id='v2')), 1),
    ((video(official=True, video_type='Teaser'), video(video_id='v2')), 1),
])
def test_preferred_trailer(videos, selected):
    movie = replace(MODELS[5], videos=videos)
    expected = None if selected is None else videos[selected]
    assert movie.preferred_trailer is expected
    assert movie.trailer_url == (None if expected is None else expected.youtube_url)


@pytest.fixture
def full_movie():
    return replace(MODELS[5], release_date='1999-10-15', runtime=139,
                   genres=(MODELS[0],), cast=(MODELS[1],), crew=(MODELS[2],),
                   videos=(MODELS[3],), production_companies=(MODELS[4],))


@pytest.mark.parametrize('field_name,model', list(zip(('genres', 'cast', 'crew', 'videos', 'production_companies'), MODELS[:5])))
def test_nested_serialization(full_movie, field_name, model):
    result = full_movie.to_dict()[field_name]
    assert isinstance(result, tuple)
    assert result == ({f.name: getattr(model, f.name) for f in fields(model)},)


def test_serialization_contains_all_fields(full_movie):
    assert set(full_movie.to_dict()) == {f.name for f in fields(full_movie)}


def test_serialization_is_independent(full_movie):
    data = full_movie.to_dict()
    data['title'] = 'Changed'
    data['genres'][0]['name'] = 'Changed'
    assert full_movie.title == 'Example Movie'
    assert full_movie.genres[0].name == 'Drama'
    assert full_movie.to_dict()['genres'][0]['name'] == 'Drama'


def test_json_serialization(full_movie):
    data = json.loads(json.dumps(full_movie.to_dict()))
    assert data['tmdb_id'] == 550
    assert data['genres'] == [{'genre_id': 18, 'name': 'Drama'}]
    assert data['poster_path'] is None
    assert data['runtime'] == 139


def test_movie_optional_values_preserved():
    movie = replace(MODELS[5], vote_average=0.0, budget=0, revenue=0, adult=True, language='es-ES')
    assert movie.vote_average == 0.0
    assert movie.budget == movie.revenue == 0
    assert movie.adult is True
    assert movie.language == 'es-ES'
