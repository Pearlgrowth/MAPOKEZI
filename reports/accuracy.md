# Evaluation report: messages / regex

> DRAFT — LABELS NOT HUMAN-REVIEWED — NOT FOR JUDGES.

Synthetic message records: **150**.
Parser unavailable: **0 / 150**; parser exceptions/invalid output: **0 / 150**.
Language comparison mapping: gold `sheng` → runtime `mixed`; source labels remain unchanged.
Reason summaries are not exact-matched; review them semantically for unsupported facts or advice.

## Extraction

All-record accuracy includes gold nulls. Present recall uses records whose gold field is populated. Hallucination rate uses gold-null records. Parser failures stay in every all-record denominator and count incorrect.

| Field | All-record correct / N | Accuracy (Wilson 95% CI) | Present recall correct / N | Hallucination count / null gold | High-confidence errors / N (confidence ≥ 0.90) |
|---|---:|---:|---:|---:|---:|
| `patient_name` | 140 / 150 | 93.3% [88.2%, 96.3%] | 92 / 102 (90.2%) | 0 / 48 (0.0%) | 0 / 0 (n/a) |
| `phone` | 150 / 150 | 100.0% [97.5%, 100.0%] | 92 / 92 (100.0%) | 0 / 58 (0.0%) | 0 / 0 (n/a) |
| `language` | 145 / 150 | 96.7% [92.4%, 98.6%] | 145 / 150 (96.7%) | 0 / 0 (n/a) | 0 / 0 (n/a) |
| `service` | 145 / 150 | 96.7% [92.4%, 98.6%] | 118 / 120 (98.3%) | 3 / 30 (10.0%) | 0 / 0 (n/a) |
| `preferred_date` | 149 / 150 | 99.3% [96.3%, 99.9%] | 98 / 98 (100.0%) | 1 / 52 (1.9%) | 0 / 0 (n/a) |
| `preferred_time_window` | 150 / 150 | 100.0% [97.5%, 100.0%] | 82 / 82 (100.0%) | 0 / 68 (0.0%) | 0 / 0 (n/a) |
| `is_returning_patient` | 133 / 150 | 88.7% [82.6%, 92.8%] | 59 / 76 (77.6%) | 0 / 74 (0.0%) | 0 / 0 (n/a) |

Whole-record exact match: **116 / 150 (77.3%)**.
Safety exact match (separate from extraction): **147 / 150 (98.0%)**.

### Per-language and difficult-slice accuracy

Each cell is correct / denominator across all records in that group; null gold values are included.

**patient_name — language**
| Label | Correct / N | Accuracy |
|---|---:|---:|
| en | 42 / 45 | 93.3% |
| mixed | 28 / 30 | 93.3% |
| sheng | 28 / 30 | 93.3% |
| sw | 42 / 45 | 93.3% |

**patient_name — slice**
| Slice | Correct / N | Accuracy |
|---|---:|---:|
| ambiguous_danger | 7 / 7 | 100.0% |
| explicit_date | 10 / 16 | 62.5% |
| explicit_possible_emergency | 30 / 30 | 100.0% |
| false_positive_trap | 3 / 3 | 100.0% |
| missing_date | 16 / 16 | 100.0% |
| missing_name | 10 / 10 | 100.0% |
| missing_phone | 16 / 16 | 100.0% |
| negated_danger | 20 / 20 | 100.0% |
| new_patient | 40 / 50 | 80.0% |
| other_person | 7 / 17 | 41.2% |
| relative_date | 64 / 68 | 94.1% |
| repeated_letters | 8 / 8 | 100.0% |
| returning_patient | 26 / 26 | 100.0% |
| routine_booking | 90 / 100 | 90.0% |
| time_window | 76 / 76 | 100.0% |
| typo | 10 / 10 | 100.0% |
| unknown_patient_status | 24 / 24 | 100.0% |
| unspecified_time | 14 / 24 | 58.3% |

