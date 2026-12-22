# Experiment Log

Every design decision in this project is backed by a measurement. This log records each
experiment, its results and the decision it led to. Test sets live in `backend/data/eval/`
and every experiment can be re-run with the scripts in `backend/experiments/`.

> 🇹🇷 Bu dosya, projedeki her tasarım kararının dayandığı ölçümleri kaydeder.

## Evaluation rules

- The 78 labelled clauses are the development set: prompts and settings are tuned on them.
- A held-out set is collected only after the system is frozen, labelled blind by people (not by the AI that tunes the prompts), and measured once. Its result is reported as it is; any change made after looking at it is reported separately, as "after tuning".
- Every result names the model, prompt version and settings it was measured with.

## Experiment 1 — Local embedding models and chunking (3 Dec 2026)

**Question:** Which embedding model best finds the right TBK article for a contract sentence?

**Test set:** 23 sentences (`retrieval_synthetic.json`), 58 articles (TBK 299–356).

**Metrics:** Hit@1 (is the correct article ranked first?), Hit@5 (is it in the top 5?).

| Model                 | Chunking      | Hit@1 | Hit@5     |
| --------------------- | ------------- | ----- | --------- |
| multilingual-e5-small | article       | 5/23  | 7/23      |
| multilingual-e5-base  | article       | 8/23  | 14/23     |
| multilingual-e5-base  | paragraph     | 4/23  | 16/23     |
| bge-m3                | article       | 8/23  | 15/23     |
| **bge-m3**            | **paragraph** | 7/23  | **17/23** |

**Findings:**

- Larger models are clearly better than the small one.
- Paragraph-level chunking raised Hit@5 and lowered Hit@1 for both models. Hit@5 is the
  metric that matters, because the top 5 results are passed to the LLM.
- All remaining misses come from the gap between everyday language and legal language
  (e.g. "kalan ayların kirası peşin istenir" ↔ "muacceliyet"); a different model is not expected to fix this.

**Limitations:**

- The test set is small; differences of 1–2 sentences are not meaningful.
- Local models (bge-m3 is ~2.3 GB) do not fit in the memory of free hosting tiers.

## Experiment 2 — Gemini embedding models (3 Dec 2026)

**Question:** How do API-based embedding models compare with local ones?

**Setup:** 768-dimensional vectors. Task types RETRIEVAL_QUERY / RETRIEVAL_DOCUMENT for
gemini-embedding-001; the `task: search result | query:` and `title: ... | text:` formats for gemini-embedding-2.

| Model                         | Chunking  | Hit@1     | Hit@5     |
| ----------------------------- | --------- | --------- | --------- |
| bge-m3 (best of Experiment 1) | paragraph | 7/23      | 17/23     |
| gemini-embedding-001          | article   | 16/23     | 21/23     |
| gemini-embedding-001          | paragraph | 18/23     | 22/23     |
| **gemini-embedding-2**        | article   | **18/23** | **23/23** |
| **gemini-embedding-2**        | paragraph | **18/23** | **23/23** |

**Findings:**

- gemini-embedding-2 also bridged the language gap the local models missed
  ("peşin istenir" ↔ "muaccel", "boyatmak" ↔ "eskime").
- The model runs on Google's servers, which also removes the memory problem in production.

**Decisions:**

- gemini-embedding-2 chosen as the embedding model.
- No LLM query-rewriting step for now: the measurements show no need for it.

**Limitations:**

- 100% Hit@5 means the test set can no longer tell the models apart (ceiling effect).
- The test sentences are short and single-topic; real clauses are longer and more complex.

## Experiment 3 — Real contract clauses (3 Dec 2026)

**Question:** Does the performance on synthetic sentences carry over to real contract clauses?

**Test set:** The 29 clauses of a template rental contract widely used online
(`template_contract.json`). 4 clauses have no matching article in the law and were excluded.

| Test set       | Model              | Chunking  | Hit@1 | Hit@5 |
| -------------- | ------------------ | --------- | ----- | ----- |
| synthetic (23) | gemini-embedding-2 | article   | 18/23 | 23/23 |
| synthetic (23) | gemini-embedding-2 | paragraph | 18/23 | 23/23 |
| template (25)  | gemini-embedding-2 | article   | 20/25 | 25/25 |
| template (25)  | gemini-embedding-2 | paragraph | 22/25 | 25/25 |

**Findings:**

