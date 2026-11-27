# ============================================================
# FRAMEO — Intelligent Movie Discovery Platform
# Developed by CntrlZ
# ============================================================

"""Unit tests for recommendation evaluation metrics."""

import math

import numpy as np
import pytest

from frameo.evaluation import metrics as m


@pytest.mark.parametrize('k', [1, 10, 100])
def test_valid_cutoff(k):
    m.validate_k(k)


@pytest.mark.parametrize('k', [0, -1, 1.5, '10', True, None, np.int64(10)])
def test_invalid_cutoff(k):
    with pytest.raises(ValueError, match='positive integer'):
        m.validate_k(k)


@pytest.mark.parametrize('ids', [[1, 2], (1, 2), {1, 2}, np.array([1, 2]), [np.int64(1), 2]])
def test_valid_movie_ids(ids):
    result = m.validate_movie_ids(ids)
    assert set(result) == {1, 2}
    assert all(type(value) is int for value in result)


@pytest.mark.parametrize('ids', [[], (), set(), np.array([], dtype=int)])
def test_empty_movie_ids(ids):
    assert m.validate_movie_ids(ids) == []


@pytest.mark.parametrize('ids', [None, '12', 1, {1: 2}, [[1]], np.array([[1]]), [0], [-1], [1.0], [True], [np.bool_(True)], ['1'], [1, 1]])
def test_invalid_movie_ids(ids):
    with pytest.raises(ValueError):
        m.validate_movie_ids(ids)


@pytest.mark.parametrize('ids', [[3, 1, 2], (3, 1, 2), np.array([3, 1, 2])])
def test_recommendation_order(ids):
    assert m.validate_recommendations(ids) == [3, 1, 2]


@pytest.mark.parametrize('ids', [{1, 2}, {1: 2}, '12', None, [1, 1], [0], np.array([[1]])])
def test_invalid_recommendations(ids):
    with pytest.raises(ValueError):
        m.validate_recommendations(ids)


@pytest.mark.parametrize('values', [[0.5, 3.25, 5], (0.5, 3.25, 5), np.array([0.5, 3.25, 5]), [np.float32(0.5), np.float64(3.25), np.int64(5)]])
def test_valid_rating_values(values):
    result = m.validate_rating_values(values)
    np.testing.assert_array_equal(result, [0.5, 3.25, 5])
    assert result.dtype == np.float64


def test_empty_rating_values():
    assert m.validate_rating_values([]).size == 0


@pytest.mark.parametrize('values', [None, 3, [[3]], [True], [np.bool_(False)], ['3'], [None], [complex(3, 0)], [float('nan')], [float('inf')], [-float('inf')], [0.49], [5.01]])
def test_invalid_rating_values(values):
    with pytest.raises(ValueError):
        m.validate_rating_values(values)


def test_rating_pairs():
    actual, predicted = m.validate_rating_pairs([1, 4], [2.25, 3.75])
    np.testing.assert_array_equal(actual, [1, 4])
    np.testing.assert_array_equal(predicted, [2.25, 3.75])


@pytest.mark.parametrize('actual,predicted', [([], []), ([1], [1, 2]), ([0], [1]), ([1], [6]), ([1], [True])])
def test_invalid_rating_pairs(actual, predicted):
    with pytest.raises(ValueError):
        m.validate_rating_pairs(actual, predicted)


@pytest.mark.parametrize('actual,predicted,mae,rmse', [
    ([1, 5], [1, 5], 0, 0),
    ([1, 4], [2, 2], 1.5, math.sqrt(2.5)),
    ([0.5, 5], [5, 0.5], 4.5, 4.5),
    ([4], [3.75], 0.25, 0.25),
    ([2, 2], [1, 3], 1, 1),
])
def test_prediction_errors(actual, predicted, mae, rmse):
    assert m.mean_absolute_error(actual, predicted) == pytest.approx(mae)
    assert m.root_mean_squared_error(actual, predicted) == pytest.approx(rmse)


@pytest.mark.parametrize('metric', [m.mean_absolute_error, m.root_mean_squared_error])
@pytest.mark.parametrize('actual,predicted', [([], []), ([1], [1, 2]), ([1], [np.nan]), ([6], [1])])
def test_prediction_errors_reject_invalid_inputs(metric, actual, predicted):
    with pytest.raises(ValueError):
        metric(actual, predicted)


