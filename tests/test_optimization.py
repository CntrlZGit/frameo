# ============================================================
# FRAMEO — Intelligent Movie Discovery Platform
# Developed by CntrlZ
# ============================================================

"""Tests for isolated validation splits and hybrid weight optimization."""

import json
import math

import numpy as np
import pandas as pd
import pytest
from pandas.testing import assert_frame_equal

from frameo.evaluation.optimization import (
    HybridWeightOptimizer,
    SUPPORTED_OPTIMIZATION_METRICS,
    generate_weight_grid,
    get_three_way_split_stats,
    split_train_validation_test,
    validate_three_way_split,
)
from frameo.evaluation.split import split_ratings
from test_evaluator import evaluation_data, evaluator


@pytest.fixture
def ratings():
    return pd.DataFrame([
        (u, m, float(1 + m % 5), pd.Timestamp('2020-01-01', tz='UTC'))
        for u in range(1, 5) for m in range(1, 21)
    ], columns=['user_id', 'movie_id', 'rating', 'rated_at'])


@pytest.fixture
def optimizer(evaluator):
    return HybridWeightOptimizer(evaluator)


def weights(c, t, p):
    return {'collaborative': c, 'content': t, 'popularity': p}


def pairs(frame):
    return set(zip(frame.user_id, frame.movie_id))


@pytest.mark.parametrize('name', ['test_size', 'validation_size'])
@pytest.mark.parametrize('value', [0, 1, -0.1, 1.1, True, None, '0.2', math.nan, math.inf])
def test_invalid_fraction(ratings, name, value):
    with pytest.raises(ValueError):
        split_train_validation_test(ratings, **{name: value})


@pytest.mark.parametrize('test,validation', [(0.5, 0.5), (0.8, 0.4)])
def test_invalid_combined_fraction(ratings, test, validation):
    with pytest.raises(ValueError, match='sum to less than 1'):
        split_train_validation_test(ratings, test_size=test, validation_size=validation)


@pytest.mark.parametrize('name,value', [('random_state', -1), ('random_state', True), ('random_state', 1.5), ('min_train_ratings', 0), ('min_train_ratings', -1), ('min_train_ratings', True), ('min_train_ratings', 1.5)])
def test_invalid_split_options(ratings, name, value):
    with pytest.raises(ValueError):
        split_train_validation_test(ratings, **{name: value})


def test_split_counts_and_isolation(ratings):
    original = ratings.copy(deep=True)
    train, validation, test = split_train_validation_test(ratings)
    assert [len(train), len(validation), len(test)] == [48, 16, 16]
    assert pairs(train).isdisjoint(pairs(validation))
    assert pairs(train).isdisjoint(pairs(test))
    assert pairs(validation).isdisjoint(pairs(test))
    reconstructed = pd.concat([train, validation, test]).sort_values(['user_id', 'movie_id']).reset_index(drop=True)
    assert_frame_equal(reconstructed, original)
    assert_frame_equal(ratings, original)
    assert train.groupby('user_id').size().min() == 12
    validate_three_way_split(ratings, train, validation, test)


def test_reproducible_split(ratings):
    first = split_train_validation_test(ratings)
    second = split_train_validation_test(ratings.sample(frac=1, random_state=9))
    for a, b in zip(first, second):
        assert_frame_equal(a, b)


def test_outer_test_preserved(ratings):
    _, _, test = split_train_validation_test(ratings)
    _, expected = split_ratings(ratings)
    assert_frame_equal(test, expected)


def test_sparse_profiles_retained(ratings):
    short = ratings[ratings.movie_id <= 3].copy()
    train, validation, test = split_train_validation_test(short)
    assert_frame_equal(train, short.reset_index(drop=True))
    assert validation.empty and test.empty


@pytest.mark.parametrize('partition', ['validation', 'test'])
def test_overlap_rejected(ratings, partition):
    train, validation, test = split_train_validation_test(ratings)
    if partition == 'validation':
        validation = pd.concat([train.iloc[:1], validation.iloc[1:]], ignore_index=True)
    else:
        test = pd.concat([train.iloc[:1], test.iloc[1:]], ignore_index=True)
    with pytest.raises(ValueError):
        validate_three_way_split(ratings, train, validation, test)


