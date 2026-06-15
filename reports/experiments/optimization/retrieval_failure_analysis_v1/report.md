# O04 Retrieval Failure Analysis

- run_id: `retrieval_failure_analysis_v1`
- route_correct_cases: `1008`
- tfidf_route_correct_retriever_misses: `324`
- scope: selected O03 `alias_expansion` router candidate; retrieval variants are diagnostic only.
- boundary: no retriever, chunk, search_text, query rewrite, or generation behavior was changed.

## Top Buckets

history_required_miss=292, all_sparse_miss=257, candidate_depth_miss=176, true_hard_miss=135, dense_rescue=78

## Bucket Table

| bucket | cases | share |
| --- | ---: | ---: |
| `history_required_miss` | 292 | 0.901235 |
| `all_sparse_miss` | 257 | 0.79321 |
| `candidate_depth_miss` | 176 | 0.54321 |
| `true_hard_miss` | 135 | 0.416667 |
| `dense_rescue` | 78 | 0.240741 |
| `metadata_missing_miss` | 77 | 0.237654 |
| `bm25_only_hit` | 67 | 0.20679 |

## Win/Loss Matrix

| pair | both_hit | first_only | second_only | both_miss |
| --- | ---: | ---: | ---: | ---: |
| `tfidf vs bm25_only` | 586 | 98 | 67 | 257 |
| `tfidf vs dense_only` | 390 | 294 | 34 | 290 |
| `tfidf vs hybrid_rrf` | 586 | 98 | 70 | 254 |

## Next Priorities

- O05 query construction priority: `292` history-required misses.
- O06 search_text priority: `77` metadata/span misses.
- O07 chunk/candidate-depth priority: `176` misses recoverable at top100.
- O08 hybrid/rerank priority: `78` sparse misses rescued by dense or hybrid.