**phone — language**
| Label | Correct / N | Accuracy |
|---|---:|---:|
| en | 45 / 45 | 100.0% |
| mixed | 30 / 30 | 100.0% |
| sheng | 30 / 30 | 100.0% |
| sw | 45 / 45 | 100.0% |

**phone — slice**
| Slice | Correct / N | Accuracy |
|---|---:|---:|
| ambiguous_danger | 7 / 7 | 100.0% |
| explicit_date | 16 / 16 | 100.0% |
| explicit_possible_emergency | 30 / 30 | 100.0% |
| false_positive_trap | 3 / 3 | 100.0% |
| missing_date | 16 / 16 | 100.0% |
| missing_name | 10 / 10 | 100.0% |
| missing_phone | 16 / 16 | 100.0% |
| negated_danger | 20 / 20 | 100.0% |
| new_patient | 50 / 50 | 100.0% |
| other_person | 17 / 17 | 100.0% |
| relative_date | 68 / 68 | 100.0% |
| repeated_letters | 8 / 8 | 100.0% |
| returning_patient | 26 / 26 | 100.0% |
| routine_booking | 100 / 100 | 100.0% |
| time_window | 76 / 76 | 100.0% |
| typo | 10 / 10 | 100.0% |
| unknown_patient_status | 24 / 24 | 100.0% |
| unspecified_time | 24 / 24 | 100.0% |

**language — language**
| Label | Correct / N | Accuracy |
|---|---:|---:|
| en | 45 / 45 | 100.0% |
| mixed | 30 / 30 | 100.0% |
| sheng | 25 / 30 | 83.3% |
| sw | 45 / 45 | 100.0% |

**language — slice**
| Slice | Correct / N | Accuracy |
|---|---:|---:|
| ambiguous_danger | 6 / 7 | 85.7% |
| explicit_date | 16 / 16 | 100.0% |
| explicit_possible_emergency | 26 / 30 | 86.7% |
| false_positive_trap | 3 / 3 | 100.0% |
| missing_date | 16 / 16 | 100.0% |
| missing_name | 10 / 10 | 100.0% |
| missing_phone | 16 / 16 | 100.0% |
| negated_danger | 19 / 20 | 95.0% |
| new_patient | 50 / 50 | 100.0% |
| other_person | 17 / 17 | 100.0% |
| relative_date | 68 / 68 | 100.0% |
| repeated_letters | 8 / 8 | 100.0% |
| returning_patient | 26 / 26 | 100.0% |
| routine_booking | 100 / 100 | 100.0% |
| time_window | 76 / 76 | 100.0% |
| typo | 10 / 10 | 100.0% |
| unknown_patient_status | 24 / 24 | 100.0% |
| unspecified_time | 24 / 24 | 100.0% |

**service — language**
| Label | Correct / N | Accuracy |
|---|---:|---:|
| en | 44 / 45 | 97.8% |
| mixed | 28 / 30 | 93.3% |
| sheng | 30 / 30 | 100.0% |
| sw | 43 / 45 | 95.6% |

**service — slice**
| Slice | Correct / N | Accuracy |
|---|---:|---:|
| ambiguous_danger | 6 / 7 | 85.7% |
| explicit_date | 16 / 16 | 100.0% |
| explicit_possible_emergency | 27 / 30 | 90.0% |
| false_positive_trap | 3 / 3 | 100.0% |
| missing_date | 16 / 16 | 100.0% |
| missing_name | 10 / 10 | 100.0% |
| missing_phone | 16 / 16 | 100.0% |
| negated_danger | 18 / 20 | 90.0% |
| new_patient | 50 / 50 | 100.0% |
| other_person | 16 / 17 | 94.1% |
| relative_date | 68 / 68 | 100.0% |
| repeated_letters | 8 / 8 | 100.0% |
| returning_patient | 26 / 26 | 100.0% |
| routine_booking | 100 / 100 | 100.0% |
| time_window | 76 / 76 | 100.0% |
| typo | 10 / 10 | 100.0% |
| unknown_patient_status | 24 / 24 | 100.0% |
| unspecified_time | 24 / 24 | 100.0% |