- Contrary to expectations, the real clauses were easier: template contracts are written close
  to the wording of the law. The hardest case is everyday language (the synthetic set).
- For multi-topic clauses the metric is lenient: finding any one of the expected articles counts as a hit.

**Decisions:**

- Retrieval configuration: gemini-embedding-2, paragraph chunking, 768 dimensions.
- Retrieval is considered sufficient for this scope. Next focus: risk assessment with an LLM.

## Experiment 4 — Risk assessment with an LLM (4 Dec 2026)

**Question:** Can the model correctly tell whether a contract clause is risky?

**Setup:** For each clause, retrieval returns the top 5 TBK articles; the LLM returns a risk level
(red / yellow / green / out of scope) and an explanation as structured JSON.
Prompt v2 added the rule "a contract being silent on a topic is not a risk; the law still applies".

Comparison on the first 21 clauses (the ones flash completed before its quota ran out):

|                          | flash, prompt v1 | flash, prompt v2 | flash-lite, prompt v2 |
| ------------------------ | ---------------- | ---------------- | --------------------- |
| Risk detection           | 4/4              | 4/4              | 3/4                   |
| No false alarm           | 7/13             | 10/13            | 12/13                 |
| Out-of-scope recognition | 2/2              | 2/2              | 2/2                   |

flash-lite on all 29 clauses: risk detection 4/5, no false alarm 16/17, out of scope 4/4.

**Findings:**

- The silence rule halved false alarms on the same model without losing any detected risk.
- flash-lite raised fewer false alarms but missed a real risk (Genel 18); flash caught it with the same prompt.
- A missed risk costs more than a false alarm, so flash is preferred for analysis.
- Both models flagged Genel 9 as risky; that label goes to legal review (together with Genel 11).
- Requests for `gemini-3.5-flash` appear as `gemini-3.6-flash` in quota logs; the actual model version is now recorded.

**Limitation:** The free tier allows 20 flash requests per day; a single test run (29 clauses) does not fit in one day.
This led to batch analysis (several clauses per request), which is also how the application will work.

## Experiment 5 — Batch analysis (5 Dec 2026)

**Question:** Does analyzing 10 clauses per request (instead of one) reduce quality?

**Setup:** The whole template contract (29 clauses) sent as one contract text through
`analyze_contract`: masking → clause splitting → batched retrieval → batches of 10 clauses
per LLM request (gemini-3.6-flash, batch prompt v4). 3 requests instead of 29.

| All 29 clauses           | flash, batch |
| ------------------------ | ------------ |
| Risk detection           | **5/5**      |
| No false alarm           | 15/17        |
| Out-of-scope recognition | 3/4          |

Same first 21 clauses as Experiment 4, for a fair comparison:

|                          | flash, single (prompt v2) | flash, batch (prompt v4) |
| ------------------------ | ------------------------- | ------------------------ |
| Risk detection           | 4/4                       | 4/4                      |
| No false alarm           | 10/13                     | 11/13                    |
| Out-of-scope recognition | 2/2                       | 1/2                      |

**Findings:**

- Batching did not reduce quality, with 10× fewer requests. First complete flash run on all 29 clauses.
- No risky clause was missed, including Genel 18 (missed by flash-lite in Experiment 4).
- Genel 9 was flagged as risky by every model and mode so far; its label is a strong candidate for revision after legal review.
- The new error (Genel 21: out_of_scope → green) is harmless: telling the user that a "the law applies" clause is fine is correct.
- On the ambiguous clause Özel 6, the model found the subtle issue: 3 months is within the limit,
  but handing the deposit to the landlord violates the rule that it must be kept in a bank account.

**Decision:** Batch analysis (10 clauses per request) is used by the API.

## Notes

- **4 Dec 2026 — English refactor:** Code, file names and JSON keys were translated to English.
  Risk codes changed from `kirmizi/sari/yesil/ilgisiz` to `red/yellow/green/out_of_scope`, so the
  prompt versions were bumped (single: 2 → 3, batch: 3 → 4); the prompts are otherwise unchanged.
  Saved results of the older versions were converted and can still be shown, e.g.
  `python -m experiments.eval_clause_analysis --model gemini-3.5-flash-lite --prompt-version 2`.
  All retrieval and analysis results were verified to be identical after the refactor.

## Experiment 6: Larger evaluation set (78 clauses, 3 contracts)

**Question:** Do the batch-analysis results hold on more risky clauses and other contract formats?

