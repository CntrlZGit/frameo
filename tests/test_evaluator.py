# ============================================================
# FRAMEO — Intelligent Movie Discovery Platform
# Developed by CntrlZ
# ============================================================

"""Offline evaluator tests using isolated synthetic SQLite data."""

from contextlib import closing
import math

import numpy as np
import pandas as pd
import pytest
from pandas.testing import assert_frame_equal

from frameo.evaluation.evaluator import (
    ModelEvaluator, RANKING_MODELS, PREDICTION_MODELS,
)
from frameo.storage.loader import load_database
from frameo.storage.database import get_connection


@pytest.fixture
def evaluation_data(tmp_path):
    """Use explicit partitions so expected metrics are independent of RNG."""
    ids = list(range(1, 8))
    profiles = {
        1: {1: 5, 2: 4, 3: 1},
        2: {1: 5, 2: 4, 3: 1, 4: 5, 5: 2},
        3: {1: 5, 2: 4, 3: 1, 4: 4, 5: 3},
        4: {1: 1, 2: 2, 3: 5, 4: 1, 6: 4},
    }
    stamp = pd.Timestamp('2020-01-01', tz='UTC')
    columns = ['user_id', 'movie_id', 'rating', 'rated_at']
    train = pd.DataFrame([
        (u, m, float(r), stamp) for u, p in profiles.items() for m, r in p.items()
    ], columns=columns)
    test = pd.DataFrame([
        (1, 4, 5.0, stamp), (1, 5, 2.0, stamp),
        (2, 6, 4.0, stamp), (3, 6, 3.0, stamp),
        (4, 7, 5.0, stamp),
    ], columns=columns)
    datasets = {
        'ratings': train,
        'movies': pd.DataFrame({
            'movie_id': ids, 'title': [f'Movie {i}' for i in ids],
            'original_title': [f'Movie {i} (2000)' for i in ids],
            'release_year': pd.array([2000] * 7, dtype='Int64'),
            'genres': ['Action', 'Action', 'Comedy', 'Action', 'Drama', 'Comedy', 'Drama'],
        }),
        'links': pd.DataFrame({
            'movie_id': ids, 'imdb_id': [f'tt{i:07d}' for i in ids],
            'tmdb_id': pd.array(ids, dtype='Int64'),
        }),
        'tags': pd.DataFrame({
            'user_id': [1], 'movie_id': [1], 'tag': ['space'],
            'original_tag': ['Space'], 'tagged_at': [stamp],
        }),
    }
    path = tmp_path / 'training.db'
    load_database(datasets, path)
    with closing(get_connection(path)) as connection:
        with connection:
            connection.execute('DELETE FROM tags')
    return path, train, test


@pytest.fixture
def evaluator(evaluation_data):
    path, _, test = evaluation_data
    return ModelEvaluator(path, test, k=2)


@pytest.mark.parametrize('name,value', [
    ('k', 0), ('k', -1), ('k', 101), ('k', True), ('k', 2.5),
    ('relevance_threshold', 0), ('relevance_threshold', 6),
    ('relevance_threshold', float('nan')), ('relevance_threshold', True),
    ('min_votes', -1), ('min_votes', True), ('min_votes', 1.5),
    ('min_support', 0), ('min_support', -1), ('min_support', True),
    ('max_users', 0), ('max_users', -1), ('max_users', True),
    ('random_state', -1), ('random_state', True), ('random_state', 1.5),
    ('hybrid_options', []), ('hybrid_options', 'invalid'),
])
def test_invalid_configuration(evaluation_data, name, value):
    path, _, test = evaluation_data
    with pytest.raises(ValueError):
        ModelEvaluator(path, test, **{name: value})


def test_missing_database(tmp_path, evaluation_data):
    with pytest.raises(FileNotFoundError):
        ModelEvaluator(tmp_path / 'missing.db', evaluation_data[2])


@pytest.mark.parametrize('value', [None, [], {}])
def test_invalid_test_ratings(evaluation_data, value):
    with pytest.raises(ValueError):
        ModelEvaluator(evaluation_data[0], value)


def test_empty_test_ratings(evaluation_data):
    path, _, test = evaluation_data
    with pytest.raises(ValueError, match='empty'):
        ModelEvaluator(path, test.iloc[:0])


@pytest.mark.parametrize('column,value,message', [
    ('user_id', 99, 'does not exist'),
    ('movie_id', 99, 'Unknown test movie'),
    ('movie_id', 1, 'Data leakage'),
])
def test_isolation(evaluation_data, column, value, message):
    path, _, test = evaluation_data
    test = test.iloc[:1].copy()
    test.loc[test.index[0], column] = value
    with pytest.raises(ValueError, match=message):
        ModelEvaluator(path, test)


def test_tags_rejected(evaluation_data):
    path, _, test = evaluation_data
    with closing(get_connection(path)) as connection:
        with connection:
            connection.execute("INSERT INTO tags (user_id, movie_id, tag, original_tag, tagged_at) VALUES (1, 1, 'space', 'Space', '2020-01-01')")
    with pytest.raises(ValueError, match='user-generated tags'):
        ModelEvaluator(path, test)