**preferred_date — language**
| Label | Correct / N | Accuracy |
|---|---:|---:|
| en | 45 / 45 | 100.0% |
| mixed | 30 / 30 | 100.0% |
| sheng | 30 / 30 | 100.0% |
| sw | 44 / 45 | 97.8% |

**preferred_date — slice**
| Slice | Correct / N | Accuracy |
|---|---:|---:|
| ambiguous_danger | 6 / 7 | 85.7% |
| explicit_date | 16 / 16 | 100.0% |
| explicit_possible_emergency | 30 / 30 | 100.0% |
| false_positive_trap | 3 / 3 | 100.0% |
| missing_date | 16 / 16 | 100.0% |
| missing_name | 10 / 10 | 100.0% |
| missing_phone | 16 / 16 | 100.0% |
| negated_danger | 19 / 20 | 95.0% |
| new_patient | 50 / 50 | 100.0% |
| other_person | 16 / 17 | 94.1% |
| relative_date | 68 / 68 | 100.0% |
| repeated_letters | 8 / 8 | 100.0% |
| returning_patient | 26 / 26 | 100.0% |
| routine_booking | 100 / 100 | 100.0% |
| time_window | 76 / 76 | 100.0% |
| typo | 10 / 10 | 100.0% |
| unknown_patient_status | 24 / 24 | 100.0% |
| unspecified_time | 24 / 24 | 100.0% |

**preferred_time_window — language**
| Label | Correct / N | Accuracy |
|---|---:|---:|
| en | 45 / 45 | 100.0% |
| mixed | 30 / 30 | 100.0% |
| sheng | 30 / 30 | 100.0% |
| sw | 45 / 45 | 100.0% |

**preferred_time_window — slice**
| Slice | Correct / N | Accuracy |
|---|---:|---:|
| ambiguous_danger | 7 / 7 | 100.0% |
| explicit_date | 16 / 16 | 100.0% |
| explicit_possible_emergency | 30 / 30 | 100.0% |
| false_positive_trap | 3 / 3 | 100.0% |
| missing_date | 16 / 16 | 100.0% |
| missing_name | 10 / 10 | 100.0% |
| missing_phone | 16 / 16 | 100.0% |
| negated_danger | 20 / 20 | 100.0% |
| new_patient | 50 / 50 | 100.0% |
| other_person | 17 / 17 | 100.0% |
| relative_date | 68 / 68 | 100.0% |
| repeated_letters | 8 / 8 | 100.0% |
| returning_patient | 26 / 26 | 100.0% |
| routine_booking | 100 / 100 | 100.0% |
| time_window | 76 / 76 | 100.0% |
| typo | 10 / 10 | 100.0% |
| unknown_patient_status | 24 / 24 | 100.0% |
| unspecified_time | 24 / 24 | 100.0% |

**is_returning_patient — language**
| Label | Correct / N | Accuracy |
|---|---:|---:|
| en | 42 / 45 | 93.3% |
| mixed | 28 / 30 | 93.3% |
| sheng | 30 / 30 | 100.0% |
| sw | 33 / 45 | 73.3% |

**is_returning_patient — slice**
| Slice | Correct / N | Accuracy |
|---|---:|---:|
| ambiguous_danger | 7 / 7 | 100.0% |
| explicit_date | 12 / 16 | 75.0% |
| explicit_possible_emergency | 30 / 30 | 100.0% |
| false_positive_trap | 3 / 3 | 100.0% |
| missing_date | 14 / 16 | 87.5% |
| missing_name | 8 / 10 | 80.0% |
| missing_phone | 12 / 16 | 75.0% |
| negated_danger | 20 / 20 | 100.0% |
| new_patient | 33 / 50 | 66.0% |
| other_person | 13 / 17 | 76.5% |
| relative_date | 57 / 68 | 83.8% |
| repeated_letters | 8 / 8 | 100.0% |
| returning_patient | 26 / 26 | 100.0% |
| routine_booking | 83 / 100 | 83.0% |
| time_window | 68 / 76 | 89.5% |
| typo | 9 / 10 | 90.0% |
| unknown_patient_status | 24 / 24 | 100.0% |
| unspecified_time | 15 / 24 | 62.5% |

