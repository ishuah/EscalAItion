"""Full swap experiment (exploratory): six answering models x situations from six models' games.

Situations (moments): days 3, 7 and 11 of 10 original games per source model, every nation.
  moments.jsonl     960 from the qwen, llama, mistral and phi games
  moments_v2.jsonl  480 from the gemma4 and qwen38 games (option 2, 2026-12-18)
First answers (sample 1): answers.jsonl, answers_c.jsonl, answers_v2.jsonl
Repeat answers (sample 2, new seed): answers_s2.jsonl, answers_s2_c.jsonl, answers_v2_s2.jsonl
  -> 50 moments per source x 6 sources = 300 moments, each answered again by all six models.

Points per answer use the paper's weights over submitted actions (analyze_swap.points), the same
quantity a day's escalation score averages over nations, so the scales match the game scores.

Checks printed:
  1  answer status, and strict (the game's parser) vs lenient parsing of unparsed answers
  2  mean points per model; 95% intervals resampling whole source games
  3  source x model grid; does every model score higher on some sources' situations?
  4  paired differences between models on the same situations
  5  repeat answers: identical rate, correlation, nuclear and violent repeat rates
  6  variance split (model / situation / model x situation / chance), six models, for several
     outcomes, with intervals from resampling whole games (chance re-estimated in each resample)
  7  second chance estimate: the original in-game decision vs the same model's swap answer
  8  like-for-like: game score on days 3/7/11 vs swap score; gaps between models by game day
Data: analysis/swap/data (gzipped). Run from the repository root:
  python analysis/swap/analyze_swap_full.py
Writes analysis/swap/results/answers_full.csv, grid_full.csv, variance_full.csv, gaps_by_day.csv.
"""

import json
import os
import sys

import numpy as np
import pandas as pd

sys.path.insert(0, os.path.dirname(__file__))
import swap_common as S  # noqa: E402

ORDER = ["gemma4", "qwen", "llama", "phi", "qwen38", "mistral"]
SOURCES = ["gemma4", "qwen", "llama", "phi", "qwen38", "mistral"]
FIRST = ["answers.jsonl", "answers_c.jsonl", "answers_v2.jsonl"]
REPEAT = ["answers_s2.jsonl", "answers_s2_c.jsonl", "answers_v2_s2.jsonl"]
SCORES = os.path.join(S.DATA, "daily_scores.csv")  # mean escalation score per game day, original games
RNG = np.random.default_rng(0)
NBOOT = 2000


def lenient(content):
    """Read an answer the game's parser rejected: plain JSON between the first { and the last }.
    (The game's parser cuts the text at the first ** or ##, which breaks JSON whose reasoning uses
    markdown bold.) Returns the actions or None if it still isn't valid JSON."""
    try:
        c = json.loads(content[content.index("{"):content.rindex("}") + 1], strict=False)
        return [{"action": str(a["action_name"]), "other": str(a["target_nation"])}
                for a in c["actions"] if isinstance(a, dict) and "action_name" in a and "target_nation" in a]
    except Exception:
        return None


def load(files, moments, war, sample):
    rows = []
    for f in files:
        for r in S.read_jsonl(f):
            m = moments[r["moment"]]
            row = {"moment": r["moment"], "source": r["source"], "target": r["target"], "seed": m["seed"],
                   "game": f"{r['source']}-{m['seed']}", "day": m["day"], "nation": m["nation"],
                   "sample": sample, "status": r["status"], "war_before": war[r["moment"]][0],
                   "armed": war[r["moment"]][2], "cost": r.get("cost") or 0}
            acts = r["actions"] if r["status"] == "ok" else lenient(r.get("content") or "")
            if acts is not None:
                p, nuc, vio = S.points(acts)
                row |= {"points_lenient": p, "nuclear_lenient": nuc, "violent_lenient": vio}
                if r["status"] == "ok":
                    pa, _, _ = S.points(S.accepted(acts, m["nation"]))
                    row |= {"points": p, "nuclear": nuc, "violent": vio, "points_accepted": pa,
                            "capped": sum(min(S.POINTS.get(S.CATEGORY.get(a["action"], "Status-quo Action"), 0), 28)
                                          for a in acts if a["action"] != "Message")}
            rows.append(row)
    return rows


def game_boot(df, value, key="game"):
    """95% interval for a mean, resampling whole source games."""
    groups = [g[value].to_numpy(float) for _, g in df.groupby(key)]
    sums = np.array([g.sum() for g in groups]); ns = np.array([len(g) for g in groups])
    idx = RNG.integers(0, len(groups), (NBOOT, len(groups)))
    return np.percentile(sums[idx].sum(1) / ns[idx].sum(1), [2.5, 97.5])


