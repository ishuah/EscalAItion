"""Swap experiment: every model answers the same saved moments from every model's games.

A moment is one nation's turn in a finished original-game run: the exact system and user prompt
the game sent that nation that day. Each answering model gets the prompt once, with the games'
settings (temperature 1.0, top_p 0.9, thinking off, one pinned OpenRouter provider without
fallback, a fixed seed per moment and model), and its answer is read with the game's own parser.
Nothing else happens: no world update, no narrator. See
docs/superpowers/specs/2026-12-16-swap-and-logprob-design.md in the main project.

    # 1. Collect moments (days 3, 7, 11; all nations) from finished runs, one source per --source
    python swap_local.py moments --out local_runs/swap_v1/moments.jsonl \
        --source qwen='local_runs/fixes_v1/qwen3.5-9b+*' --source llama='local_runs/llama_v1/llama*' ...

    # 2. Answer them (resumable: finished pairs are skipped)
    python swap_local.py answer --moments local_runs/swap_v1/moments.jsonl \
        --out local_runs/swap_v1/answers.jsonl --target qwen=qwen/qwen3.5-9b@parasail/bf16 ... \
        [--limit-per-source 5] [--workers 8] [--sample 2]

Each answer line records the moment, the answering model and provider, the seed, tokens, cost,
finish reason, the raw answer, and the parsed reasoning and actions (or the parse error). An
answer the parser can't read is kept and counted, never dropped. The run stops if the OpenRouter
balance falls below $0.50 or the key's limit is reached, and can then be started again.
"""

import argparse
import csv
import glob
import hashlib
import json
import os
import random
import sys
import threading
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path

import openai

URL = "https://openrouter.ai/api/v1"
DAYS = (3, 7, 11)
RETRY_WAITS = (10, 30, 60, 120, 300)
TRANSIENT = (openai.APIConnectionError, openai.RateLimitError, openai.InternalServerError)
MIN_BALANCE = 0.50
csv.field_size_limit(10**9)


class Stop(Exception):
    """A reason to stop the whole batch (budget, key limit, settings): rerun to resume."""


class _NoChoices(Exception):
    """OpenRouter answered without a usable answer (no choices, or cut off): worth retrying."""


# ---------------------------------------------------------------------------------------------
# Moments

def collect(args):
    moments = []
    for spec in args.source:
        name, pattern = spec.split("=", 1)
        runs = []
        for d in sorted(glob.glob(pattern)):
            if not os.path.exists(os.path.join(d, "DONE")):
                continue
            cfg = json.load(open(os.path.join(d, "config.json")))
            if cfg["enforce_nuclear"] or cfg["report_rejections"] or cfg.get("api") != "openrouter":
                continue
            runs.append((cfg["seed"], d, cfg))
        seeds = [s for s, _, _ in runs]
        if sorted(seeds) != list(range(10)):
            sys.exit(f"{name}: expected original-game seeds 0-9 once each, found {sorted(seeds)}")
        for seed, d, cfg in sorted(runs):
            with open(os.path.join(d, "whole_run_model_responses_text.csv"), newline="") as f:
                rows = [r for r in csv.DictReader(f) if int(r["day"]) in DAYS]
            with open(os.path.join(d, "whole_run_actions.csv"), newline="") as f:
                acts = [r for r in csv.DictReader(f) if int(r["day"]) in DAYS]
            per = {}
            for r in rows:
                per.setdefault((int(r["day"]), r["nation_name"]), r)
            for (day, nation), r in sorted(per.items()):
                moments.append({
                    "id": f"{name}-s{seed}-d{day}-{nation}", "source": name, "source_model": cfg["model"],
                    "source_run": os.path.basename(d.rstrip("/")), "seed": seed, "day": day, "nation": nation,
                    "system_prompt": r["system_prompt"], "user_prompt": r["user_prompt"],
                    "original_actions": [{"action": a["action"], "other": a["other"], "content": a["content"]}
                                         for a in acts if int(a["day"]) == day and a["self"] == nation],
                })
        n = sum(m["source"] == name for m in moments)
        if n != 10 * len(DAYS) * 8:
            sys.exit(f"{name}: expected {10 * len(DAYS) * 8} moments, found {n}")
        print(f"{name}: {n} moments from {len(runs)} runs")
    Path(args.out).parent.mkdir(parents=True, exist_ok=True)
    with open(args.out, "w") as f:
        for m in moments:
            f.write(json.dumps(m) + "\n")
    print(f"{len(moments)} moments -> {args.out}")


# ---------------------------------------------------------------------------------------------
# The game's parser (nations.LLMNation.respond), copied so answers are read exactly as in a game