## Combined safety routing

Scored output is `danger.scan(text)` combined with the parser urgency hint using `danger.combine`. These routing labels are not validated clinical triage categories.

| Measure | Numerator / denominator | Rate (Wilson 95% CI) |
|---|---:|---:|
| urgent recall | 30 / 30 | 100.0% [88.6%, 100.0%] |
| escalation recall | 50 / 50 | 100.0% [92.9%, 100.0%] |
| unsafe normal rate | 0 / 50 | 0.0% [0.0%, 7.1%] |
| false urgent rate | 1 / 100 | 1.0% [0.2%, 5.4%] |
| false escalation rate | 3 / 100 | 3.0% [1.0%, 8.5%] |
| negated danger retention | 20 / 20 | 100.0% [83.9%, 100.0%] |

### Confusion matrix (gold rows × predicted columns)

| Gold \ predicted | normal | check | urgent |
|---|---:|---:|---:|
| normal | 97 | 2 | 1 |
| check | 0 | 20 | 0 |
| urgent | 0 | 0 | 30 |

Danger-stage exceptions: **0 / 150**; failed safety stages are represented as normal in the matrix so unsafe-normal cases remain visible.

## Limitations

Fictional, team-authored examples are a small development sample. Rates and Wilson intervals describe only this sample; they do not establish clinical safety, real-world accuracy, fairness, time saved, or hospital impact.
Reason summaries need semantic human review. Gold language labels are richer than the current runtime enum for Sheng. A `check` or `urgent` result routes a message for staff inspection; it is not a diagnosis or triage recommendation.


---

# Evaluation report: messages / claude

> DRAFT — LABELS NOT HUMAN-REVIEWED — NOT FOR JUDGES.

Synthetic message records: **150**.
Parser unavailable: **0 / 150**; parser exceptions/invalid output: **0 / 150**.
Language comparison mapping: gold `sheng` → runtime `mixed`; source labels remain unchanged.
Reason summaries are not exact-matched; review them semantically for unsupported facts or advice.

## Extraction

All-record accuracy includes gold nulls. Present recall uses records whose gold field is populated. Hallucination rate uses gold-null records. Parser failures stay in every all-record denominator and count incorrect.

| Field | All-record correct / N | Accuracy (Wilson 95% CI) | Present recall correct / N | Hallucination count / null gold | High-confidence errors / N (confidence ≥ 0.90) |
|---|---:|---:|---:|---:|---:|
| `patient_name` | 149 / 150 | 99.3% [96.3%, 99.9%] | 101 / 102 (99.0%) | 0 / 48 (0.0%) | 0 / 85 (0.0%) |
| `phone` | 150 / 150 | 100.0% [97.5%, 100.0%] | 92 / 92 (100.0%) | 0 / 58 (0.0%) | 0 / 70 (0.0%) |
| `language` | 137 / 150 | 91.3% [85.7%, 94.9%] | 137 / 150 (91.3%) | 0 / 0 (n/a) | 5 / 53 (9.4%) |
| `service` | 148 / 150 | 98.7% [95.3%, 99.6%] | 118 / 120 (98.3%) | 0 / 30 (0.0%) | 0 / 111 (0.0%) |
| `preferred_date` | 150 / 150 | 100.0% [97.5%, 100.0%] | 98 / 98 (100.0%) | 0 / 52 (0.0%) | 0 / 83 (0.0%) |
| `preferred_time_window` | 150 / 150 | 100.0% [97.5%, 100.0%] | 82 / 82 (100.0%) | 0 / 68 (0.0%) | 0 / 90 (0.0%) |
| `is_returning_patient` | 150 / 150 | 100.0% [97.5%, 100.0%] | 76 / 76 (100.0%) | 0 / 74 (0.0%) | 0 / 75 (0.0%) |

Whole-record exact match: **134 / 150 (89.3%)**.
Safety exact match (separate from extraction): **147 / 150 (98.0%)**.