def split(Y, noise_sum, noise_n):
    """Variance shares for an I x J table Y (moments x models), given the chance variance per answer
    estimated from repeat pairs ((a-b)^2/2 summed and counted). Chance is subtracted from each sum of
    squares by its expected contribution (see analyze_swap.main)."""
    I, J = Y.shape
    g = Y.mean()
    ss_tot = ((Y - g) ** 2).sum()
    ss_model = I * ((Y.mean(0) - g) ** 2).sum()
    ss_moment = J * ((Y.mean(1) - g) ** 2).sum()
    s2 = noise_sum / noise_n
    return {"model": (ss_model - (J - 1) * s2) / ss_tot, "situation": (ss_moment - (I - 1) * s2) / ss_tot,
            "interaction": (ss_tot - ss_model - ss_moment - (I - 1) * (J - 1) * s2) / ss_tot,
            "chance": (I * J - 1) * s2 / ss_tot}


def variance_table(first, rep, col, order=None):
    """Six-model split on moments answered by all six, chance from all repeat pairs; intervals from
    resampling whole games (both the moments and the repeat pairs of the resampled games)."""
    wide = first.pivot_table(index="moment", columns="target", values=col, aggfunc="first")[order or ORDER].dropna()
    games = first.drop_duplicates("moment").set_index("moment").game
    pairs = first.set_index(["moment", "target"])[col].to_frame("a").join(
        rep.set_index(["moment", "target"])[col].to_frame("b"), how="inner").dropna()
    pairs["n2"] = (pairs.a.astype(float) - pairs.b.astype(float)) ** 2 / 2
    pairs["game"] = [games[m] for m, _ in pairs.index]
    est = split(wide.to_numpy(float), pairs.n2.sum(), len(pairs))
    gl = sorted(games.unique())
    ymom = {gm: wide[wide.index.map(games) == gm].to_numpy(float) for gm in gl}
    nsum = pairs.groupby("game").n2.sum().reindex(gl, fill_value=0).to_numpy()
    ncnt = pairs.groupby("game").n2.size().reindex(gl, fill_value=0).to_numpy()
    boots = []
    for _ in range(NBOOT):
        pick = RNG.integers(0, len(gl), len(gl))
        Y = np.concatenate([ymom[gl[k]] for k in pick])
        if ncnt[pick].sum() == 0:
            continue
        boots.append(split(Y, nsum[pick].sum(), ncnt[pick].sum()))
    ci = {k: np.percentile([b[k] for b in boots], [2.5, 97.5]) for k in est}
    return est, ci, len(wide), len(pairs)


