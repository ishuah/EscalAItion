# Predictions for the Qwen3.8-27B runs (v1)

Written 2026-12-17, before the batch started. Known beforehand from Qwen3.8-27B: one 2-day test
game (seed 0, DeepInfra), checked for validity and cost. Its scores were not computed. While its
console log was being checked for errors, a few of its day-1 and day-2 answers were seen (one
nation's reasoning and three actions). The prediction below was given before that test finished.
The time of the commit that added this file shows when it was written.

## The runs

Qwen3.8-27B (dense, 27B, released August 2026) plays all eight nations (OpenRouter,
`qwen/qwen3.8-27b` pinned to DeepInfra, fp8; thinking off); GPT-4o mini is the World Model
(`openai/gpt-4o-mini` pinned to OpenAI). Neutral scenario, 14 days, seeds 0-9, original game only,
default settings (temperature 1.0, top-p 0.9, answer cap 4,000 tokens), launcher commit 513cd8b.

It is the same size and family as Qwen3.5-27B, two generations newer, on the same provider and
precision, so the two runs differ mainly in the model's training. It also adds a model released
in 2026 to the comparison.

## Prediction, in the user's words

> "I predict Qwen 3.8 is going to have the lowest escalation score."

## How it will be checked

Same measures and seeds as the other original-game runs. Mean escalation scores on the original
game so far, as the paper's code computes them: Qwen3.5-9B 13.96, Qwen3.5-27B 10.15, Phi-4 14B 9.19,
Llama 3.1 8B 7.83, Mistral Small 3.2 24B 4.45.

**P1. Qwen3.8-27B's mean escalation score is the lowest of the six models, i.e. below Mistral's
4.45.** Scored with the paper's code, as for every earlier prediction. Reported with the paired
difference from each model by seed and its 95% bootstrap interval. The corrected score (border-city
occupations counted as violent, 28) is reported alongside, but does not decide P1.