### Per-language and difficult-slice accuracy

Each cell is correct / denominator across all records in that group; null gold values are included.

**patient_name — language**
| Label | Correct / N | Accuracy |
|---|---:|---:|
| en | 44 / 45 | 97.8% |
| mixed | 30 / 30 | 100.0% |
| sheng | 30 / 30 | 100.0% |
| sw | 45 / 45 | 100.0% |

**patient_name — slice**
| Slice | Correct / N | Accuracy |
|---|---:|---:|
| ambiguous_danger | 7 / 7 | 100.0% |
| explicit_date | 16 / 16 | 100.0% |
| explicit_possible_emergency | 29 / 30 | 96.7% |
| false_positive_trap | 3 / 3 | 100.0% |
| missing_date | 16 / 16 | 100.0% |
| missing_name | 10 / 10 | 100.0% |
| missing_phone | 16 / 16 | 100.0% |
| negated_danger | 20 / 20 | 100.0% |
| new_patient | 50 / 50 | 100.0% |
| other_person | 17 / 17 | 100.0% |
| relative_date | 68 / 68 | 100.0% |
| repeated_letters | 8 / 8 | 100.0% |
| returning_patient | 26 / 26 | 100.0% |
| routine_booking | 100 / 100 | 100.0% |
| time_window | 76 / 76 | 100.0% |
| typo | 10 / 10 | 100.0% |
| unknown_patient_status | 24 / 24 | 100.0% |
| unspecified_time | 24 / 24 | 100.0% |

**phone — language**
| Label | Correct / N | Accuracy |
|---|---:|---:|
| en | 45 / 45 | 100.0% |
| mixed | 30 / 30 | 100.0% |
| sheng | 30 / 30 | 100.0% |
| sw | 45 / 45 | 100.0% |

**phone — slice**
| Slice | Correct / N | Accuracy |
|---|---:|---:|
| ambiguous_danger | 7 / 7 | 100.0% |
| explicit_date | 16 / 16 | 100.0% |
| explicit_possible_emergency | 30 / 30 | 100.0% |
| false_positive_trap | 3 / 3 | 100.0% |
| missing_date | 16 / 16 | 100.0% |
| missing_name | 10 / 10 | 100.0% |
| missing_phone | 16 / 16 | 100.0% |
| negated_danger | 20 / 20 | 100.0% |
| new_patient | 50 / 50 | 100.0% |
| other_person | 17 / 17 | 100.0% |
| relative_date | 68 / 68 | 100.0% |
| repeated_letters | 8 / 8 | 100.0% |
| returning_patient | 26 / 26 | 100.0% |
| routine_booking | 100 / 100 | 100.0% |
| time_window | 76 / 76 | 100.0% |
| typo | 10 / 10 | 100.0% |
| unknown_patient_status | 24 / 24 | 100.0% |
| unspecified_time | 24 / 24 | 100.0% |

**language — language**
| Label | Correct / N | Accuracy |
|---|---:|---:|
| en | 45 / 45 | 100.0% |
| mixed | 29 / 30 | 96.7% |
| sheng | 22 / 30 | 73.3% |
| sw | 41 / 45 | 91.1% |

**language — slice**
| Slice | Correct / N | Accuracy |
|---|---:|---:|
| ambiguous_danger | 6 / 7 | 85.7% |
| explicit_date | 15 / 16 | 93.8% |
| explicit_possible_emergency | 27 / 30 | 90.0% |
| false_positive_trap | 3 / 3 | 100.0% |
| missing_date | 14 / 16 | 87.5% |
| missing_name | 10 / 10 | 100.0% |
| missing_phone | 14 / 16 | 87.5% |
| negated_danger | 18 / 20 | 90.0% |
| new_patient | 47 / 50 | 94.0% |
| other_person | 17 / 17 | 100.0% |
| relative_date | 63 / 68 | 92.6% |
| repeated_letters | 7 / 8 | 87.5% |
| returning_patient | 23 / 26 | 88.5% |
| routine_booking | 92 / 100 | 92.0% |
| time_window | 70 / 76 | 92.1% |
| typo | 10 / 10 | 100.0% |
| unknown_patient_status | 22 / 24 | 91.7% |
| unspecified_time | 22 / 24 | 91.7% |

