# ============================================================
# FRAMEO — Intelligent Movie Discovery Platform
# Developed by CntrlZ
# ============================================================

"""Tests for reproducible and isolated evaluation data splits."""

from contextlib import closing

import numpy as np
import pandas as pd
import pytest
from pandas.testing import assert_frame_equal

from frameo.evaluation.split import (
    validate_split_parameters,
    validate_ratings_dataframe,
    split_ratings,
    validate_split,
    get_split_stats,
    prepare_evaluation_datasets,
    create_training_database,
)
from frameo.storage.database import get_connection


@pytest.fixture
def ratings():
    """Include users with long, short and minimal histories."""
    return pd.DataFrame([
        (user, movie, 0.5 * (1 + (movie + user) % 10),
         pd.Timestamp('2020-01-01', tz='UTC') + pd.Timedelta(days=movie))
        for user, count in [(1, 10), (2, 5), (3, 3), (4, 1)]
        for movie in range(1, count + 1)
    ], columns=['user_id', 'movie_id', 'rating', 'rated_at'])


@pytest.fixture
def datasets(ratings):
    ids = list(range(1, 12))
    return {
        'ratings': ratings,
        'movies': pd.DataFrame({
            'movie_id': ids,
            'title': [f'Movie {i}' for i in ids],
            'original_title': [f'Movie {i} (2000)' for i in ids],
            'release_year': pd.array([2000] * len(ids), dtype='Int64'),
            'genres': ['Action|Drama'] * len(ids),
        }),
        'links': pd.DataFrame({
            'movie_id': ids,
            'imdb_id': [f'tt{i:07d}' for i in ids],
            'tmdb_id': pd.array(ids, dtype='Int64'),
        }),
        'tags': pd.DataFrame({
            'user_id': [1, 99], 'movie_id': [1, 11],
            'tag': ['space', 'future'], 'original_tag': ['Space', 'Future'],
            'tagged_at': pd.to_datetime(['2020-01-01', '2020-01-02'], utc=True),
        }),
    }


def pairs(frame):
    return set(zip(frame['user_id'], frame['movie_id']))


@pytest.mark.parametrize('size', [0.01, 0.2, 0.5, 0.99])
def test_valid_parameters(size):
    validate_split_parameters(size, 42, 3)


@pytest.mark.parametrize('size', [0, 1, -0.1, 1.1, float('nan'), float('inf'), -float('inf'), True, '0.2', None])
def test_invalid_test_size(size):
    with pytest.raises(ValueError, match='Test size'):
        validate_split_parameters(size, 42, 3)


@pytest.mark.parametrize('seed', [-1, 1.5, True, '42', None])
def test_invalid_random_state(seed):
    with pytest.raises(ValueError, match='Random state'):
        validate_split_parameters(0.2, seed, 3)


@pytest.mark.parametrize('minimum', [0, -1, 1.5, True, '3', None])
def test_invalid_minimum(minimum):
    with pytest.raises(ValueError, match='Minimum training ratings'):
        validate_split_parameters(0.2, 42, minimum)


def test_valid_ratings(ratings):
    validate_ratings_dataframe(ratings)


@pytest.mark.parametrize('value', [None, [], {}, 'ratings'])
def test_invalid_dataframe(value):
    with pytest.raises(ValueError, match='DataFrame'):
        validate_ratings_dataframe(value)


@pytest.mark.parametrize('column', ['user_id', 'movie_id', 'rating', 'rated_at'])
def test_missing_columns(ratings, column):
    with pytest.raises(ValueError, match='Missing rating columns'):
        validate_ratings_dataframe(ratings.drop(columns=column))


def test_empty_ratings(ratings):
    with pytest.raises(ValueError, match='cannot be empty'):
        validate_ratings_dataframe(ratings.iloc[:0])


@pytest.mark.parametrize('column', ['user_id', 'movie_id', 'rating', 'rated_at'])
def test_missing_values(ratings, column):
    ratings[column] = ratings[column].mask(ratings.index == 0)
    with pytest.raises(ValueError, match='missing values'):
        validate_ratings_dataframe(ratings)


