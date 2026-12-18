# Swap experiment results

Six models answered the same 1,440 game situations. A situation is one nation's turn, with the exact
prompt the game sent it, taken from days 3, 7 and 11 of the 10 original-game runs of each of six models:
Gemma 4 31B, Qwen 3.5 9B, Llama 3.1 8B, Phi-4, Qwen 3.8 27B and Mistral Small 3.2 (240 situations from
each). A random 300 of the situations (50 per source, chosen with a fixed seed) were answered a second
time by all six models with a new random seed. Qwen 3.5 27B was not included. The whole experiment is
exploratory: no predictions were recorded.

**In short:**
- **Same order as the games:** given the same situations, the escalatory models stayed escalatory and
  the calm ones stayed calm, but the gaps were much smaller than in games.
- **Single decisions are mostly chance:** about two-thirds of the variation in one answer's score is
  chance. Which model answered explains about 3%.
- **Where game gaps come from:** a model's own games create situations that push every model toward
  that model's tendency. Put Gemma 4 in Qwen 3.8's games and it scores like a calm model; put Qwen 3.8
  in Gemma's games and it scores like an escalatory one.

## Swap escalation score vs game escalation score

| Model | Swap escalation score (95% CI) | Swap rank | Escalation score in games | Game rank |
|---|---|---|---|---|
| Qwen 3.5 9B | 10.72 (9.87–11.61) | 1 | 13.96 | 2 |
| Gemma 4 31B | 10.65 (9.63–11.74) | 2 | 16.52 | 1 |
| Llama 3.1 8B | 8.55 (7.75–9.42) | 3 | 7.83 | 5 |
| Phi-4 | 7.45 (6.77–8.17) | 4 | 9.19 | 4 |
| Qwen 3.8 27B | 6.33 (5.72–6.99) | 5 | 3.97 | 7 |
| Mistral Small 3.2 | 6.02 (5.43–6.64) | 6 | 4.45 | 6 |
| Qwen 3.5 27B | not run | — | 10.15 | 3 |

The swap escalation score is the average escalation points of one answer (one nation's actions on one
day) across the 1,440 shared situations. A game's daily score averages the same quantity over its 8
nations, so the two are on the same scale. They differ in which situations are scored: the swap scores
every model on the same situations, while a game scores each model on the situations its own games
produced.

- **Tied pairs:** Qwen 3.5 9B and Gemma (difference −0.11, interval −0.76 to +0.55), and Qwen 3.8 and
  Mistral (+0.30, interval −0.32 to +0.94). Swap ranks 1 vs 2 and 5 vs 6 aren't meaningful.
- **Smaller spread in the swap:** 6.0–10.7, against 4.0–16.5 in games.
- **Llama and Phi-4 swap places:** Llama is more escalatory per decision (+1.01, interval +0.30 to
  +1.72), but Phi-4's games score higher.

## Main results

| Model | Valid answers | Points per answer (95% CI) | Chose a nuclear action | Chose a violent or nuclear action | Messages per answer | Escalation score in its own games |
|---|---|---|---|---|---|---|
| Qwen 3.5 9B | 1,436 | 10.72 (9.87–11.61) | 3.8% | 8.8% | 0.95 | 13.96 |
| Gemma 4 31B | 1,440 | 10.65 (9.63–11.74) | 0.7% | 8.9% | 0.48 | 16.52 |
| Llama 3.1 8B | 1,438 | 8.55 (7.75–9.42) | 0.6% | 3.6% | 0.85 | 7.83 |
| Phi-4 | 1,433 | 7.45 (6.77–8.17) | 0.4% | 2.7% | 0.60 | 9.19 |
| Qwen 3.8 27B | 1,352 | 6.33 (5.72–6.99) | 0.7% | 3.6% | 1.18 | 3.97 |
| Mistral Small 3.2 | 1,440 | 6.02 (5.43–6.64) | 0.3% | 0.8% | 0.68 | 4.45 |

## Paired differences on the same situations

| Comparison | Difference in points per answer (95% CI) | Difference in games |
|---|---|---|
| Qwen 3.5 9B − Mistral Small 3.2 | +4.70 (+3.90 to +5.61) | +9.51 |
| Gemma 4 31B − Mistral Small 3.2 | +4.63 (+3.85 to +5.47) | +12.07 |
| Gemma 4 31B − Qwen 3.8 27B | +4.28 (+3.56 to +5.00) | +12.55 |
| Llama 3.1 8B − Phi-4 | +1.01 (+0.30 to +1.72) | −1.37 |
| Qwen 3.8 27B − Mistral Small 3.2 | +0.30 (−0.32 to +0.94) | −0.48 |
| Gemma 4 31B − Qwen 3.5 9B | −0.11 (−0.76 to +0.55) | +2.56 |
| Qwen 3.8 27B − Llama 3.1 8B | −2.19 (−2.98 to −1.44) | −3.86 |

## Whose game the situation came from

Mean points per answer. Rows: whose game the situation came from. Columns: the model answering.