@pytest.mark.parametrize('threshold,expected', [(0.5, {1, 2, 3, 4}), (4, {3, 4}), (4.1, {4}), (5, {4})])
def test_relevant_movies(threshold, expected):
    assert m.get_relevant_movies({1: 0.5, 2: 3.5, 3: 4, 4: 5}, threshold) == expected


def test_default_relevance_and_empty_profile():
    assert m.get_relevant_movies({1: 3.5, 2: 4}) == {2}
    assert m.get_relevant_movies({}) == set()


@pytest.mark.parametrize('ratings,threshold', [([], 4), ({0: 4}, 4), ({True: 4}, 4), ({1: '4'}, 4), ({1: 6}, 4), ({1: 4}, 0), ({1: 4}, 6), ({1: 4}, True), ({1: 4}, np.nan)])
def test_invalid_relevance_inputs(ratings, threshold):
    with pytest.raises(ValueError):
        m.get_relevant_movies(ratings, threshold)


RANKING_METRICS = [m.precision_at_k, m.recall_at_k, m.dcg_at_k, m.ndcg_at_k, m.hit_rate_at_k]


@pytest.mark.parametrize('metric', RANKING_METRICS)
@pytest.mark.parametrize('ranked,relevant,k', [([], {1}, 3), ([1], set(), 3), ([2], {1}, 3), ([2, 1], {1}, 1)])
def test_ranking_zero_cases(metric, ranked, relevant, k):
    assert metric(ranked, relevant, k) == 0.0


@pytest.mark.parametrize('metric', RANKING_METRICS + [m.calculate_ranking_metrics])
@pytest.mark.parametrize('ranked,relevant,k', [([1], {1}, 0), ([1, 1], {1}, 1), ({1}, {1}, 1), ([1], [1, 1], 1), ([1], {0}, 1)])
def test_invalid_ranking_inputs(metric, ranked, relevant, k):
    with pytest.raises(ValueError):
        metric(ranked, relevant, k)


def test_precision_penalizes_missing_positions():
    assert m.precision_at_k([1, 2], {1, 2}, 5) == pytest.approx(0.4)


def test_recall_uses_all_relevant_movies():
    assert m.recall_at_k([1, 2, 3], {1, 2, 3, 4}, 2) == pytest.approx(0.5)


def test_binary_dcg():
    assert m.dcg_at_k([1, 2, 3, 4, 5], {1, 3, 5, 6}, 5) == pytest.approx(1 + 1 / math.log2(4) + 1 / math.log2(6))


def test_ndcg_known_result():
    assert m.ndcg_at_k([1, 2, 3, 4, 5], {1, 3, 5, 6}, 5) == pytest.approx(0.7365896932)


@pytest.mark.parametrize('ranked,relevant,k', [([1, 2], {1, 2}, 2), ([1, 2], {1, 2, 3}, 2), ([1, 2], {1}, 2)])
def test_ideal_ndcg(ranked, relevant, k):
    assert m.ndcg_at_k(ranked, relevant, k) == pytest.approx(1.0)


def test_ndcg_rewards_early_hits():
    assert m.ndcg_at_k([1, 2, 3], {1}, 3) > m.ndcg_at_k([3, 2, 1], {1}, 3)


def test_hit_rate_is_binary():
    assert m.hit_rate_at_k([1, 2, 3], {2, 3}, 3) == 1.0


def test_default_cutoff():
    assert m.precision_at_k([1], {1}) == pytest.approx(0.1)


@pytest.mark.parametrize('recommendations,catalog,expected', [({1: [1, 2], 2: [2, 3]}, {1, 2, 3, 4}, 0.75), ({1: [1]}, [1], 1), ({}, [1, 2], 0), ({1: []}, [], 0), ({}, [], 0)])
def test_catalog_coverage(recommendations, catalog, expected):
    assert m.catalog_coverage(recommendations, catalog) == pytest.approx(expected)