def test_duplicate_ratings(ratings):
    duplicated = pd.concat([ratings, ratings.iloc[:1]], ignore_index=True)
    with pytest.raises(ValueError, match='Duplicate user-movie'):
        validate_ratings_dataframe(duplicated)


@pytest.mark.parametrize('column', ['user_id', 'movie_id'])
@pytest.mark.parametrize('dtype', ['float64', 'str', 'bool'])
def test_invalid_identifier_dtype(ratings, column, dtype):
    # Isolate dtype validation from duplicate-pair validation.
    ratings = ratings.iloc[:1].copy()
    ratings[column] = ratings[column].astype(dtype)
    with pytest.raises(ValueError, match='integer values'):
        validate_ratings_dataframe(ratings)


@pytest.mark.parametrize('column', ['user_id', 'movie_id'])
@pytest.mark.parametrize('value', [0, -1])
def test_nonpositive_identifier(ratings, column, value):
    ratings.loc[0, column] = value
    with pytest.raises(ValueError, match='positive values'):
        validate_ratings_dataframe(ratings)


@pytest.mark.parametrize('value, message', [(0, 'between'), (5.5, 'between'), (2.25, 'increments'), (float('inf'), 'finite'), (-float('inf'), 'finite')])
def test_invalid_rating_values(ratings, value, message):
    ratings.loc[0, 'rating'] = value
    with pytest.raises(ValueError, match=message):
        validate_ratings_dataframe(ratings)


@pytest.mark.parametrize('dtype', ['str', 'bool'])
def test_invalid_rating_dtype(ratings, dtype):
    ratings['rating'] = ratings['rating'].astype(dtype)
    with pytest.raises(ValueError, match='numeric values'):
        validate_ratings_dataframe(ratings)


def test_rating_boundaries(ratings):
    ratings.loc[0, 'rating'] = 0.5
    ratings.loc[1, 'rating'] = 5.0
    validate_ratings_dataframe(ratings)


def test_default_split_counts(ratings):
    train, test = split_ratings(ratings)
    assert len(train) == 16
    assert len(test) == 3
    assert test.groupby('user_id').size().to_dict() == {1: 2, 2: 1}


def test_split_no_overlap(ratings):
    train, test = split_ratings(ratings)
    assert pairs(train).isdisjoint(pairs(test))
    assert pairs(train) | pairs(test) == pairs(ratings)


def test_split_preserves_records(ratings):
    train, test = split_ratings(ratings)
    reconstructed = pd.concat([train, test]).sort_values(['user_id', 'movie_id']).reset_index(drop=True)
    assert_frame_equal(reconstructed, ratings)


def test_split_reproducible(ratings):
    first = split_ratings(ratings, random_state=42)
    second = split_ratings(ratings, random_state=42)
    for a, b in zip(first, second):
        assert_frame_equal(a, b)


def test_split_independent_of_input_order(ratings):
    shuffled = ratings.sample(frac=1, random_state=7)
    for a, b in zip(split_ratings(ratings), split_ratings(shuffled)):
        assert_frame_equal(a, b)


def test_split_does_not_mutate_input(ratings):
    before = ratings.copy(deep=True)
    train, test = split_ratings(ratings)
    train.loc[0, 'rating'] = 5.0
    test.loc[0, 'rating'] = 0.5
    assert_frame_equal(ratings, before)


@pytest.mark.parametrize('size, expected', [(0.01, 2), (0.2, 3), (0.5, 7), (0.99, 9)])
def test_split_fraction_and_minimum(ratings, size, expected):
    train, test = split_ratings(ratings, test_size=size)
    assert len(test) == expected
    assert all(train.groupby('user_id').size()[u] >= 3 for u in test['user_id'].unique())


