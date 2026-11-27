# Frameo — Model Evaluation & Optimization

**Developed by CntrlZ**  
Phase 27 · Offline evaluation and computational optimization

## 1. Objective

Evaluate Frameo's recommendation algorithms against held-out MovieLens ratings, select hybrid weights using validation data, and improve computational performance without changing the evaluated recommendation outputs.

## 2. Dataset and evaluation protocol

The experiments use MovieLens Latest Small, distributed by [GroupLens](https://grouplens.org/datasets/movielens/latest/). The cleaned catalog contains 9,742 movies, 100,836 ratings, 610 historical users and 3,683 tags. Historical users are not registered Frameo users.

Ratings are split independently for each user after canonical sorting by user and movie ID. The outer split uses random seed 42, a requested test fraction of 20%, and a minimum of three training ratings per evaluated user. The inner validation split uses seed 43 and 25% of the development partition, targeting 20% of the original dataset. Integer rounding and per-user constraints explain deviations from the target proportions.

| Partition | Ratings | Share |
|---|---:|---:|
| Training for weight selection | 60,865 | 60.3604% |
| Validation | 20,031 | 19.8649% |
| Outer test | 19,940 | 19.7747% |
| Total | 100,836 | 100% |

For the outer-test evaluation, the model is fitted on the combined training and validation partition (80,896 ratings). The evaluation databases exclude all user-generated tags to reduce interaction leakage. Catalog metadata and external identifiers are retained. No user–movie rating pairs overlap between partitions. The outer-test evaluation uses 610 users, of whom 603 have at least one relevant held-out movie; seven are excluded from ranking averages.

## 3. Evaluation metrics

A held-out movie is relevant when its rating is at least 4.0. Ranking experiments use K = 10, minimum votes = 0, and minimum collaborative neighbor support = 2.

- **MAE:** mean absolute prediction error.
- **RMSE:** root mean squared prediction error.
- **Precision@K:** relevant recommendations divided by K, including unfilled positions as misses.
- **Recall@K:** retrieved relevant movies divided by all relevant held-out movies.
- **NDCG@K:** binary discounted cumulative gain normalized by ideal gain.
- **Hit Rate@K:** proportion of evaluated users receiving at least one relevant recommendation.
- **Catalog coverage:** unique recommended movies divided by catalog size.
- **Prediction coverage:** supported predictions divided by requested predictions.

Ranking metrics are macro-averaged across users with relevant held-out movies. Missing recommendation lists contribute zero rather than being excluded. Prediction errors are calculated on supported interactions; matched baselines provide comparisons over those same interactions.

## 4. Rating prediction results

Outer test: 19,940 requested ratings.

| Model | MAE | RMSE | Prediction coverage |
|---|---:|---:|---:|
| Global mean | 0.826990 | 1.044676 | 100% |
| User mean | 0.734713 | 0.943468 | 100% |
| Collaborative filtering | 0.645260 | 0.842425 | 64.7342% |

Collaborative filtering supports 12,908 ratings. The remaining 7,032 have no supported prediction under the evaluation configuration.

| Matched baseline (12,908 interactions) | MAE | RMSE |
|---|---:|---:|
| Global mean | 0.822198 | 1.024649 |
| User mean | 0.732496 | 0.932059 |
| Collaborative filtering | 0.645260 | 0.842425 |

Collaborative filtering reduces MAE by approximately 21.52% against the matched global mean and 11.91% against the matched user mean. These comparisons do not imply full prediction coverage.

## 5. Ranking results

All rows below refer to the same outer-test partition and genre-only evaluation protocol. The first four rows were measured before computational optimization; the final row uses the selected weights.

| Model | Precision@10 | Recall@10 | NDCG@10 | Hit Rate@10 | Catalog coverage |
|---|---:|---:|---:|---:|---:|
| Popularity | 0.108458 | 0.088994 | 0.135510 | 0.515755 | 0.004927 |
| Content-based | 0.021725 | 0.016287 | 0.028422 | 0.165837 | 0.142784 |
| Collaborative | 0.091708 | 0.077338 | 0.121103 | 0.487562 | 0.043112 |
| Original hybrid (40/40/20) | 0.077944 | 0.061026 | 0.106821 | 0.439469 | 0.083966 |
| Selected hybrid (20/20/60) | 0.107297 | 0.085731 | 0.148649 | 0.529022 | 0.022480 |

The selected hybrid increases NDCG@10 by approximately 39.16% relative to the original hybrid and 9.70% relative to popularity. Its catalog coverage is approximately 4.56 times the popularity baseline, but lower than the original hybrid. Popularity retains slightly higher precision and recall. The selected hybrid is therefore a trade-off, not a universal improvement across all metrics.

## 6. Hyperparameter optimization

A grid search evaluates 21 unique combinations of collaborative, content and popularity weights in increments of 0.2, constrained to sum to one. The selection objective is validation NDCG@10, with catalog coverage and precision as secondary tie-breakers. The historical 40/40/20 configuration is retained as an experiment reference.

| Configuration (collaborative/content/popularity) | Validation NDCG@10 | Catalog coverage |
|---|---:|---:|
| 20/20/60 (selected) | 0.123806 | 0.024122 |
| 0/0/100 | 0.122700 | 0.003387 |
| 40/20/40 | 0.118830 | 0.035311 |
| 40/40/20 (historical) | 0.083142 | 0.090741 |

The selected configuration improves validation NDCG by approximately 48.91% over the historical configuration and 0.90% over the popularity-only hybrid configuration. Single-component hybrid configurations may use fallback behavior and are not necessarily identical to standalone algorithms.

The adopted provisional defaults are:

```python
DEFAULT_COLLABORATIVE_WEIGHT = 0.20
DEFAULT_CONTENT_WEIGHT = 0.20
DEFAULT_POPULARITY_WEIGHT = 0.60
```

## 7. Computational optimization

Profiling identified content scoring, repeated scalar clipping, and candidate-level response construction as important contributors to runtime. The implementation was optimized through matrix contraction with `numpy.einsum`, vectorized collaborative filtering of supported predictions, scalar score clipping, and deferred construction of response metadata and explanations until after ranking and pagination.

### Initial profiling (one historical user)

| Metric | Before | After |
|---|---:|---:|
| Total profiled time | 204 ms | 92 ms |
| Function calls | 64,169 | 35,433 |
| Content scoring | 133 ms | 60 ms |
| Hybrid scoring | 26 ms | 6 ms |
| Collaborative scoring | 23 ms | 15 ms |

### Repeated paired latency benchmark

Both implementations use the full MovieLens database, including tags, and identical 20/20/60 weights. Eight historical users (1, 10, 50, 100, 200, 300, 500, 610) receive ten measured requests per implementation after warm-up. Requests are sequential, with alternating execution order. Each request asks for ten recommendations with at least ten votes. Model initialization is excluded.

| Metric | Baseline | Optimized |
|---|---:|---:|
| Measured requests | 80 | 80 |
| Mean latency | 128.4102 ms | 63.9154 ms |
| Median latency | 130.1154 ms | 64.1315 ms |
| P95 latency | 154.5501 ms | 85.2422 ms |
| P99 latency | 162.7911 ms | 86.3065 ms |

**Observed mean latency reduction: 50.2256%; speedup: 2.0091×.**

An earlier optimized-only benchmark measured a mean of 74.6613 ms across 80 requests. The paired experiment is the preferred comparison because both versions run under the same protocol.

### Offline evaluation runtime

| Metric | Before code optimization | After code optimization |
|---|---:|---:|
| Hybrid ranking evaluation | 78.5309 s | 24.0515 s |
| NDCG@10 | 0.1486493349830668 | 0.1486493349830668 |
| Total hits | 647 | 647 |
| Unique recommended movies | 219 | 219 |

The measured evaluation time decreases by approximately 69.37%, corresponding to a 3.27× speedup. All reported aggregate ranking quality metrics are unchanged.

## 8. Regression validation and automated testing

A direct comparison of both implementations on the full catalog returned identical recommendation lists, including scores, order, metadata and explanations, for all 610 historical users with `limit=10` and `min_votes=10`. No differences were observed in this configuration.

| Test module group | Passed |
|---|---:|
| Data pipeline | 126 |
| Storage and repository | 201 |
| Recommendation engine | 557 |
| Evaluation split | 97 |
| Evaluation metrics | 199 |
| Model evaluator | 93 |
| Weight optimization | 79 |
| Total | 1,352 |

The complete local suite reported `1352 passed in 53.90s` on Windows with Python 3.14.8 and pytest 9.2.0.

## 9. Reproduction

Run from the project root with the project virtual environment active and the MovieLens raw dataset available under `data/raw/`. The processed databases are local artifacts and are excluded from Git.

```powershell
python -m pytest -q --tb=short
```

To reproduce the selected hybrid ranking evaluation, using the existing isolated training database:

```powershell
python -c "from frameo.pipeline.runner import run_pipeline; from frameo.evaluation.split import split_ratings; from frameo.evaluation.evaluator import ModelEvaluator; from pprint import pprint; datasets = run_pipeline('data/raw'); train, test = split_ratings(datasets['ratings']); evaluator = ModelEvaluator('data/processed/frameo_train.db', test); pprint(evaluator.evaluate_ranking('hybrid', progress_every=100))"
```

The training database must contain only the outer training partition and no tags. The weight-search database must contain only the inner training partition. Historical grid-search outputs are stored locally in `data/processed/optimization/` as CSV and JSON. The paired benchmark uses a local copy of the pre-optimization implementation at `data/processed/benchmark/hybrid_baseline.py`; this reference is not tracked by Git, so a fresh clone alone cannot reproduce the exact paired comparison.

## 10. Limitations and future work

- Random per-user splitting is not a chronological simulation of future interactions.
- The outer test was inspected before weight selection; although optimization used a separate validation partition, the outer test is not a pristine final holdout.
- Excluding tags limits interaction leakage but differs from the full production feature configuration. Results do not establish performance for tag-enriched ranking.
- Offline relevance is based on observed historical ratings, not prospective user satisfaction. Unrated items are not necessarily irrelevant.
- The dataset is small, historical and sparse; findings may not generalize to newer films or real Frameo users.
- No confidence intervals or statistical significance tests were performed. The small validation advantage over popularity should be interpreted cautiously.
- The benchmark measures local sequential computation, not network latency, concurrent API traffic, external services or deployment performance.
- Identical outputs for the evaluated profiles do not establish equivalence for every possible filter, weight or custom profile.
- The training database currently removes temporary tags after loading because the storage loader requires a nonempty tags dataset. A failed creation could leave an incomplete database; atomic construction or native empty-tag support is future work.

## 11. Conclusion

The selected hybrid weights improve observed ranking NDCG over the original hybrid while retaining more catalog coverage than popularity alone. Computational optimization approximately halves mean recommendation latency in the paired local benchmark and preserves all evaluated recommendation outputs. The full automated test suite passes. These findings support continued development of Frameo's API and interface, subject to the evaluation and deployment limitations above.

No additional paid services or dependencies were required for this phase.