def test_missing_record_rejected(ratings):
    train, validation, test = split_train_validation_test(ratings)
    with pytest.raises(ValueError):
        validate_three_way_split(ratings, train.iloc[1:], validation, test)


def test_modified_record_rejected(ratings):
    train, validation, test = split_train_validation_test(ratings)
    train.loc[0, 'rating'] = 0.5
    with pytest.raises(ValueError, match='modifies original'):
        validate_three_way_split(ratings, train, validation, test)


def test_split_statistics(ratings):
    train, validation, test = split_train_validation_test(ratings)
    stats = get_three_way_split_stats(train, validation, test)
    assert stats['total_ratings'] == 80
    for name, frame, percent in [('train', train, 60), ('validation', validation, 20), ('test', test, 20)]:
        assert stats[f'{name}_ratings'] == len(frame)
        assert stats[f'{name}_percent'] == percent
        assert stats[f'{name}_users'] == 4
        assert stats[f'{name}_movies'] == frame.movie_id.nunique()
        assert stats[f'{name}_average_rating'] == round(float(frame.rating.mean()), 4)
    for key in ['train_validation_overlap', 'train_test_overlap', 'validation_test_overlap']:
        assert stats[key] == 0


def test_empty_split_statistics(ratings):
    empty = ratings.iloc[:0]
    stats = get_three_way_split_stats(empty, empty, empty)
    assert stats['total_ratings'] == 0
    for name in ['train', 'validation', 'test']:
        assert stats[f'{name}_percent'] == 0
        assert stats[f'{name}_average_rating'] is None


def test_default_grid():
    grid = generate_weight_grid()
    assert len(grid) == 21
    keys = [tuple(w.values()) for w in grid]
    assert len(set(keys)) == 21
    assert all(sum(w.values()) == pytest.approx(1) for w in grid)
    assert weights(.2, .2, .6) in grid
    assert weights(.4, .4, .2) in grid


def test_custom_grid():
    grid = generate_weight_grid([0, .5, 1, .5], include_default=False)
    assert len(grid) == 6
    assert weights(0, .5, .5) in grid
    assert weights(1, 0, 0) in grid


def test_historical_reference_inclusion():
    assert generate_weight_grid([0], include_default=True) == [weights(.4, .4, .2)]


@pytest.mark.parametrize('values', [None, {}, '0.2', [], [-1], [1.1], [True], [math.nan], [math.inf], ['0.5']])
def test_invalid_grid(values):
    with pytest.raises(ValueError):
        generate_weight_grid(values)


def test_no_valid_combinations():
    with pytest.raises(ValueError, match='No valid'):
        generate_weight_grid([0], include_default=False)


@pytest.mark.parametrize('value', [1, None, 'true'])
def test_invalid_include_default(value):
    with pytest.raises(ValueError):
        generate_weight_grid(include_default=value)


@pytest.mark.parametrize('metric', sorted(SUPPORTED_OPTIMIZATION_METRICS))
def test_supported_metrics(evaluator, metric):
    assert HybridWeightOptimizer(evaluator, metric).optimization_metric == metric


def test_invalid_optimizer(evaluator):
    with pytest.raises(ValueError):
        HybridWeightOptimizer(None)
    with pytest.raises(ValueError):
        HybridWeightOptimizer(evaluator, 'mae')


@pytest.mark.parametrize('configurations', [None, {}, [], [None], [{'content': 1}], [weights(0, 0, 0)], [weights(-1, 1, 1)], [weights(True, 0, 1)], [weights(math.nan, 0, 1)]])
def test_invalid_configurations(optimizer, configurations):
    with pytest.raises(ValueError):
        optimizer._validate_configurations(configurations)


def test_normalization_and_deduplication(optimizer):
    result = optimizer._validate_configurations([weights(1, 1, 3), weights(2, 2, 6)])
    assert len(result) == 1
    assert result[0] == pytest.approx(weights(.2, .2, .6))