def test_empty_training_rejected(evaluation_data):
    path, _, test = evaluation_data
    with closing(get_connection(path)) as connection:
        with connection:
            connection.execute('DELETE FROM ratings')
    with pytest.raises(ValueError, match='no ratings'):
        ModelEvaluator(path, test)


def test_configuration_statistics(evaluator):
    stats = evaluator.get_evaluation_stats()
    expected = {'training_ratings': 18, 'total_test_ratings': 5,
                'selected_test_ratings': 5, 'training_users': 4,
                'total_test_users': 4, 'selected_users': 4,
                'users_with_relevant_movies': 3, 'relevant_test_ratings': 3,
                'catalog_movies': 7, 'eligible_movies': 7,
                'overlapping_ratings': 0, 'k': 2}
    for key, value in expected.items():
        assert stats[key] == value


def test_shared_models(evaluator):
    for name in ('popularity_model', 'content_model', 'collaborative_model'):
        assert getattr(evaluator, name) is getattr(evaluator.hybrid_model, name)


def test_input_copy(evaluation_data):
    path, _, test = evaluation_data
    snapshot = test.copy(deep=True)
    model = ModelEvaluator(path, test)
    assert_frame_equal(test, snapshot)
    test.loc[0, 'rating'] = 0.5
    assert model.test_ratings.loc[0, 'rating'] == 5.0


def test_configuration_copy(evaluator):
    weights = evaluator.get_evaluation_stats()['hybrid_weights']
    weights['content'] = 99
    assert evaluator.hybrid_model.weights['content'] != 99


def test_custom_weights(evaluation_data):
    path, _, test = evaluation_data
    model = ModelEvaluator(path, test, hybrid_options={
        'collaborative_weight': 1, 'content_weight': 0, 'popularity_weight': 0})
    assert model.hybrid_model.weights == {'collaborative': 1, 'content': 0, 'popularity': 0}


def test_reproducible_sample(evaluation_data):
    path, _, test = evaluation_data
    first = ModelEvaluator(path, test, max_users=2, random_state=12)
    second = ModelEvaluator(path, test.iloc[::-1], max_users=2, random_state=12)
    assert first.evaluation_user_ids == second.evaluation_user_ids
    assert len(set(first.evaluation_user_ids)) == 2
    assert set(first.evaluation_user_ids) <= {1, 2, 3, 4}


@pytest.mark.parametrize('max_users', [4, 10, None])
def test_all_users(evaluation_data, max_users):
    model = ModelEvaluator(evaluation_data[0], evaluation_data[2], max_users=max_users)
    assert model.evaluation_user_ids == [1, 2, 3, 4]


def test_eligibility_filter(evaluation_data):
    model = ModelEvaluator(evaluation_data[0], evaluation_data[2], min_votes=4)
    assert model.eligible_movie_ids == [1, 2, 3]


def test_relevance_threshold(evaluation_data):
    model = ModelEvaluator(evaluation_data[0], evaluation_data[2], relevance_threshold=5)
    assert model._get_relevant_movies_by_user() == {1: {4}, 2: set(), 3: set(), 4: {7}}


@pytest.mark.parametrize('name', RANKING_MODELS)
@pytest.mark.parametrize('user_id', [1, 2, 3, 4])
def test_ranking_protocol(evaluator, name, user_id):
    result = evaluator._get_recommendations(name, user_id)
    assert len(result) <= 2
    assert len(result) == len(set(result))
    assert set(result).isdisjoint(evaluator.train_profiles[user_id])
    assert set(result) <= set(evaluator.eligible_movie_ids)


@pytest.mark.parametrize('name', RANKING_MODELS)
def test_ranking_metrics(evaluator, name):
    result = evaluator.evaluate_ranking(name)
    assert result['model'] == name
    assert result['total_users'] == 4
    assert result['evaluated_users'] == 3
    assert result['skipped_users'] == 1
    assert result['execution_seconds'] >= 0
    for key in ('precision_at_k', 'recall_at_k', 'ndcg_at_k', 'hit_rate_at_k',
                'catalog_coverage', 'eligible_catalog_coverage'):
        assert 0 <= result[key] <= 1
    assert result['catalog_coverage'] == pytest.approx(result['unique_recommended_movies'] / 7)


@pytest.mark.parametrize('returned,message', [
    ([4, 5, 6], 'exceeds K'), ([4, 4], 'Duplicate'),
    ([1], 'Previously rated'), ([99], 'ineligible'),
])
def test_ranking_protocol_violations(evaluator, monkeypatch, returned, message):
    monkeypatch.setattr(evaluator, '_rank_popularity', lambda profile: returned)
    with pytest.raises(RuntimeError, match=message):
        evaluator._get_recommendations('popularity', 1)