@pytest.mark.parametrize('recommendations,catalog', [([], [1]), ({1: [2]}, [1]), ({1: [1]}, []), ({1: [1, 1]}, [1]), ({1: {1}}, [1]), ({}, [1, 1])])
def test_invalid_catalog_coverage(recommendations, catalog):
    with pytest.raises(ValueError):
        m.catalog_coverage(recommendations, catalog)


@pytest.mark.parametrize('predicted,requested,expected', [(0, 0, 0), (0, 5, 0), (4, 5, 0.8), (5, 5, 1)])
def test_prediction_coverage(predicted, requested, expected):
    assert m.prediction_coverage(predicted, requested) == pytest.approx(expected)


@pytest.mark.parametrize('predicted,requested', [(-1, 5), (1, -1), (6, 5), (True, 5), (1, True), (1.0, 5), (1, 5.0), (None, 5), (1, '5')])
def test_invalid_prediction_coverage(predicted, requested):
    with pytest.raises(ValueError):
        m.prediction_coverage(predicted, requested)


def test_individual_ranking_metrics():
    result = m.calculate_ranking_metrics([1, 2, 3, 4, 5], {1, 3, 5, 6}, 5)
    assert result == pytest.approx(dict(k=5, recommended_count=5, relevant_count=4, hits=3, precision=0.6, recall=0.75, ndcg=0.7365896932, hit_rate=1))


def test_individual_ranking_truncates():
    result = m.calculate_ranking_metrics([1, 2, 3], {2, 3}, 1)
    assert result['recommended_count'] == 1
    assert result['hits'] == 0


def test_macro_averaging_and_skipped_users():
    result = m.aggregate_ranking_metrics({1: [1, 2], 2: [3, 4], 3: [5]}, {1: {1}, 2: {3, 4, 5, 6}, 3: set(), 4: {7}}, 2)
    assert result == pytest.approx(dict(k=2, total_users=4, evaluated_users=3, skipped_users=1, users_without_recommendations=1, precision_at_k=0.5, recall_at_k=0.5, ndcg_at_k=2/3, hit_rate_at_k=2/3, average_recommendation_count=4/3, average_relevant_count=2, total_hits=3))


@pytest.mark.parametrize('relevant', [{}, {1: set(), 2: []}])
def test_no_evaluable_users(relevant):
    result = m.aggregate_ranking_metrics({}, relevant)
    assert result['evaluated_users'] == 0
    assert result['skipped_users'] == len(relevant)
    assert result['total_hits'] == 0
    for key in ['precision_at_k', 'recall_at_k', 'ndcg_at_k', 'hit_rate_at_k', 'average_recommendation_count', 'average_relevant_count']:
        assert result[key] is None


@pytest.mark.parametrize('recommendations,relevant,k', [([], {}, 2), ({}, [], 2), ({2: [1]}, {1: {1}}, 2), ({1: [1, 1]}, {1: set()}, 2), ({}, {1: [1, 1]}, 2), ({}, {}, 0)])
def test_invalid_aggregate_ranking(recommendations, relevant, k):
    with pytest.raises(ValueError):
        m.aggregate_ranking_metrics(recommendations, relevant, k)


def test_aggregate_prediction_metrics():
    result = m.calculate_prediction_metrics([1, 4], [2, 2], 4)
    assert result == pytest.approx(dict(mae=1.5, rmse=math.sqrt(2.5), predicted_count=2, requested_count=4, prediction_coverage=0.5))


def test_default_requested_count():
    result = m.calculate_prediction_metrics([3], [3])
    assert result == dict(mae=0.0, rmse=0.0, predicted_count=1, requested_count=1, prediction_coverage=1.0)


@pytest.mark.parametrize('requested', [None, 0, 5])
def test_empty_prediction_metrics(requested):
    result = m.calculate_prediction_metrics([], [], requested)
    assert result == dict(mae=None, rmse=None, predicted_count=0, requested_count=requested or 0, prediction_coverage=0.0)


@pytest.mark.parametrize('actual,predicted,requested', [([1], [], None), ([1], [1], 0), ([1], [1], True), ([1], [1], -1), ([np.nan], [1], 1), ([1], [6], 1)])
def test_invalid_aggregate_predictions(actual, predicted, requested):
    with pytest.raises(ValueError):
        m.calculate_prediction_metrics(actual, predicted, requested)