def test_real_configuration_evaluation(optimizer):
    original = optimizer.hybrid_model.weights.copy()
    result = optimizer.evaluate_configuration(weights(0, 0, 1))
    assert result['popularity_weight'] == 1
    assert result['optimization_score'] == result['ndcg_at_k']
    assert 0 <= result['optimization_score'] <= 1
    assert result['configuration_execution_seconds'] >= 0
    assert optimizer.hybrid_model.weights == original


def test_restore_after_failure(optimizer, monkeypatch):
    original = optimizer.hybrid_model.weights.copy()
    def fail(**kwargs):
        assert optimizer.hybrid_model.weights == weights(1, 0, 0)
        raise RuntimeError('Evaluation failed')
    monkeypatch.setattr(optimizer.evaluator, 'evaluate_ranking', fail)
    with pytest.raises(RuntimeError, match='Evaluation failed'):
        optimizer.evaluate_configuration(weights(1, 0, 0))
    assert optimizer.hybrid_model.weights == original


def test_real_grid_search(optimizer):
    result = optimizer.grid_search([weights(1, 0, 0), weights(0, 1, 0), weights(0, 0, 1)], verbose=False)
    assert result['rank'].tolist() == [1, 2, 3]
    assert result['optimization_score'].is_monotonic_decreasing
    assert optimizer.get_best_configuration() == pytest.approx(weights(*result.iloc[0][['collaborative_weight', 'content_weight', 'popularity_weight']]))


def test_tie_breaking(optimizer, monkeypatch):
    # Controlled metrics isolate ranking logic from recommendation quality.
    def evaluate(**kwargs):
        c = optimizer.hybrid_model.weights['collaborative']
        return {'ndcg_at_k': .5, 'catalog_coverage': .4 if c else .2, 'precision_at_k': c}
    monkeypatch.setattr(optimizer.evaluator, 'evaluate_ranking', evaluate)
    result = optimizer.grid_search([weights(0, 0, 1), weights(.5, .5, 0), weights(1, 0, 0)], verbose=False)
    assert result['collaborative_weight'].tolist() == [1, .5, 0]


def test_missing_scores(optimizer, monkeypatch):
    monkeypatch.setattr(optimizer.evaluator, 'evaluate_ranking', lambda **kwargs: {'ndcg_at_k': None, 'catalog_coverage': 0, 'precision_at_k': None})
    optimizer.grid_search([weights(0, 0, 1)], verbose=False)
    assert optimizer.get_best_configuration() is None


def test_summary_and_export(optimizer, tmp_path):
    assert optimizer.get_summary()['evaluated_configurations'] == 0
    with pytest.raises(ValueError, match='No optimization results'):
        optimizer.export_results(tmp_path / 'empty')
    result = optimizer.grid_search([weights(0, 0, 1)], verbose=False)
    best = optimizer.get_best_configuration()
    best['popularity'] = 0
    assert optimizer.get_best_configuration()['popularity'] == 1
    summary = optimizer.get_summary()
    assert summary['evaluated_configurations'] == 1
    paths = optimizer.export_results(tmp_path / 'results')
    assert set(paths) == {'csv', 'json'}
    assert pd.read_csv(paths['csv'])['rank'].tolist() == result['rank'].tolist()
    assert json.loads(paths['json'].read_text(encoding='utf-8'))['best_configuration'] == weights(0, 0, 1)
    before = {k: p.read_bytes() for k, p in paths.items()}
    with pytest.raises(FileExistsError):
        optimizer.export_results(tmp_path / 'results')
    assert {k: p.read_bytes() for k, p in paths.items()} == before


def test_invalid_verbose(optimizer):
    with pytest.raises(ValueError):
        optimizer.grid_search(verbose=1)


def test_verbose_output(optimizer, capsys):
    optimizer.grid_search([weights(0, 0, 1)], verbose=True)
    assert '[Grid Search] 1/1' in capsys.readouterr().out