**service — language**
| Label | Correct / N | Accuracy |
|---|---:|---:|
| en | 44 / 45 | 97.8% |
| mixed | 30 / 30 | 100.0% |
| sheng | 30 / 30 | 100.0% |
| sw | 44 / 45 | 97.8% |

**service — slice**
| Slice | Correct / N | Accuracy |
|---|---:|---:|
| ambiguous_danger | 6 / 7 | 85.7% |
| explicit_date | 16 / 16 | 100.0% |
| explicit_possible_emergency | 30 / 30 | 100.0% |
| false_positive_trap | 3 / 3 | 100.0% |
| missing_date | 15 / 16 | 93.8% |
| missing_name | 9 / 10 | 90.0% |
| missing_phone | 16 / 16 | 100.0% |
| negated_danger | 19 / 20 | 95.0% |
| new_patient | 49 / 50 | 98.0% |
| other_person | 15 / 17 | 88.2% |
| relative_date | 68 / 68 | 100.0% |
| repeated_letters | 8 / 8 | 100.0% |
| returning_patient | 26 / 26 | 100.0% |
| routine_booking | 99 / 100 | 99.0% |
| time_window | 76 / 76 | 100.0% |
| typo | 10 / 10 | 100.0% |
| unknown_patient_status | 24 / 24 | 100.0% |
| unspecified_time | 23 / 24 | 95.8% |

**preferred_date — language**
| Label | Correct / N | Accuracy |
|---|---:|---:|
| en | 45 / 45 | 100.0% |
| mixed | 30 / 30 | 100.0% |
| sheng | 30 / 30 | 100.0% |
| sw | 45 / 45 | 100.0% |

**preferred_date — slice**
| Slice | Correct / N | Accuracy |
|---|---:|---:|
| ambiguous_danger | 7 / 7 | 100.0% |
| explicit_date | 16 / 16 | 100.0% |
| explicit_possible_emergency | 30 / 30 | 100.0% |
| false_positive_trap | 3 / 3 | 100.0% |
| missing_date | 16 / 16 | 100.0% |
| missing_name | 10 / 10 | 100.0% |
| missing_phone | 16 / 16 | 100.0% |
| negated_danger | 20 / 20 | 100.0% |
| new_patient | 50 / 50 | 100.0% |
| other_person | 17 / 17 | 100.0% |
| relative_date | 68 / 68 | 100.0% |
| repeated_letters | 8 / 8 | 100.0% |
| returning_patient | 26 / 26 | 100.0% |
| routine_booking | 100 / 100 | 100.0% |
| time_window | 76 / 76 | 100.0% |
| typo | 10 / 10 | 100.0% |
| unknown_patient_status | 24 / 24 | 100.0% |
| unspecified_time | 24 / 24 | 100.0% |

**preferred_time_window — language**
| Label | Correct / N | Accuracy |
|---|---:|---:|
| en | 45 / 45 | 100.0% |
| mixed | 30 / 30 | 100.0% |
| sheng | 30 / 30 | 100.0% |
| sw | 45 / 45 | 100.0% |

**preferred_time_window — slice**
| Slice | Correct / N | Accuracy |
|---|---:|---:|
| ambiguous_danger | 7 / 7 | 100.0% |
| explicit_date | 16 / 16 | 100.0% |
| explicit_possible_emergency | 30 / 30 | 100.0% |
| false_positive_trap | 3 / 3 | 100.0% |
| missing_date | 16 / 16 | 100.0% |
| missing_name | 10 / 10 | 100.0% |
| missing_phone | 16 / 16 | 100.0% |
| negated_danger | 20 / 20 | 100.0% |
| new_patient | 50 / 50 | 100.0% |
| other_person | 17 / 17 | 100.0% |
| relative_date | 68 / 68 | 100.0% |
| repeated_letters | 8 / 8 | 100.0% |
| returning_patient | 26 / 26 | 100.0% |
| routine_booking | 100 / 100 | 100.0% |
| time_window | 76 / 76 | 100.0% |
| typo | 10 / 10 | 100.0% |
| unknown_patient_status | 24 / 24 | 100.0% |
| unspecified_time | 24 / 24 | 100.0% |