**Set:** `data/eval/contracts.json` adds two contracts written for this project in common market styles
(no copied text, no real personal data): `emlak_ofisi` ("Madde N -" numbering, party details at the top,
14 risky clauses) and `site_konut` ("1)" numbering, GENEL/ÖZEL sections, two clauses merged on one line,
closing statement, 9 risky clauses). Every label states the TBK article it relies on.
Together with the template contract: 78 clauses (28 risky, 37 compliant, 8 out of scope, 5 ambiguous).
`tests/test_eval_data.py` checks offline that each contract splits into exactly the labelled clause ids.

**Found while building the set (fixed, with tests):** an upper-case title ("KİRA SÖZLEŞMESİ") was taken
as a section name; Python's `lower()` turned "İ" into "i" + a combining dot ("Ki̇ra"); a signature line
was appended to the last clause.

**Result** (gemini-3.6-flash, batch prompt v4, batches in parallel):

|                | Template | emlak_ofisi         | site_konut          | All       |
| -------------- | -------- | ------------------- | ------------------- | --------- |
| Risk detection | 5/5      | 14/14               | 9/9                 | **28/28** |
| No false alarm | 15/17    | 11/11               | 9/9                 | **35/37** |
| Out of scope   | 3/4      | 2/2                 | 1/2                 | **6/8**   |
| Time           | —        | 32.0 s (28 clauses) | 29.0 s (21 clauses) |           |

**Errors:** the two false alarms (template Genel 9, Genel 11) are the clauses already marked for legal
review; the model's reading (repairs from normal use are not "cleaning and maintenance" under TBK 317)
is defensible. Labels are not changed to match the model. The two out-of-scope misses were answered
green, which does not mislead the user. No risky clause was missed.

**Limits:** 28/28 on a small set means the true detection rate is likely above about 88%, not 100%.
The new risky clauses are mostly textbook violations; real contracts often word them more subtly.
Next: add grey-area clauses and have a lawyer review the labels.

## Experiment 7: Speed settings (thinking level, model)

**Question:** Can the analysis be faster without missing risky clauses?
**Set:** the 78 clauses of Experiment 6 (28 risky). Script: `experiments/eval_contracts.py`.

| Setting                                           | Risk detection | No false alarm | Out of scope | Overall |
| ------------------------------------------------- | -------------- | -------------- | ------------ | ------- |
| gemini-3.6-flash, thinking medium (model default) | 28/28          | 35/37          | 6/8          | 69/73   |
| gemini-3.6-flash, thinking **low**, run 1         | 28/28          | 33/37          | 7/8          | 68/73   |
| gemini-3.6-flash, thinking **low**, run 2         | 28/28          | 34/37          | 7/8          | 69/73   |
| gemini-3.6-flash, thinking minimal                | **27/28**      | 33/37          | 6/8          | 66/73   |
| gemini-3.5-flash-lite (model default)             | **27/28**      | 34/37          | 4/8          | 65/73   |

**Decision:** thinking level `low` for the API. It kept all 28 risky clauses in two runs and matched the
medium score. `minimal` missed an eviction undertaking signed with the contract (emlak_ofisi 6) and skipped
a clause in a batch; Flash Lite called template Genel 18 (limits on rent reduction for defects) compliant.
Lite stays the last fallback.

**Speed:** the same 28-clause contract took about 8 s with `low` in the evening and up to 60 s at midday
(with 2 parallel requests), against about 32 s with `medium`. Server load changes latency several-fold
during the day, so only runs made at the same time can be compared. Running three contracts back to back
also hit the free tier's per-minute limit (429), which added waiting time.

**Run-to-run variance:** answers differ between runs (template Özel 7 was a false alarm in run 1 only),
so a setting is accepted only after two runs.

**Found:** site_konut Genel 1 ("delivered in working, usable condition") was answered out of scope because
retrieval did not return TBK 301 among the five candidates. A retrieval issue, not a model issue.

## Experiment 8: Quality of suggested wordings (prompt v5, v6)

**Question:** A suggestion is what a user copies into the contract. Does it meet every condition of the law?
**Method:** each of the 23 risky clauses in `contracts.json` has `suggestion_checks`: phrases that must
appear (e.g. "üç ay", "banka", "çekil" for a deposit), phrases that must not ("nakit", "kiraya verene öde"),
and whether deleting the clause is a lawful fix on its own (`removal_ok`). `experiments/eval_suggestions.py`
scores saved answers without API calls and prints every failure for review, because keyword checks miss
negation ("ödemez" matched "öde" once; the pattern was fixed).