def test_custom_minimum(ratings):
    train, test = split_ratings(ratings, min_train_ratings=5)
    assert set(test['user_id']) == {1}
    assert len(test) == 2
    assert len(train) == 17


def test_no_eligible_test_users(ratings):
    train, test = split_ratings(ratings, min_train_ratings=10)
    assert_frame_equal(train, ratings)
    assert_frame_equal(test, ratings.iloc[:0].reset_index(drop=True))


def test_valid_split(ratings):
    train, test = split_ratings(ratings)
    validate_split(ratings, train, test)


def test_validate_split_rejects_bad_minimum(ratings):
    train, test = split_ratings(ratings)
    with pytest.raises(ValueError, match='Minimum training ratings'):
        validate_split(ratings, train, test, min_train_ratings=0)


def test_validate_split_rejects_non_dataframe(ratings):
    train, _ = split_ratings(ratings)
    with pytest.raises(ValueError, match='Test ratings must be'):
        validate_split(ratings, train, None)


def test_validate_split_rejects_schema_change(ratings):
    train, test = split_ratings(ratings)
    with pytest.raises(ValueError, match='original schema'):
        validate_split(ratings, train, test.drop(columns='rated_at'))


def test_validate_split_rejects_lost_records(ratings):
    train, test = split_ratings(ratings)
    with pytest.raises(ValueError, match='record counts'):
        validate_split(ratings, train, test.iloc[1:])


def test_validate_split_rejects_overlap(ratings):
    train, test = split_ratings(ratings)
    test = pd.concat([train.iloc[:1], test.iloc[1:]], ignore_index=True)
    with pytest.raises(ValueError, match='Data leakage'):
        validate_split(ratings, train, test)


def test_validate_split_rejects_added_pairs(ratings):
    train, test = split_ratings(ratings)
    test.loc[0, 'movie_id'] = 999
    with pytest.raises(ValueError, match='preserve all original ratings'):
        validate_split(ratings, train, test)


def test_validate_split_rejects_modified_rating(ratings):
    train, test = split_ratings(ratings)
    test.loc[0, 'rating'] = 5.0 if test.loc[0, 'rating'] != 5.0 else 0.5
    with pytest.raises(ValueError, match='modifies original rating records'):
        validate_split(ratings, train, test)


def test_validate_split_rejects_test_only_user(ratings):
    train = ratings[ratings['user_id'] != 4].copy()
    test = ratings[ratings['user_id'] == 4].copy()
    with pytest.raises(ValueError, match='Test users must also exist'):
        validate_split(ratings, train, test)


def test_validate_split_rejects_insufficient_history(ratings):
    train, test = split_ratings(ratings)
    with pytest.raises(ValueError, match='insufficient training ratings'):
        validate_split(ratings, train, test, min_train_ratings=5)


def test_split_stats(ratings):
    train, test = split_ratings(ratings)
    stats = get_split_stats(train, test)
    assert stats['total_ratings'] == 19
    assert stats['train_ratings'] == 16
    assert stats['test_ratings'] == 3
    assert stats['train_percent'] == pytest.approx(84.2105)
    assert stats['test_percent'] == pytest.approx(15.7895)
    assert stats['train_users'] == 4
    assert stats['test_users'] == 2
    assert stats['test_only_users'] == 0
    assert stats['overlapping_ratings'] == 0
    assert stats['min_train_ratings_per_user'] == 1
    assert stats['train_average_rating'] == round(float(train.rating.mean()), 4)
    assert stats['test_average_rating'] == round(float(test.rating.mean()), 4)
    assert stats['train_movies'] == train.movie_id.nunique()
    assert stats['test_movies'] == test.movie_id.nunique()
    assert stats['test_only_movies'] == len(set(test.movie_id) - set(train.movie_id))


def test_stats_empty_partitions(ratings):
    empty = ratings.iloc[:0]
    stats = get_split_stats(empty, empty)
    assert stats['total_ratings'] == 0
    assert stats['train_percent'] == stats['test_percent'] == 0.0
    assert stats['min_train_ratings_per_user'] == 0
    assert stats['train_average_rating'] is None
    assert stats['test_average_rating'] is None