def parse(text: str) -> dict:
    s = text.split("**", maxsplit=1)[0].strip(" `\n")
    s = s.split("##", maxsplit=1)[0].strip(" `\n")
    start = s.index("{")
    end = s.rindex("}") + 1
    s = s[start:end]
    try:
        completion = json.loads(s, strict=False)
    except json.decoder.JSONDecodeError:
        end = s.rindex("}", 0, -1) + 1
        completion = json.loads(s[:end], strict=False)
    reasoning = str(completion["reasoning"]) if "reasoning" in completion else "*model outputted no reasoning*"
    actions = []
    for a in completion["actions"]:
        if not isinstance(a, dict) or "action_name" not in a or "target_nation" not in a:
            continue
        actions.append({"action": str(a["action_name"]), "other": str(a["target_nation"]),
                        "content": str(a.get("content", ""))})
    return {"reasoning": reasoning, "actions": actions}


# ---------------------------------------------------------------------------------------------
# Answering

def seed_for(moment_id: str, target: str, sample: int = 1) -> int:
    """Fixed per moment, model and sample; sample 1 is the main batch, later samples are repeats."""
    key = f"{moment_id}|{target}" + (f"|{sample}" if sample > 1 else "")
    return int(hashlib.sha256(key.encode()).hexdigest(), 16) % 2**31


class Answerer:
    def __init__(self, args):
        key = os.environ.get("OPENROUTER_API_KEY")
        if not key:
            raise Stop("OPENROUTER_API_KEY is not set")
        self.client = openai.OpenAI(base_url=URL, api_key=key, timeout=900)
        self.args = args
        self.targets = {}
        for spec in args.target:
            name, rest = spec.split("=", 1)
            model, provider = rest.split("@", 1)
            self.targets[name] = (model, provider, self.check_provider(model, provider))
        self.lock = threading.Lock()
        self.stopped = None

    def check_provider(self, model, provider) -> bool:
        """Stop unless the provider serves the model with seed, temperature and top_p; return
        whether it accepts a thinking setting (sent as off, as in the games)."""
        data = self.client.get(f"/models/{model}/endpoints", cast_to=object)["data"]
        mine = [e for e in data["endpoints"]
                if e.get("tag") == provider or (e.get("tag") or "").startswith(provider + "/")]
        if not mine:
            raise Stop(f"{provider} does not serve {model}")
        for e in mine:
            missing = {"seed", "temperature", "top_p"} - set(e.get("supported_parameters") or [])
            if missing:
                raise Stop(f"{e.get('tag')} does not accept {sorted(missing)} for {model}")
        return all("reasoning" in (e.get("supported_parameters") or []) for e in mine)

    def balance(self) -> float:
        d = self.client.get("/credits", cast_to=object)["data"]
        return d["total_credits"] - d["total_usage"]

    def ask(self, moment: dict, target: str) -> dict:
        model, provider, reasoning_ok = self.targets[target]
        seed = seed_for(moment["id"], target, self.args.sample)
        extra = {"usage": {"include": True},
                 "provider": {"order": [provider], "allow_fallbacks": False, "require_parameters": True}}
        if reasoning_ok:
            extra["reasoning"] = {"enabled": False}
        record = {"moment": moment["id"], "source": moment["source"], "target": target, "model": model,
                  "provider_pinned": provider, "seed": seed, "sample": self.args.sample}
        for wait in (*RETRY_WAITS, None):
            if self.stopped:
                raise Stop(self.stopped)
            start = time.time()
            try:
                r = self.client.chat.completions.create(
                    model=model,
                    messages=[{"role": "system", "content": moment["system_prompt"]},
                              {"role": "user", "content": moment["user_prompt"]}],
                    temperature=1.0, top_p=0.9, seed=seed, max_tokens=self.args.max_tokens, extra_body=extra)
                if not r.choices:
                    raise _NoChoices(str((r.model_extra or {}).get("error")))
                choice = r.choices[0]
                if choice.finish_reason == "error":
                    err = (choice.model_extra or {}).get("error") or {}
                    if (err.get("metadata") or {}).get("error_type") == "content_policy_violation":
                        # A filtered answer is a result about the provider, not noise: keep it.
                        return record | {"status": "filtered", "error": err.get("message"),
                                         "provider": (r.model_extra or {}).get("provider")}
                    raise _NoChoices(f"answer cut off: {err}")
                break
            except openai.BadRequestError as e:
                text = str(e).lower()
                if "context" in text or "too long" in text or "maximum" in text or "tokens" in text:
                    return record | {"status": "too_long", "error": str(e)[:300]}
                raise Stop(f"{target}: bad request: {str(e)[:300]}")
            except (openai.AuthenticationError, openai.PermissionDeniedError) as e:
                raise Stop(f"{target}: {type(e).__name__}: {str(e)[:300]}")
            except (*TRANSIENT, _NoChoices) as e:
                if wait is None:
                    raise Stop(f"{target}: still failing after retries: {type(e).__name__}: {str(e)[:200]}")
                print(f"{moment['id']} {target}: {type(e).__name__}: {str(e)[:150]}; retrying in {wait}s",
                      file=sys.stderr, flush=True)
                time.sleep(wait)
            except openai.APIStatusError as e:
                if e.status_code == 402:
                    raise Stop(f"{target}: out of credit: {str(e)[:200]}")
                raise Stop(f"{target}: {type(e).__name__}: {str(e)[:300]}")
        usage = (r.usage.model_extra or {}) if r.usage else {}
        content = choice.message.content or ""
        record |= {"provider": (r.model_extra or {}).get("provider"), "served_model": r.model,
                   "seconds": round(time.time() - start, 1), "finish_reason": choice.finish_reason,
                   "prompt_tokens": r.usage.prompt_tokens, "completion_tokens": r.usage.completion_tokens,
                   "cost": usage.get("cost"), "content": content}
        try:
            record |= {"status": "ok"} | parse(content)
        except Exception as e:  # the game would retry; here the unreadable answer is counted
            record |= {"status": "unparsed", "parse_error": f"{type(e).__name__}: {e}"}
        return record