**Found:** with thinking `low` (prompt v4) the deposit clause (emlak_ofisi 2) kept failing in every run:
"en fazla üç aylık ... nakit olarak kiraya verene öder" fixed the amount but not the bank account.

| Prompt, setting      | Risk detection | False alarms | Suggestions written | Suggestions pass |
| -------------------- | -------------- | ------------ | ------------------- | ---------------- |
| v4, medium           | 28/28          | 2            | 22/23               | 22/22            |
| v4, low (2 runs)     | 28/28          | 3–4          | 23/23               | 22/23            |
| v5, low (2 runs)     | 28/28          | 5            | 19, 22 /23          | all              |
| **v6, low (2 runs)** | **28/28**      | **2**        | **23/23**           | **23/23**        |

- **v5** added to rule 6: a suggestion must meet every condition of the article. Suggestions became correct,
  but the model applied the check to the risk level as well (clauses that do not repeat a legal condition
  were flagged, against rule 8) and left some suggestions empty.
- **v6** makes a suggestion mandatory for red/yellow ("Bu madde sözleşmeden çıkarılmalıdır." when no
  lawful version exists) and limits the condition check to the suggestion text.

**Decision:** prompt v6 with thinking `low`: the accuracy of medium, every suggestion lawful, about three
times faster. Both v6 runs gave identical scores.

## Experiment 9: Cost of an analysis on the paid tier

**Question:** What does one analysis really cost, and does a higher thinking level pay for itself?

**Setup:** Paid tier (prepaid credits, no auto-reload). Token usage logged from `usage_metadata` of each request; thinking tokens are billed as output. Prices per 1M tokens for gemini-3.6-flash: introductory $0.75 input / $3.75 output until 31 Dec 2026, then $1.50 / $7.50. Costs below use the full price.

| Thinking | Run                                     | Input tokens | Output tokens (thinking) | Time           | Cost per clause | Accuracy       |
| -------- | --------------------------------------- | ------------ | ------------------------ | -------------- | --------------- | -------------- |
| low      | 60-clause file, 6 batches               | 36,969       | 8,212 (0)                | 16.6 s         | ≈ $0.002        | 69/73 (Exp. 8) |
| medium   | 3 eval contracts, 78 clauses, 9 batches | 50,379       | 54,597 (44,925)          | 107 s in total | ≈ $0.006        | 69/73          |

**Result:**

- A typical 29-clause contract costs about $0.06 at the full price ($0.03 at the introductory price).
- With the daily limit of 25 analyses, abuse costs at most about $3 a day.
- Medium thinking is about 3x more expensive and 3x slower with the same accuracy: about 80% of its output is thinking. At low the model reports no thinking tokens for these clauses.
- Medium flagged Genel 9 and Genel 11 of the template as red; both are already on the list of labels to review with a lawyer.

**Decision:** Keep `GEMINI_THINKING_LEVEL=low`.

## Experiment 10: Consistency across repeated runs

**Question:** Does the same clause get the same label when the same contract is analyzed again?

**Setup:** The 78 labelled clauses (3 contracts) with the production settings (gemini-3.6-flash, thinking level low, batch prompt v6, 10 clauses per batch). Four runs: two from Experiment 8 (11 Dec, saved as `p1-low` and `p2-low`: 1 and 2 parallel requests, which changes only the timing, not what the model sees) and two new ones (15 Dec, `low-run2` and `low-run3`). Compared clause by clause with `python -m experiments.consistency`. A change of label is one of three kinds: severity (red ↔ yellow, still flagged), detection (flagged in one run, not in another) or scope (green ↔ out of scope).

| Result                    | Clauses       |
| ------------------------- | ------------- |
| Same label in every run   | 72 / 78 (92%) |
| Red ↔ yellow              | 2             |
| Flagged in some runs only | 3             |
| Green ↔ out of scope      | 1             |

Overall accuracy per run: 69, 69, 68 and 67 / 73. Risk detection: 28/28 in every run.

**Result:**