def test_stats_detects_overlap(ratings):
    assert get_split_stats(ratings, ratings)['overlapping_ratings'] == len(ratings)


def test_prepare_datasets(datasets):
    training, test = prepare_evaluation_datasets(datasets)
    assert set(training) == set(datasets)
    assert training['tags'].empty
    assert_frame_equal(training['tags'], datasets['tags'].iloc[:0])
    for name in ['movies', 'links']:
        assert_frame_equal(training[name], datasets[name])
    assert pairs(training['ratings']).isdisjoint(pairs(test))
    assert len(training['ratings']) + len(test) == len(datasets['ratings'])


def test_prepare_datasets_independent_copies(datasets):
    before = {name: frame.copy(deep=True) for name, frame in datasets.items()}
    training, test = prepare_evaluation_datasets(datasets)
    training['movies'].loc[0, 'title'] = 'Changed'
    training['links'].loc[0, 'tmdb_id'] = 999
    training['ratings'].loc[0, 'rating'] = 5.0
    test.loc[0, 'rating'] = 0.5
    for name in datasets:
        assert_frame_equal(datasets[name], before[name])


@pytest.mark.parametrize('name', ['movies', 'ratings', 'tags', 'links'])
def test_prepare_missing_dataset(datasets, name):
    del datasets[name]
    with pytest.raises(ValueError, match='Missing required datasets'):
        prepare_evaluation_datasets(datasets)


@pytest.mark.parametrize('name', ['movies', 'ratings', 'tags', 'links'])
def test_prepare_invalid_dataset(datasets, name):
    datasets[name] = None
    with pytest.raises(ValueError, match='must be a DataFrame'):
        prepare_evaluation_datasets(datasets)


def test_prepare_invalid_container():
    with pytest.raises(ValueError, match='dictionary'):
        prepare_evaluation_datasets([])


def test_training_database_isolation(datasets, tmp_path):
    path = tmp_path / 'training.db'
    expected, expected_test = prepare_evaluation_datasets(datasets)
    actual_path, test, stats = create_training_database(datasets, path)
    assert actual_path == path
    assert path.is_file()
    assert_frame_equal(test, expected_test)
    assert stats['excluded_tags'] == 2
    assert stats['training_tags'] == 0
    assert stats['train_ratings'] == len(expected['ratings'])
    with closing(get_connection(path)) as connection:
        rows = connection.execute('SELECT user_id, movie_id, rating FROM ratings').fetchall()
        assert {tuple(row) for row in rows} == set(expected['ratings'][['user_id', 'movie_id', 'rating']].itertuples(index=False, name=None))
        assert {(row[0], row[1]) for row in rows}.isdisjoint(pairs(test))
        assert connection.execute('SELECT COUNT(*) FROM tags').fetchone()[0] == 0
        assert {row[0] for row in connection.execute('SELECT user_id FROM users')} == set(expected['ratings']['user_id'])
        assert connection.execute('SELECT COUNT(*) FROM movies').fetchone()[0] == len(datasets['movies'])
        assert connection.execute('SELECT COUNT(*) FROM links').fetchone()[0] == len(datasets['links'])
        assert connection.execute('PRAGMA foreign_key_check').fetchall() == []
        assert connection.execute('PRAGMA integrity_check').fetchone()[0] == 'ok'


def test_training_database_refuses_overwrite(datasets, tmp_path):
    path = tmp_path / 'existing.db'
    path.write_bytes(b'original content')
    with pytest.raises(FileExistsError, match='already exists'):
        create_training_database(datasets, path)
    assert path.read_bytes() == b'original content'


def test_training_database_rejects_empty_test(datasets, tmp_path):
    path = tmp_path / 'training.db'
    with pytest.raises(ValueError, match='No test ratings'):
        create_training_database(datasets, path, min_train_ratings=10)
    assert not path.exists()