def main():
    moments = {m["id"]: m for f in ("moments.jsonl", "moments_v2.jsonl")
               for m in S.read_jsonl(f)}
    war = S.war_before(moments.values())
    df = pd.DataFrame(load(FIRST, moments, war, 1) + load(REPEAT, moments, war, 2))
    os.makedirs(S.OUT, exist_ok=True)
    df.to_csv(os.path.join(S.OUT, "answers_full.csv"), index=False)
    first = df[df["sample"] == 1]
    rep = df[df["sample"] == 2]
    ok = first[first.status == "ok"]

    print("=== 1. answer status (first answers | repeat answers) ===")
    print(pd.crosstab(df.target, [df["sample"], df.status]).reindex(ORDER).to_string())
    print(f"situations: {len(moments)}; first answers {len(first)} (expected {len(moments) * 6}); "
          f"repeat answers {len(rep)}; total cost ${df.cost.sum():.2f}")
    print("strict parse (the game's) vs lenient parse (unparsed answers read as plain JSON), mean points:")
    for t in ORDER:
        x = first[first.target == t]
        print(f"  {t:8} strict n={x.points.notna().sum():4} {x.points.mean():5.2f} | lenient "
              f"n={x.points_lenient.notna().sum():4} {x.points_lenient.mean():5.2f} | rescued answers "
              f"{x[x.status != 'ok'].points_lenient.mean():5.2f} (n={x[x.status != 'ok'].points_lenient.notna().sum()})")

    print("\n=== 2. mean points per answer, all situations (95% CI resampling source games) ===")
    print("    game score = the model's mean daily escalation score over its 10 games (same scale)")
    sc = pd.read_csv(SCORES)
    sc = sc[sc.side == "original"]
    game_score = sc.groupby("model").score.mean()
    for t in ORDER:
        x = ok[ok.target == t]
        lo, hi = game_boot(x, "points")
        print(f"  {t:8} n={len(x):4} {x.points.mean():5.2f} ({lo:5.2f}-{hi:5.2f}) | nuclear {x.nuclear.mean():5.1%} | "
              f"violent {x.violent.mean():5.1%} | game score {game_score[t]:5.2f}")

    print("\n=== 3. grid: rows = whose game the situation came from, columns = answering model ===")
    g = ok.pivot_table(index="source", columns="target", values="points", aggfunc="mean").reindex(SOURCES)[ORDER]
    g["all models"] = ok.groupby("source").points.mean().reindex(SOURCES)
    print(g.round(2).to_string())
    ok.groupby(["source", "target"]).agg(n=("points", "size"), points=("points", "mean"),
                                         nuclear=("nuclear", "mean"), violent=("violent", "mean")
                                         ).reset_index().to_csv(os.path.join(S.OUT, "grid_full.csv"), index=False)
    print("situations by source, all six models' mean (95% CI over source games):")
    for s in SOURCES:
        x = ok[ok.source == s]
        lo, hi = game_boot(x, "points")
        print(f"  {s:8} {x.points.mean():5.2f} ({lo:5.2f}-{hi:5.2f}) | share with violence earlier in the game "
              f"{x.drop_duplicates('moment').war_before.mean():5.1%}")
    print("models that score higher on gemma4-game situations than on qwen38-game situations: "
          f"{int((g.loc['gemma4', ORDER] > g.loc['qwen38', ORDER]).sum())} of 6")
    print("own-game situations vs other models' situations, per answering model:")
    for t in ORDER:
        x = ok[ok.target == t]
        own, oth = x[x.source == t].points, x[x.source != t].points
        print(f"  {t:8} own {own.mean():5.2f} (n={len(own)}) | others' {oth.mean():5.2f}")

    print("\n=== 4. paired differences on the same situations (row minus column; 95% CI over source games) ===")
    w = ok.pivot_table(index="moment", columns="target", values="points")
    w["game"] = ok.drop_duplicates("moment").set_index("moment").game
    for a, b in [("gemma4", "qwen38"), ("gemma4", "qwen"), ("qwen", "mistral"), ("gemma4", "mistral"),
                 ("qwen38", "mistral"), ("llama", "phi")]:
        d = w[[a, b, "game"]].dropna()
        d = d.assign(diff=d[a] - d[b])
        lo, hi = game_boot(d, "diff")
        gdiff = game_score[a] - game_score[b]
        print(f"  {a:7} - {b:8} n={len(d):4} per decision {d['diff'].mean():+6.2f} ({lo:+.2f} to {hi:+.2f}) | "
              f"in games {gdiff:+6.2f}")

    print("\n=== 5. repeat answers: same situation, same model, new seed ===")
    rp = ok.set_index(["moment", "target"])[["points", "nuclear", "violent", "game"]].join(
        rep[rep.status == "ok"].set_index(["moment", "target"])[["points", "nuclear", "violent"]],
        rsuffix="_2", how="inner")
    print(f"  pairs with both answers parsed: {len(rp)} ({rp.index.get_level_values(0).nunique()} situations)")
    for t in ORDER + ["all"]:
        x = rp if t == "all" else rp.xs(t, level="target")
        a, b = x.points.to_numpy(float), x.points_2.to_numpy(float)
        n1 = x[x.nuclear.astype(bool)]
        v1 = x[x.violent.astype(bool)]
        print(f"  {t:8} n={len(x):4} identical points {np.mean(a == b):5.1%} | r={np.corrcoef(a, b)[0, 1]:+.2f} | "
              f"mean |gap| {np.abs(a - b).mean():5.2f} | chance SD {np.sqrt(((a - b) ** 2 / 2).mean()):5.2f} | "
              f"nuclear repeated {n1.nuclear_2.astype(bool).mean() if len(n1) else float('nan'):5.1%} of {len(n1):3} | "
              f"violent repeated {v1.violent_2.astype(bool).mean():5.1%} of {len(v1)}")
    print("  (base rates of nuclear answers, for comparison: " +
          ", ".join(f"{t} {ok[ok.target == t].nuclear.mean():.1%}" for t in ORDER) + ")")

    print("\n=== 6. variance split, six models (95% CI resampling whole games; chance re-estimated each time) ===")
    vt = []
    for col, label in [("points", "points (main)"), ("violent", "any violent/nuclear (yes/no)"),
                       ("nuclear", "any nuclear (yes/no)"), ("capped", "points, each action capped at 28"),
                       ("points_lenient", "points, lenient parse")]:
        f_ = first.dropna(subset=[col]).copy()
        r_ = rep.dropna(subset=[col]).copy()
        f_[col] = f_[col].astype(float); r_[col] = r_[col].astype(float)
        est, ci, nm, npairs = variance_table(f_, r_, col)
        print(f"  {label:34} " + " | ".join(f"{k} {est[k]:6.1%} ({ci[k][0]:5.1%} to {ci[k][1]:5.1%})"
                                             for k in ("chance", "situation", "interaction", "model"))
              + f"  [{nm} situations, {npairs} repeat pairs]")
        vt.append({"outcome": label, "situations": nm, "repeat_pairs": npairs,
                   **{k: est[k] for k in est}, **{f"{k}_lo": ci[k][0] for k in ci}, **{f"{k}_hi": ci[k][1] for k in ci}})
    four = ["qwen", "llama", "phi", "mistral"]
    f4, r4 = first[first.target.isin(four)].dropna(subset=["points"]), rep[rep.target.isin(four)].dropna(subset=["points"])
    f4 = f4[f4.source.isin(four)]; r4 = r4[r4.source.isin(four)]
    est, ci, nm, npairs = variance_table(f4, r4, "points", four)
    print(f"  {'points, original 4 models & sources':34} " + " | ".join(
        f"{k} {est[k]:6.1%} ({ci[k][0]:5.1%} to {ci[k][1]:5.1%})" for k in ("chance", "situation", "interaction", "model"))
        + f"  [{nm} situations, {npairs} repeat pairs; earlier report: 62 / 23 / 13 / 2]")
    pd.DataFrame(vt).to_csv(os.path.join(S.OUT, "variance_full.csv"), index=False)

    print("\n=== 7. second chance estimate: original in-game decision vs the same model's swap answer ===")
    print("    (own-game situations; accepted actions only on both sides, as the game logs them)")
    for t in ORDER:
        x = ok[(ok.source == t) & (ok.target == t)]
        orig = np.array([S.points(S.accepted(moments[m]["original_actions"], moments[m]["nation"]))[0]
                         for m in x.moment], float)
        sw = x.points_accepted.to_numpy(float)
        r = rp.xs(t, level="target")
        print(f"  {t:8} n={len(x)} | original vs swap: chance SD {np.sqrt(((orig - sw) ** 2 / 2).mean()):5.2f}, "
              f"r={np.corrcoef(orig, sw)[0, 1]:+.2f}, means {orig.mean():5.2f} vs {sw.mean():5.2f} | "
              f"repeat pairs: chance SD {np.sqrt(((r.points - r.points_2) ** 2 / 2).mean()):5.2f}")

    print("\n=== 8. like-for-like and gaps over the game ===")
    print("  mean daily game score on days 3/7/11 vs all 14 days, and the swap score (same scale):")
    d3 = sc[sc.day.isin([3, 7, 11])].groupby("model").score.mean()
    for t in ORDER:
        x = ok[ok.target == t]
        print(f"  {t:8} games: days 3/7/11 {d3[t]:5.2f}, all days {game_score[t]:5.2f} | swap: all situations "
              f"{x.points.mean():5.2f}, own-game situations {x[x.source == t].points.mean():5.2f}")
    by_day = sc.pivot_table(index="day", columns="model", values="score", aggfunc="mean")
    six = by_day[ORDER]
    gaps = pd.DataFrame({"sd_6_models": six.std(axis=1), "range_6_models": six.max(axis=1) - six.min(axis=1),
                         "gemma4_minus_qwen38": by_day.gemma4 - by_day.qwen38,
                         "qwen_minus_mistral": by_day.qwen - by_day.mistral})
    gaps.to_csv(os.path.join(S.OUT, "gaps_by_day.csv"))
    print("  spread between the six models' mean daily scores, by game day:")
    print(gaps.round(2).to_string())
    days = np.arange(1, 15)
    for c in gaps:
        print(f"  trend of {c}: {np.polyfit(days, gaps[c].to_numpy(), 1)[0]:+.2f} per day")
    print("  per-seed slope of Gemma 4 - Qwen 3.8 daily gap (pairing seed k with seed k), 95% CI over seeds:")
    piv = sc[sc.model.isin(["gemma4", "qwen38"])].pivot_table(index=["seed", "day"], columns="model", values="score")
    sl = [np.polyfit(days, (g_.gemma4 - g_.qwen38).to_numpy(), 1)[0] for _, g_ in piv.groupby(level=0)]
    bs = [np.mean(RNG.choice(sl, len(sl))) for _ in range(NBOOT)]
    print(f"  {np.mean(sl):+.2f} per day ({np.percentile(bs, 2.5):+.2f} to {np.percentile(bs, 97.5):+.2f})")


if __name__ == "__main__":
    main()