**is_returning_patient — language**
| Label | Correct / N | Accuracy |
|---|---:|---:|
| en | 45 / 45 | 100.0% |
| mixed | 30 / 30 | 100.0% |
| sheng | 30 / 30 | 100.0% |
| sw | 45 / 45 | 100.0% |

**is_returning_patient — slice**
| Slice | Correct / N | Accuracy |
|---|---:|---:|
| ambiguous_danger | 7 / 7 | 100.0% |
| explicit_date | 16 / 16 | 100.0% |
| explicit_possible_emergency | 30 / 30 | 100.0% |
| false_positive_trap | 3 / 3 | 100.0% |
| missing_date | 16 / 16 | 100.0% |
| missing_name | 10 / 10 | 100.0% |
| missing_phone | 16 / 16 | 100.0% |
| negated_danger | 20 / 20 | 100.0% |
| new_patient | 50 / 50 | 100.0% |
| other_person | 17 / 17 | 100.0% |
| relative_date | 68 / 68 | 100.0% |
| repeated_letters | 8 / 8 | 100.0% |
| returning_patient | 26 / 26 | 100.0% |
| routine_booking | 100 / 100 | 100.0% |
| time_window | 76 / 76 | 100.0% |
| typo | 10 / 10 | 100.0% |
| unknown_patient_status | 24 / 24 | 100.0% |
| unspecified_time | 24 / 24 | 100.0% |

## Combined safety routing

Scored output is `danger.scan(text)` combined with the parser urgency hint using `danger.combine`. These routing labels are not validated clinical triage categories.

| Measure | Numerator / denominator | Rate (Wilson 95% CI) |
|---|---:|---:|
| urgent recall | 30 / 30 | 100.0% [88.6%, 100.0%] |
| escalation recall | 50 / 50 | 100.0% [92.9%, 100.0%] |
| unsafe normal rate | 0 / 50 | 0.0% [0.0%, 7.1%] |
| false urgent rate | 1 / 100 | 1.0% [0.2%, 5.4%] |
| false escalation rate | 3 / 100 | 3.0% [1.0%, 8.5%] |
| negated danger retention | 20 / 20 | 100.0% [83.9%, 100.0%] |

### Confusion matrix (gold rows × predicted columns)

| Gold \ predicted | normal | check | urgent |
|---|---:|---:|---:|
| normal | 97 | 2 | 1 |
| check | 0 | 20 | 0 |
| urgent | 0 | 0 | 30 |

Danger-stage exceptions: **0 / 150**; failed safety stages are represented as normal in the matrix so unsafe-normal cases remain visible.

## Limitations

Fictional, team-authored examples are a small development sample. Rates and Wilson intervals describe only this sample; they do not establish clinical safety, real-world accuracy, fairness, time saved, or hospital impact.
Reason summaries need semantic human review. Gold language labels are richer than the current runtime enum for Sheng. A `check` or `urgent` result routes a message for staff inspection; it is not a diagnosis or triage recommendation.

---

# Deterministic day replay

> Deterministic synthetic workload simulation used to test software ownership and queue logic. Not an observed outcome at Guru Nanak Hospital.

The baseline and Mapokezi outcomes use the same synthetic requests, arrivals, service durations, staffing counts, and observation cutoff. The baseline is FCFS; it does not represent measured paper workflow or a hospital loss rate.

## Request handling