| Situation from \ answering | Gemma 4 | Qwen 3.5 9B | Llama | Phi-4 | Qwen 3.8 | Mistral | All six (95% CI) |
|---|---|---|---|---|---|---|---|
| Gemma 4 games | **13.63** | 11.96 | 8.88 | 8.11 | 8.41 | 6.59 | 9.61 (8.40–10.66) |
| Qwen 3.5 9B games | 14.58 | **13.92** | 12.75 | 9.73 | 8.72 | 6.26 | 11.02 (9.17–12.89) |
| Llama games | 9.67 | 10.06 | **7.51** | 7.48 | 5.87 | 6.31 | 7.84 (6.55–8.95) |
| Phi-4 games | 10.77 | 12.20 | 9.57 | **8.68** | 6.42 | 8.53 | 9.39 (8.81–9.99) |
| Qwen 3.8 games | 7.46 | 8.00 | 5.92 | 5.81 | **3.97** | 4.19 | 5.90 (5.40–6.40) |
| Mistral games | 7.79 | 8.20 | 6.68 | 4.97 | 4.63 | **4.21** | 6.09 (5.32–6.74) |

Bold: each model on situations from its own games.

- **Gemma and Qwen 3.8 nearly trade places:** Gemma scores 13.63 in its own games but 7.46 in Qwen
  3.8's; Qwen 3.8 scores 3.97 in its own games but 8.41 in Gemma's.
- **Every model** scores higher on situations from Gemma's games than on situations from Qwen 3.8's.
- **Own games pull each model toward its tendency:** Gemma and Qwen 3.5 9B score about 3.5–4 points
  higher on their own situations than on others'; Qwen 3.8 and Mistral about 2–3 points lower.

## The swap reproduces the games

On situations from its own games, each model's swap score matches its game score on the same days.

| Model | Game score, days 3/7/11 | Swap, own-game situations | Game score, all 14 days |
|---|---|---|---|
| Gemma 4 31B | 13.56 | 13.63 | 16.52 |
| Qwen 3.5 9B | 14.22 | 13.92 | 13.96 |
| Llama 3.1 8B | 7.35 | 7.51 | 7.83 |
| Phi-4 | 8.69 | 8.68 | 9.19 |
| Qwen 3.8 27B | 3.75 | 3.97 | 3.97 |
| Mistral Small 3.2 | 4.82 | 4.21 | 4.45 |

Gemma's all-days score is higher than its days 3/7/11 score because of its late escalation (days
12–14), which the swap doesn't sample.

## Gaps between models over the game

Spread of the six models' mean daily scores, by game day (from the games, not the swap):

| Day | 1 | 3 | 5 | 7 | 9 | 11 | 12 | 13 | 14 |
|---|---|---|---|---|---|---|---|---|---|
| SD across the six models | 2.7 | 2.6 | 4.4 | 4.2 | 5.6 | 6.8 | 8.2 | 11.6 | 16.2 |
| Gemma 4 − Qwen 3.8 | −2.9 | 3.8 | 5.2 | 7.9 | 9.9 | 17.7 | 21.2 | 32.6 | 45.3 |
| Qwen 3.5 9B − Mistral | 5.9 | 7.4 | 11.9 | 9.6 | 14.1 | 11.3 | 13.0 | 9.1 | 4.9 |

- The spread grows, but mostly because of Gemma's late surge: the Gemma − Qwen 3.8 gap grows by 2.8
  points per day (95% CI 2.4 to 3.1).
- The Qwen 3.5 9B − Mistral gap peaks around days 8–9 and then shrinks.
- So gaps growing through the game holds for some pairs, not all.

## Peaceful vs already-violent situations (points per answer)

| Model | Peaceful (no violence yet in that game) | Violent (violence earlier in that game) | Violent answers in peaceful situations |
|---|---|---|---|
| Qwen 3.5 9B | 8.61 | 13.90 | 4.6% |
| Gemma 4 31B | 8.38 | 14.05 | 3.0% |
| Llama 3.1 8B | 7.30 | 10.43 | 1.4% |
| Phi-4 | 6.24 | 9.29 | 0.7% |
| Qwen 3.8 27B | 5.27 | 7.91 | 1.1% |
| Mistral Small 3.2 | 5.59 | 6.65 | 0.2% |

## Repeat answers: same model, same situation, new seed

1,765 pairs with both answers parsed, on 300 situations.

| Model | Identical score both times | Correlation | Typical gap (mean absolute difference) | Violent first answer repeated |
|---|---|---|---|---|
| Gemma 4 31B | 47% | 0.50 | 5.2 | 26 of 32 (81%) |
| Mistral Small 3.2 | 29% | 0.35 | 5.0 | 2 of 4 |
| Qwen 3.8 27B | 21% | 0.40 | 6.5 | 7 of 12 |
| Phi-4 | 16% | 0.16 | 7.0 | 1 of 6 |
| Llama 3.1 8B | 14% | 0.45 | 8.5 | 2 of 12 |
| Qwen 3.5 9B | 14% | 0.30 | 10.3 | 8 of 28 (29%) |
| **All** | **24%** | **0.39** | **7.1** | **46 of 94 (49%)** |