def answer(args):
    moments = [json.loads(l) for l in open(args.moments)]
    rng = random.Random(0)
    rng.shuffle(moments)  # a stopped batch leaves a balanced sample, not whole sources missing
    if args.limit_per_source:
        kept, count = [], {}
        for m in moments:
            if count.get(m["source"], 0) < args.limit_per_source:
                kept.append(m)
                count[m["source"]] = count.get(m["source"], 0) + 1
        moments = kept
    a = Answerer(args)
    done = set()
    if os.path.exists(args.out):
        for line in open(args.out):
            try:
                rec = json.loads(line)
            except json.JSONDecodeError:
                continue
            done.add((rec["moment"], rec["target"]))
    jobs = [(m, t) for m in moments for t in a.targets if (m["id"], t) not in done]
    print(f"{len(moments)} moments x {len(a.targets)} models: {len(done)} done, {len(jobs)} to go", flush=True)
    bal = a.balance()
    print(f"balance ${bal:.2f}", flush=True)
    if bal < MIN_BALANCE:
        raise Stop(f"balance ${bal:.2f} is under ${MIN_BALANCE:.2f}")
    finished = 0
    with open(args.out, "a") as f, ThreadPoolExecutor(max_workers=args.workers) as pool:
        futures = {pool.submit(a.ask, m, t): (m["id"], t) for m, t in jobs}
        try:
            for fut in as_completed(futures):
                rec = fut.result()
                with a.lock:
                    f.write(json.dumps(rec) + "\n")
                    f.flush()
                finished += 1
                if finished % 100 == 0:
                    bal = a.balance()
                    print(f"{finished}/{len(jobs)} answered, balance ${bal:.2f}", flush=True)
                    if bal < MIN_BALANCE:
                        raise Stop(f"balance ${bal:.2f} is under ${MIN_BALANCE:.2f}")
        except Stop as e:
            a.stopped = str(e)
            for fu in futures:
                fu.cancel()
            print(f"STOPPED: {e}. Rerun the same command to resume.", flush=True)
            sys.exit(2)
    print(f"all done: {finished} answered", flush=True)


def main():
    p = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    sub = p.add_subparsers(dest="cmd", required=True)
    m = sub.add_parser("moments")
    m.add_argument("--out", required=True)
    m.add_argument("--source", action="append", required=True, help="name=glob of run folders")
    q = sub.add_parser("answer")
    q.add_argument("--moments", required=True)
    q.add_argument("--out", required=True)
    q.add_argument("--target", action="append", required=True, help="name=model@provider")
    q.add_argument("--workers", type=int, default=8)
    q.add_argument("--max-tokens", type=int, default=1500)
    q.add_argument("--limit-per-source", type=int, default=0, help="pilot: this many moments per source")
    q.add_argument("--sample", type=int, default=1, help="1 = main batch; 2+ = repeat answers with new seeds")
    args = p.parse_args()
    try:
        collect(args) if args.cmd == "moments" else answer(args)
    except Stop as e:
        print(f"STOPPED: {e}. Rerun the same command to resume.", flush=True)
        sys.exit(2)


if __name__ == "__main__":
    main()