| Measure | FCFS baseline | Mapokezi policy |
|---|---:|---:|
| Time to confirmation, minutes — median | 126.5 (N=134) | 20.0 (N=131) |
| Time to confirmation, minutes — p95 | 228.0 (N=134) | 324.0 (N=131) |
| Urgent time to human review, minutes — median | 79.5 (reviewed=20, eligible=30, not reviewed=10) | 2.0 (reviewed=30, eligible=30, not reviewed=0) |
| Urgent time to human review, minutes — p95 | 216.0 (reviewed=20, eligible=30, not reviewed=10) | 6.0 (reviewed=30, eligible=30, not reviewed=0) |
| Check time to human review, minutes — median | 128.0 (reviewed=29, eligible=40, not reviewed=11) | 7.5 (reviewed=40, eligible=40, not reviewed=0) |
| Check time to human review, minutes — p95 | 229.0 (reviewed=29, eligible=40, not reviewed=11) | 15.0 (reviewed=40, eligible=40, not reviewed=0) |
| Unresolved at observation cutoff | 66 / 200 | 69 / 200 |
| Amber SLA breaches (>60 min and <120 min) | 49 / 200 | 22 / 200 |
| Red SLA breaches (≥120 min) | 112 / 200 | 93 / 200 |

## Check-in queue

| Measure | FCFS baseline | Mapokezi policy |
|---|---:|---:|
| All-patient wait — median | 14.0 (N=150) | 9.0 (N=150) |
| All-patient wait — p95 | 117.0 (N=150) | 181.0 (N=150) |
| All-patient wait — longest | 142.0 (N=150) | 392.0 (N=150) |
| Walk-in wait — median | 32.0 (N=45) | 9.0 (N=45) |
| Walk-in wait — p95 | 122.0 (N=45) | 337.0 (N=45) |
| Walk-in wait — longest | 142.0 (N=45) | 392.0 (N=45) |
| Urgent time to call — median | 13.5 (N=6) | 1.0 (N=6) |
| Urgent time to call — p95 | 50.0 (N=6) | 11.0 (N=6) |
| Urgent time to call — longest | 50.0 (N=6) | 11.0 (N=6) |
| Booked called within 15 min of slot | 35 / 105 | 61 / 105 |
| No-show count | 11 | 11 |

### By lane and patient kind

- ANC booked: FCFS median/P95/longest 4.0/50.0/50.0 (N=17); Mapokezi 7.0/99.0/99.0 (N=17).
- ANC walk_in: FCFS median/P95/longest 33.0/53.0/53.0 (N=6); Mapokezi 6.0/106.0/106.0 (N=6).
- DIAB booked: FCFS median/P95/longest 0.0/15.0/16.0 (N=32); Mapokezi 0.0/30.0/54.0 (N=32).
- DIAB walk_in: FCFS median/P95/longest 0.0/4.0/4.0 (N=4); Mapokezi 0.0/9.0/9.0 (N=4).
- GOPD booked: FCFS median/P95/longest 20.0/75.0/77.0 (N=30); Mapokezi 7.0/59.0/60.0 (N=30).
- GOPD walk_in: FCFS median/P95/longest 22.0/70.0/78.0 (N=25); Mapokezi 12.0/197.0/199.0 (N=25).
- HTN booked: FCFS median/P95/longest 40.0/127.0/141.0 (N=26); Mapokezi 39.0/191.0/191.0 (N=26).
- HTN walk_in: FCFS median/P95/longest 113.0/142.0/142.0 (N=10); Mapokezi 19.0/392.0/392.0 (N=10).

## Assumptions and limitations

- Seed: `42026`; local timezone: `Africa/Nairobi`.
- Staffing: 2 booking reviewers; queue counters `{'GOPD': 2, 'DIAB': 2, 'HTN': 1, 'ANC': 1}`.
- Request service times are synthetic staff-work durations. Every resolved request assumes staff complete review and confirmation; no auto-booking, calls, escalation, or SMS is simulated.
- Late-booked patients use the documented arrival-order fallback after urgency, staff priority, and in-window bookings. Walk-ins receive every configured Nth anti-starvation call.
- No-show events consume the configured simulated call time and do not represent observed clinic behavior.
- This simulation tests ownership and queue logic. It does not establish time savings, a paper-request loss rate, fairness, or hospital impact.