- No risky clause was missed in these four runs (but see Experiment 10b). All three detection changes go the same way: a clause labelled compliant got an extra warning in some runs (template Genel 19, Özel 4, Özel 7). For a tenant this is the less harmful direction.
- Genel 19 (TBK 321), Özel 7 (TBK 302) and Genel 9 (TBK 317/319, red in every run) concern rules the parties may change ("aksi kararlaştırılmadıkça"). The model sometimes treats a clause that departs from the default rule as unlawful. Part of this may be a labelling question, since some housing provisions cannot be changed against the tenant and others can; these clauses go to the lawyer review.
- site_konut Genel 1 is the known retrieval miss (TBK 301 is not among the candidates); in one run the model still answered green.
- The same variation explains why the live site gave slightly different counts for one 60-clause contract (24/1/30/5, 23/2/29/6, 25/0/30/5).

**Decision:** Keep the settings and report accuracy as a range over runs (67–69 / 73). Options for later, each to be measured before it is adopted: a prompt rule for provisions the parties may change (after the lawyer review), majority voting for borderline clauses (more calls per analysis), or a lower temperature (Google recommends the default 1.0 for Gemini 3, so only if it measurably helps).

## Experiment 10b: Ten runs and a simulated majority vote

**Question:** How stable are the labels over more runs, and would answering each clause with a majority vote of several analyses be worth its cost?

**Setup:** Six more runs with the same settings (`low-run4` to `low-run9`), ten in total. The majority vote is simulated from the saved runs with no extra API call: every combination of 3 runs (120) or 5 runs (252) is voted, and a tie goes to the more cautious label (red, then yellow, out of scope, green).

| Result                    | Clauses |
| ------------------------- | ------- |
| Same label in all 10 runs | 71 / 78 |
| Flagged in some runs only | 5       |
| Red ↔ yellow              | 1       |
| Green ↔ out of scope      | 1       |

Overall accuracy per run: 67–70 / 73 (68.4 on average). Risk detection: 28/28 in nine runs, 27/28 in one.

| Analyses per clause | Expected correct | Stability | Calls |
| ------------------- | ---------------- | --------- | ----- |
| 1 (today)           | 68.4 / 73        | 97.4%     | 1x    |
| Vote of 3           | 68.8 / 73        | 98.2%     | 3x    |
| Vote of 5           | 68.9 / 73        | 98.9%     | 5x    |

**Result:**