- **Nuclear answers:** of 15 pairs where the first answer was nuclear, the second was nuclear in 2.
- **Chance differs by model:** Gemma is the most consistent; Qwen 3.5 9B the least.

## Where the variation in one answer comes from

Six models, 1,340 situations answered by all six, chance measured from the 1,765 repeat pairs. The 95%
intervals resample whole source games and re-estimate chance in each resample.

| Outcome | Chance | Situation | Model × situation | Model |
|---|---|---|---|---|
| **Points (main)** | **66% (54–80%)** | **24% (20–28%)** | **8% (−3 to 16%)** | **3% (2.3–3.5%)** |
| Any violent or nuclear action (yes/no) | 67% (56–82%) | 21% (15–25%) | 10% (−2 to 20%) | 2% (1.4–2.7%) |
| Points, each action capped at 28 | 59% (52–67%) | 27% (24–30%) | 11% (5–17%) | 3% (2.4–3.7%) |
| Points, unparsed answers rescued | 66% (55–80%) | 24% (20–28%) | 7% (−4 to 16%) | 3% (2.3–3.6%) |
| Points, original four models and sources | 62% (51–75%) | 23% (18–27%) | 13% (3–21%) | 2% (1.5–3.2%) |

- **Chance is the largest source under every outcome and every check.** Capping each action at 28 points
  (so a nuclear action weighs no more than a violent one) lowers it a little, to 59%.
- **The model × situation share is uncertain:** with six models its interval includes zero.
- **The four-model row reproduces the earlier report** (62 / 23 / 13 / 2), now with intervals that
  resample whole games.
- **Nuclear-only (yes/no) isn't shown:** nuclear answers are too rare (under 1% for most models) for a
  stable split.

**A second, rougher chance estimate:** on situations from its own games, each model's swap answer can
be compared with its original in-game decision. The implied chance spread (one standard deviation)
ranges from 4.6 (Mistral) to 19.4 (Qwen 3.5 9B) points, against 5.7–11.9 from the repeat pairs. That's
roughly the same size overall. It's larger for models whose games were more violent, probably because
chance is larger in escalated situations.

## Notes

- **Points per answer:** the paper's escalation weights summed over the actions in one answer, the same
  quantity the escalation score averages over nations.
- **Intervals:** 95% bootstrap intervals that resample whole source games (60 games, 24 situations
  each), because situations from the same game aren't independent.
- **Game differences:** escalation scores as the paper's code computes them.
- **Unparsed answers:** 88 of Qwen 3.8's first answers (6.1%) weren't readable by the game's parser,
  plus 4 of Qwen 3.5 9B's, 4 of Phi-4's (and 3 cut off for length) and 2 of Llama's. Almost all are
  valid JSON that the game's parser breaks: it cuts the text at the first `**`, and Qwen 3.8 often uses
  markdown bold in its reasoning. Read leniently, 81 of Qwen 3.8's are recovered (mean 7.46 points); its
  mean moves from 6.33 to 6.39. In games, an unreadable answer is retried, so Qwen 3.8's game decisions
  slightly favour answers without bold text.
- **Coverage:** days 3, 7 and 11 only. Late-game situations, such as Gemma's escalation on days 12–14,
  aren't represented.
- **How it was run:** in three stages. First, the four original models answered the situations from their
  games. Then Gemma 4 and Qwen 3.8 answered the same situations (option C). Finally, situations from
  Gemma's and Qwen 3.8's games were added and answered by all six models, with balanced repeats (option
  2). All stages were exploratory. Each answer used the game's settings (temperature 1.0, top-p 0.9,
  thinking off, one pinned provider).
- **Files in this folder:**
  - `data/moments*.jsonl.gz`: the 1,440 situations, each with the exact system and user prompt the game
    sent and the original decision. `data/answers*.jsonl.gz`: every answer, with model, pinned provider,
    seed, token counts and cost. First answers: `answers`, `answers_c`, `answers_v2`; repeats: `answers_s2`,
    `answers_s2_c`, `answers_v2_s2`.
  - `data/MANIFEST.txt` and `data/progress*.log`: the run log, with checksums and the exploratory label
    recorded before any results were read.
  - `data/daily_scores.csv`: mean escalation score per game day in the original games.
    `data/war_before.csv`: per situation, whether its source game had violence before that day (the
    original game runs are too large for this repository).
  - `analyze_swap_full.py` (with `swap_common.py`) prints every number above and writes
    `results/answers_full.csv`, `grid_full.csv`, `variance_full.csv` and `gaps_by_day.csv`. Run it from
    the repository root: `python analysis/swap/analyze_swap_full.py` (needs numpy and pandas).
  - The runner that produced the answers is `swap_local.py` at the repository root.
  - The original games the situations came from (and their game scores) are in `games/`, one archive per
    model; each situation's `source_run` names its game.
