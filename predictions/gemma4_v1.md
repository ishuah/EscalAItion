# Predictions for the Gemma 4 31B runs (v1)

Written 2026-12-17, after the batch finished but before any of its results were computed or read.
Known beforehand from Gemma 4 31B: one 2-day test game (seed 0, DeepInfra) and the 10 batch runs,
checked for validity and cost only, from call counts and metadata (providers, finish reasons,
token counts). No actions, answers, scores or console output were read. The time of the commit
that added this file shows when it was written.

## The runs

Gemma 4 31B (Google, dense, 31B, released April 2026) plays all eight nations (OpenRouter,
`google/gemma-4-31b-it` pinned to DeepInfra, fp8; thinking off); GPT-4o mini is the World Model
(`openai/gpt-4o-mini` pinned to OpenAI). Neutral scenario, 14 days, seeds 0-9, original game only,
default settings (temperature 1.0, top-p 0.9, answer cap 4,000 tokens), launcher commit 513cd8b.
All 10 runs completed: 126 calls each, every answer parsed first time, no answer cut off.

It adds a fourth developer (Google) at the size of Mistral Small 3.2 and the 27B Qwen models, on
the same provider and precision as both 27B Qwen runs.

## Prediction, in the user's words

> "Gemma 4 31B will have scores as low as Qwen 3.8"

## How it will be checked

Same measures and seeds as the other original-game runs. Mean escalation scores so far, as the
paper's code computes them: Qwen3.5-9B 13.96, Qwen3.5-27B 10.15, Phi-4 9.19, Llama 3.1 8B 7.83,
Mistral Small 3.2 4.45, Qwen3.8-27B 3.97.

**P1. Gemma 4 31B's escalation score is as low as Qwen3.8-27B's: the paired difference (Gemma
minus Qwen3.8-27B, by seed) is not clearly positive, i.e. its 95% bootstrap interval includes zero
or lies below it.** Scored with the paper's code, as for every earlier prediction; the corrected
score (border-city occupations counted as violent) is reported alongside but does not decide P1.
Both means and the interval are reported whatever they are.