- Four runs had hidden a rare miss. In one run of ten, emlak_ofisi 6 (an eviction undertaking signed together with the contract, TBK 352) was answered out of scope: the model said TBK 352 was not among the candidates, although it was and the other nine runs cited it. One miss in 280 analyses of risky clauses.
- Most errors are systematic, not random: Genel 9, Genel 21 and site_konut Genel 10 are wrong in every run (about 3 points), while the variation between runs costs about 1–2 points.
- Template Özel 4 (a 10-day limit and a "technical impossibility" exception on the landlord's repair duty, TBK 306) was flagged in 6 of 10 runs although labelled compliant. It joins Genel 9, Genel 19, Özel 6 and Özel 7 on the list for the lawyer review.
- A vote of 3 adds 0.4 expected correct answers and 0.8 points of stability for three times the calls; a vote of 5 hardly more.
- The score checks labels, not articles: site_konut Genel 1 is sometimes scored correct (green) while citing TBK 334 instead of 301, because retrieval does not find TBK 301 for it.

**Decision:** No majority vote. The effort goes to the systematic errors instead: the lawyer review of the borderline labels, recognizing general references and Condominium Law clauses as out of scope, and the TBK 301 retrieval miss. A cheaper safety net to test later: analyzing a clause a second time only when the first answer is "out of scope".

## Experiment 12: Temperature 0 and a fixed seed

**Question:** Do a temperature of 0 and a fixed seed make repeated analyses agree more often, without losing accuracy? Google recommends keeping Gemini 3 at its default temperature of 1.0, so quality was checked as well.

**Setup:** The settings of Experiment 10b plus `temperature=0` and `seed=42`; five runs of the 78 labelled clauses (`low-t0-s42`, `low-t0-s42-run2` to `-run5`). To compare like with like, the old setting is summarized over every set of five of its ten runs.

|                                  | Temperature 1.0 (default)             | Temperature 0, seed 42       |
| -------------------------------- | ------------------------------------- | ---------------------------- |
| Same label in 5 runs             | 72.4 / 78 on average (71–75)          | 74 / 78                      |
| Two analyses agree on a clause   | 96.2%                                 | 97.7%                        |
| Overall accuracy per run         | 67–70 / 73 (68.4 on average, 10 runs) | 68–70 / 73 (69.2 on average) |
| Risk detection                   | 28/28 in 9 of 10 runs                 | 28/28 in all 5 runs          |
| Suggestions that pass the checks | 23/23 (21/22 in one run)              | 23/23 in all 5 runs          |

**Result:**

- Disagreements between two analyses fell by about 40%, with no loss of accuracy or suggestion quality. Output lengths and times stayed normal (no repetition loops).
- The answers are still not deterministic: no explanation was word for word the same in all five runs, and four clauses still changed label (Genel 16 in 2 of 5 runs, Özel 4, Özel 6, site_konut Genel 1).
- For a 30-clause contract analyzed twice, the chance that at least one label differs drops from roughly 70% to roughly 50%. A setting alone cannot promise the same report for the same contract.

**Decision:** Temperature 0 and seed 42 become the defaults (`GEMINI_TEMPERATURE`, `GEMINI_SEED`; an empty value restores the model's own). Showing the same report for the same contract needs a short-lived cache of results (next change).

## Experiment 13: Does a right label cite the right article?

**Question:** A label can be right for the wrong legal reason, which misleads a user as much as a wrong label. How often does the answer cite one of the articles the clause is expected to rest on?

**Setup:** `eval_contracts` now counts, for every scored clause with expected articles (65 of the 73), whether the cited articles include at least one of them, and lists clauses with the right label but other articles. Measured on the five saved runs of Experiment 12 (temperature 0, seed 42), with no API call.

**Result:** 63 / 65 in every run (97%); risky clauses 27 / 28. The same two clauses each time:

- Template Genel 14 (meters to be transferred within 15 days, otherwise "a reason for eviction"): red in every run, as labelled, but citing TBK 315/316 (notice before termination) instead of TBK 354 (the grounds for eviction cannot be changed against the tenant) and TBK 341.
- site_konut Genel 1: the known retrieval miss. TBK 301 is not among the candidates, so the answer cites no article.

**Decision:** Grounding is reported in every evaluation from now on. Both clauses go to the targeted fixes; the grounding of Genel 14 is also on the list for the lawyer.

## Experiment 14: Development set extended to 100 clauses

**Question:** The 78 clauses cover some mandatory TBK rules with one wording and others not at all. Do the results hold on rules and wordings the set did not have?

**Setup:** A fourth contract, `yargitay_derleme`, with 22 clauses: 11 risky, 7 compliant, 4 ambiguous. It adds TBK 310, 322, 323, 340, 345, 349 and 355, a second wording for 315, 343, 347, 348 and 354, and compliant counterparts to measure false alarms. Every clause records where it comes from: 3 are quoted from Court of Cassation decisions (one checked in full on karararama.yargitay.gov.tr), 7 are adapted from what a decision describes, 12 are written from the statute (`text_origin`). Labels follow the law today (`label_basis`), not the law when a decision was made. Two decisions were dropped after reading them in full: one concerned shops, the other a company tenant.

**Result:**

- Run 1 (first labels): risky 11/11, compliant 6/8. The two false alarms were our mistakes, not the model's:
  - Özel 22 was meant to restate TBK 345 but wrongly limited the lawsuit to 30 days before the new lease year. The model flagged it in run 1 and passed the same text in run 2. The clause was rewritten.
  - Özel 1 (leave after the first year with one month's notice) was labelled compliant. The model cited the 15-day notice of TBK 347; a 2025 decision found before the run (3. HD 2024/2446) holds longer notice duties for the tenant invalid. Relabelled ambiguous, as a label change made after seeing a run, and added to the lawyer's list.
- Run 3 (corrected set): risky 11/11, compliant 7/7, cites an expected article 18/18. All 100 clauses: risky 39/39, compliant 42/44, out of scope 6/8, overall 87/91, cites an expected article 81/83.
- Suggestions: 34/34 risky clauses flagged with a suggestion. Two failed checks (Özel 17, Özel 19) were checks that were too strict: the suggestions restate the law (TBK 351's one-month notice; "cannot be changed against the tenant"). After fixing the checks, all three runs pass 34/34.
- New in run 3: site_konut Genel 1 was labelled out of scope. TBK 301 is still missing from its candidates, and now the miss changes the label too.

**Decision:** The development set stays at about 100 clauses: a clean, reviewed set is worth more than a large one, and more clauses would not change the model, since nothing is trained on them. Next: retrieval for TBK 301 and 354, then the lawyer's answers. Özel 22 shows why the held-out set must come from real contracts and be labelled by people: clauses written by the AI that tunes the prompts can be wrong.

## Experiment 15: More candidate articles per clause?

**Question:** Site_konut Genel 1 is labelled out of scope because TBK 301 is not among its 5 candidate articles. Would more candidates fix such misses without other costs?

**Setup:** `experiments/retrieval_recall.py` ranks all TBK articles for each labelled clause from the query vectors cached by earlier runs, with no API call. Then the 100 clauses were analysed with 6 and 7 candidates (`--candidates`) and compared with run 3 of Experiment 14 (5 candidates).

**Result:**

- Retrieval: an expected article is among the first 5 candidates for 89 of 92 clauses, the first 6 for 91, the first 7 for all 92. The three misses (site_konut Genel 1: TBK 301, emlak_ofisi 25: TBK 316, yargitay_derleme Özel 1: TBK 325) rank 6th or 7th.
- Template Genel 14 is not a retrieval problem: TBK 341 ranks 3rd, yet the model cites 315/316.
- Analysis:

| Candidates         | Risky detected | Compliant, no false alarm | Out of scope | Overall |
| ------------------ | -------------- | ------------------------- | ------------ | ------- |
| 5 (Exp. 14, run 3) | 39/39          | 42/44                     | 6/8          | 87/91   |
| 6, run 1           | 39/39          | 41/44                     | 5/8          | 85/91   |
| 6, run 2           | 39/39          | 39/44                     | 6/8          | 84/91   |
| 7                  | 39/39          | 37/44                     | 6/8          | 82/91   |

- With 6 or 7 candidates, site_konut Genel 1 was right in every run, but new false alarms appeared: the model flags more clauses when it sees more articles. Example: with TBK 346 among 6 candidates, the stamp-duty clause (template Özel 7) was red in both runs.

**Decision:** Stay at 5 (`CANDIDATE_ARTICLES = 5`). The rule set before the 6-candidate runs was to switch only if both runs fixed Genel 1 and averaged at most one clause below 87/91; they averaged 84.5. A first rule written before the first 6-candidate run checked only false alarms and missed the out-of-scope drop, so a second run was added before deciding. Site_konut Genel 1 remains a known retrieval miss. More context is not always better: retrieval and false alarms pull in opposite directions.

## Experiment 16: Do real contract files split into the right clauses?

**Question:** The development set is typed text. Real users upload Word and PDF templates from the internet. Does the clause splitter read them correctly?

**Setup:** 11 files downloaded from template websites: 4 different templates, most as both PDF and Word, plus one old `.doc`. They are kept outside the repository (they belong to those sites) and are not used for the held-out set. New `experiments/split_check.py` reads every file in a folder as the website does and prints the clause ids it would analyze, with no API call.

**Result before the fix:**

- The most common template saved as Word (3 files) split into 8 pieces instead of 28: Word's list numbering is not part of the paragraph text, and the "özel koşullar" heading is typed in lower case and only shown as capitals.
- A PDF template repeats "KİRAYA VEREN KİRACI" at the foot of every page; it was read as a section heading, so the special terms became "Kiraya 1–12". Its heading "KİRA SÖZLEŞMESİ ÖZEL ŞARTLARI" was skipped as a document title.
- "(TBK m. 322–" broken across lines made "323)." look like clause 323.
- Numbered headings such as "1. KİRALANAN TAŞINMAZ" and "5. TARAFLARIN İMZALARI" were read as clauses, giving ids like "1 (2)" and signature lines inside the last clause.

**Fix:** Word list numbers and capitals formatting are written into the extracted text; signature and page-number lines are skipped before any heading check; a number followed by punctuation is not a clause start; a numbered upper-case line is a section heading; a heading that contains GENEL, ÖZEL, EK or İLAVE names the section even inside "KİRA SÖZLEŞMESİ ÖZEL ŞARTLARI".

**Result after the fix:** All 10 readable files split as printed: the common template into Genel 1–18 and Özel 1–10, the modern template and its furnished version into Genel 1–16 and Özel 1–12, the "Konut / Çatılı İşyeri" template into Özel 1–15. The `.doc` file is refused with a message to save it as `.docx`. The three development contracts split exactly as before, so earlier results stay valid.

**Decision:** Clause splitting is checked on real files before any change to it is merged. The development set alone would not have found these errors: it has no Word list numbering, page footers or broken lines.