def test_exact_ranking_metrics(evaluator, monkeypatch):
    rankings = {1: [4, 5], 2: [7, 6], 4: []}
    monkeypatch.setattr(evaluator, '_get_recommendations', lambda name, user: rankings[user])
    result = evaluator.evaluate_ranking('hybrid')
    assert result['total_hits'] == 2
    assert result['precision_at_k'] == pytest.approx(1/3)
    assert result['recall_at_k'] == pytest.approx(2/3)
    assert result['hit_rate_at_k'] == pytest.approx(2/3)
    assert result['ndcg_at_k'] == pytest.approx((1 + 1/math.log2(3))/3)
    assert result['users_without_recommendations'] == 1
    assert result['unique_recommended_movies'] == 4


def test_no_eligible_candidates(evaluation_data):
    model = ModelEvaluator(evaluation_data[0], evaluation_data[2], min_votes=100)
    result = model.evaluate_ranking('hybrid')
    assert result['total_hits'] == 0
    assert result['users_without_recommendations'] == 3
    assert result['eligible_catalog_coverage'] == 0


def test_global_mean(evaluator, evaluation_data):
    expected = evaluation_data[1]['rating'].mean()
    assert evaluator._get_predictions('global_mean', 1, [4, 5]) == pytest.approx({4: expected, 5: expected})


def test_user_mean(evaluator):
    assert evaluator._get_predictions('user_mean', 1, [4, 5]) == pytest.approx({4: 10/3, 5: 10/3})


def test_empty_profile_mean_fallback(evaluator):
    assert evaluator._predict_user_mean({}, [4]) == evaluator._predict_global_mean({}, [4])


@pytest.mark.parametrize('name', PREDICTION_MODELS)
def test_prediction_metrics(evaluator, name):
    result = evaluator.evaluate_predictions(name)
    assert result['model'] == name
    assert result['requested_count'] == 5
    assert result['evaluated_users'] == 4
    assert result['execution_seconds'] >= 0
    assert result['prediction_coverage'] == pytest.approx(result['predicted_count']/5)
    for baseline in ('matched_global_mean', 'matched_user_mean'):
        assert result[baseline]['predicted_count'] == result['predicted_count']
        assert result[baseline]['requested_count'] == result['predicted_count']
    if name != 'collaborative':
        assert result['predicted_count'] == 5
    if result['predicted_count']:
        assert 0 <= result['mae'] <= result['rmse'] + 1e-12


def test_matched_baselines(evaluator, monkeypatch, evaluation_data):
    monkeypatch.setattr(evaluator, '_get_predictions', lambda name, user, ids: {4: 4.0} if user == 1 else {})
    result = evaluator.evaluate_predictions('collaborative')
    assert result['predicted_count'] == 1
    assert result['prediction_coverage'] == pytest.approx(0.2)
    assert result['mae'] == result['rmse'] == 1
    assert result['matched_global_mean']['mae'] == pytest.approx(abs(5 - evaluation_data[1]['rating'].mean()))
    assert result['matched_user_mean']['mae'] == pytest.approx(5 - 10/3)


def test_no_predictions(evaluator, monkeypatch):
    monkeypatch.setattr(evaluator, '_get_predictions', lambda *args: {})
    result = evaluator.evaluate_predictions('collaborative')
    assert result['mae'] is None and result['rmse'] is None
    assert result['prediction_coverage'] == 0


def test_unexpected_prediction_ids(evaluator, monkeypatch):
    monkeypatch.setattr(evaluator, '_get_predictions', lambda *args: {99: 4.0})
    with pytest.raises(RuntimeError, match='Unexpected movie IDs'):
        evaluator.evaluate_predictions('collaborative')


@pytest.mark.parametrize('method,model', [('evaluate_ranking', 'hybrid'), ('evaluate_predictions', 'global_mean')])
@pytest.mark.parametrize('interval', [-1, True, 1.5, None])
def test_invalid_progress(evaluator, method, model, interval):
    with pytest.raises(ValueError, match='Progress interval'):
        getattr(evaluator, method)(model, progress_every=interval)


@pytest.mark.parametrize('method', ['evaluate_ranking', 'evaluate_predictions'])
def test_unknown_model(evaluator, method):
    with pytest.raises(ValueError, match='Unknown'):
        getattr(evaluator, method)('invalid')


@pytest.mark.parametrize('method,model', [('evaluate_ranking', 'hybrid'), ('evaluate_predictions', 'global_mean')])
def test_progress(evaluator, capsys, method, model):
    getattr(evaluator, method)(model, progress_every=3)
    output = capsys.readouterr().out
    assert f'[{model}] 3/4 users processed' in output
    assert f'[{model}] 4/4 users processed' in output


def test_complete_evaluation(evaluator):
    result = evaluator.evaluate_all()
    assert set(result['ranking_metrics']) == set(RANKING_MODELS)
    assert set(result['prediction_metrics']) == set(PREDICTION_MODELS)
    assert result['configuration'] == evaluator.get_evaluation_stats()
    assert result['total_execution_seconds'] >= 0


def test_evaluation_preserves_data(evaluator, evaluation_data):
    path, _, test = evaluation_data
    before = path.read_bytes()
    snapshot = test.copy(deep=True)
    evaluator.evaluate_all()
    assert path.read_bytes() == before
    assert_frame_equal(test, snapshot)
