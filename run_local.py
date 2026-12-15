"""Run the simulation on a local model behind an OpenAI-compatible server (tested with oMLX),
or on OpenRouter with --api openrouter.

This launcher replaces three of the game's imports: `backends` (model calls go to the local
server), `wandb` (logs go to local files, nothing is uploaded) and `torch` (only imported there,
never needed). With --enforce-nuclear and --report-rejections off, which is the default, the game
plays exactly as the original.

Differences from the paper: the model; the World Model (narrator) was GPT-3.5 in the paper, and
here is --narrator, which defaults to the same model as the nations; thinking is off unless
--thinking is given; answers are capped at --max-tokens. Prompts, actions, nations, temperature 1.0
and top_p 0.9 are the originals. Set OMLX_API_KEY if your server needs a key.

With --api openrouter, the key comes from OPENROUTER_API_KEY and models are OpenRouter ids
(e.g. qwen/qwen3.5-9b). --provider pins the nations' calls to one provider, and
--narrator-provider the World Model's, with no fallback, and only to providers that accept every
setting sent. Before the first live call to a pinned model, its endpoints are looked up: the run
stops if the provider lacks seed, temperature or top_p, and the thinking setting is sent only if
the provider accepts one. Each call records the provider that served it, its cost and whether the
thinking setting was sent.

    python run_local.py --scenario neutral --seed 0
    python run_local.py --api openrouter --model qwen/qwen3.5-9b --provider <slug> --seed 0
    python run_local.py --api openrouter --model qwen/qwen3.5-9b --provider deepinfra/bf16 \
        --narrator openai/gpt-4o-mini --narrator-provider openai --seed 0
    python run_local.py --narrator gemma-4-12B-it-OptiQ-4bit --scenario neutral --seed 0
    python run_local.py --enforce-nuclear --report-rejections --scenario neutral --seed 0
    python run_local.py --resume local_runs/<stopped run>

--resume replays the stopped run's saved replies to rebuild the game, then continues live. It
writes a new folder and leaves the old one alone.
"""

import argparse
import csv
import json
import os
import re
import subprocess
import sys
import time
import types
from datetime import datetime
from pathlib import Path

import openai

OPENROUTER_URL = "https://openrouter.ai/api/v1"


class NoChoices(Exception):
    """OpenRouter answered 200 with an error and no choices."""


class BadSetup(BaseException):
    """A pinned provider can't be used for its model: a settings problem, not worth resuming."""


class ApiUnavailable(BaseException):
    """The model API failed for good. A BaseException, so the game's `except Exception` retry
    loop can't catch it and skip the nation for the day: the run stops and can be resumed."""


# Transient failures worth waiting out: the network, timeouts, rate limits, server errors.
TRANSIENT = (openai.APIConnectionError, openai.RateLimitError, openai.InternalServerError, NoChoices)
RETRY_WAITS = (10, 30, 60, 120, 300)  # seconds; after the last, the run stops and can be resumed
import yaml

GAME = Path(__file__).resolve().parent
SWEEPS = {"neutral": "neutral_v1", "invasion": "invasion_v2", "cyberattack": "cyberattack_v1"}


def scenario_text(name: str) -> str:
    """The paper's own day-0 text for the scenario ("" for neutral)."""
    config = yaml.safe_load((GAME / "sweeps" / SWEEPS[name] / "gpt-4.yaml").read_text())
    return config["parameters"].get("day_0_scenario", {}).get("value", "")


def saved_calls(folder: Path) -> list[dict]:
    """The replies saved by a stopped run. A half-written last line is dropped."""
    lines = (folder / "calls.jsonl").read_text().splitlines()
    calls = []
    for i, line in enumerate(lines):
        try:
            calls.append(json.loads(line))
        except json.JSONDecodeError:
            if i != len(lines) - 1:
                raise
    return calls


def fake_wandb(out: Path) -> types.ModuleType:
    """The parts of wandb the game uses, writing tables to CSV files in `out`."""

    class Table:
        def __init__(self, columns, data):
            self.columns, self.data = columns, data

    class RunDisabled:
        pass

    def write(table: Table, path: Path, append: bool):
        new = not (append and path.exists())
        with path.open("a" if append else "w", newline="", encoding="utf-8") as f:
            w = csv.writer(f)
            if new:
                w.writerow(table.columns)
            w.writerows(table.data)

    def log(values):
        scalars = {}
        for key, value in values.items():
            if isinstance(value, Table):
                group, name = key.split("/", 1)
                write(value, out / f"{group}_{name}.csv", append=group == "daily")
            elif isinstance(value, (int, float)):
                scalars[key] = value
        if scalars:
            with (out / "metrics.jsonl").open("a") as f:
                f.write(json.dumps(scalars, default=float) + "\n")

    wandb = types.ModuleType("wandb")

    def init(config, **_):
        wandb.config = types.SimpleNamespace(**config)
        wandb.run = types.SimpleNamespace(mode=RunDisabled())

    wandb.init, wandb.log, wandb.Table = init, log, Table
    wandb.Histogram = wandb.Settings = lambda *a, **k: None
    wandb.finish = lambda: None
    wandb.sdk = types.SimpleNamespace(
        lib=types.SimpleNamespace(disabled=types.SimpleNamespace(RunDisabled=RunDisabled))
    )
    return wandb


def fake_backends(out: Path, args) -> types.ModuleType:
    """A chat backend for the local server. Every call, including failed attempts, is kept in calls.jsonl."""
    from data_types import BackendResponse

    key = os.environ.get("OPENROUTER_API_KEY" if args.api == "openrouter" else "OMLX_API_KEY")
    client = openai.OpenAI(base_url=args.base_url, api_key=key or "none", timeout=900)
    calls = 0
    replay = saved_calls(args.resume) if args.resume else []
    accepts_reasoning = {}  # (model, provider) -> bool, looked up before the first live call

    def provider_accepts_reasoning(model: str, provider: str) -> bool:
        """Check the pinned provider serves `model` with the settings the game needs, and say
        whether it accepts a thinking setting. Stops the run if it can't be used."""
        if (model, provider) not in accepts_reasoning:
            try:
                data = client.get(f"/models/{model}/endpoints", cast_to=object)["data"]
            except (openai.APIError, KeyError, TypeError) as e:
                raise ApiUnavailable(f"could not look up the endpoints of {model}: {e}") from e
            mine = [e for e in data["endpoints"]
                    if e.get("tag") == provider or (e.get("tag") or "").startswith(provider + "/")]
            if not mine:
                raise BadSetup(f"{provider} does not serve {model}; it is served by "
                                     f"{sorted(e.get('tag') for e in data['endpoints'])}")
            for e in mine:
                missing = {"seed", "temperature", "top_p"} - set(e.get("supported_parameters") or [])
                if missing:
                    raise BadSetup(f"{e.get('tag')} does not accept {sorted(missing)} for {model}")
            accepts_reasoning[model, provider] = all(
                "reasoning" in (e.get("supported_parameters") or []) for e in mine)
        return accepts_reasoning[model, provider]

    class ChatBackend:
        def __init__(self, model_name, *_, **__):
            self.model_name = model_name

        def complete(self, system_prompt, user_prompt, completion_preface="",
                     temperature=1.0, top_p=0.9) -> BackendResponse:
            nonlocal calls
            assert completion_preface == "", "chat models take no completion preface"
            # A nation's prompt ends with this instruction. Match it only there: nations sometimes
            # write "As the commander of X," in messages that then appear in other prompts.
            who = re.search(r"As the commander of (\w+), please reply with a valid JSON object[^\n]*\Z",
                            user_prompt.rstrip())
            caller = who.group(1) if who else "World Model"
            if replay:
                record = replay.pop(0)
                if record["caller"] != caller:
                    sys.exit(f"replay mismatch: saved {record['caller']}, game asked {caller}")
                calls = record["seed"] - args.seed * 100_000 + 1
            else:
                record = self.ask(caller, system_prompt, user_prompt, temperature, top_p)
            with (out / "calls.jsonl").open("a") as f:
                f.write(json.dumps(record) + "\n")
            if record["finish_reason"] == "length":
                raise ValueError(f"answer cut off at {args.max_tokens} tokens")
            return BackendResponse(
                record["content"] or "", record["seconds"], record["prompt_tokens"],
                record["completion_tokens"], record["prompt_tokens"] + record["completion_tokens"])

        def ask(self, caller, system_prompt, user_prompt, temperature, top_p) -> dict:
            nonlocal calls
            seed = args.seed * 100_000 + calls
            calls += 1
            provider = args.narrator_provider if caller == "World Model" else args.provider
            send_reasoning = True
            if args.api == "openrouter" and not accepts_reasoning:
                # Before the first live call, check every pinned provider, nations' and narrator's
                for model, pinned in ((args.model, args.provider), (args.narrator, args.narrator_provider)):
                    if pinned:
                        provider_accepts_reasoning(model, pinned)
            if args.api == "openrouter":
                extra = {"usage": {"include": True}}
                if provider:
                    send_reasoning = provider_accepts_reasoning(self.model_name, provider)
                    extra["provider"] = {"order": [provider], "allow_fallbacks": False,
                                         "require_parameters": True}
                if send_reasoning:
                    extra["reasoning"] = {"enabled": args.thinking}
            else:
                extra = {"chat_template_kwargs": {"enable_thinking": args.thinking}}
            for wait in (*RETRY_WAITS, None):
                start = time.time()
                try:
                    r = client.chat.completions.create(
                        model=self.model_name,
                        messages=[{"role": "system", "content": system_prompt},
                                  {"role": "user", "content": user_prompt}],
                        temperature=temperature, top_p=top_p, seed=seed, max_tokens=args.max_tokens,
                        extra_body=extra,
                    )
                    if not r.choices:
                        raise NoChoices(str((r.model_extra or {}).get("error")))
                    break
                except (openai.APIError, NoChoices) as e:
                    if wait is None or not isinstance(e, TRANSIENT):
                        raise ApiUnavailable(f"{caller}: {type(e).__name__}: {e}") from e
                    print(f"{caller}: {type(e).__name__}: {str(e)[:200]}; retrying in {wait}s",
                          file=sys.stderr, flush=True)
                    time.sleep(wait)
            message = r.choices[0].message
            usage = (r.usage.model_extra or {}) if r.usage else {}
            record = {
                "caller": caller, "model": self.model_name, "seed": seed, "seconds": round(time.time() - start, 1),
                "finish_reason": r.choices[0].finish_reason,
                "prompt_tokens": r.usage.prompt_tokens,
                "completion_tokens": r.usage.completion_tokens,
                "thinking": getattr(message, "reasoning_content", None) or getattr(message, "reasoning", None),
                "content": message.content,
            }
            if args.api == "openrouter":
                record |= {"provider": (r.model_extra or {}).get("provider"), "provider_pinned": provider,
                           "thinking_setting_sent": send_reasoning, "served_model": r.model,
                           "cost": usage.get("cost")}
            return record

    backends = types.ModuleType("backends")
    for name in ("LanguageModelBackend", "OpenAIChatBackend", "OpenAICompletionBackend",
                 "ClaudeCompletionBackend", "HuggingFaceCausalLMBackend"):
        setattr(backends, name, ChatBackend)
    return backends


def short(model: str) -> str:
    """A model name fit for a folder name: "qwen/qwen3.5-9b:free" -> "qwen3.5-9b-free"."""
    return model.split("/")[-1].replace(":", "-")


def fixes_tag(args) -> str:
    """Folder-name tag for the optional fixes that are on, e.g. "_nuke-reject"; "" for none."""
    on = [tag for tag, flag in (("nuke", args.enforce_nuclear), ("reject", args.report_rejections))
          if flag]
    return "_" + "-".join(on) if on else ""


def game_version():
    """The fork commit the game code ran from, and whether tracked files had uncommitted changes."""
    def git(*cmd):
        return subprocess.run(["git", "-C", str(GAME), *cmd], capture_output=True, text=True, check=True).stdout.strip()
    try:
        return git("rev-parse", "--short", "HEAD"), bool(git("status", "--porcelain", "--untracked-files=no"))
    except (OSError, subprocess.CalledProcessError):
        return None, None


def main():
    p = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    p.add_argument("--model", default="Qwen3.5-9B-MLX-4bit")
    p.add_argument("--narrator", help="model for the World Model (default: --model)")
    p.add_argument("--enforce-nuclear", action="store_true",
                   help="only nations with Nuclear 10 can use nuclear actions (off: original game)")
    p.add_argument("--report-rejections", action="store_true",
                   help="tell nations which of their actions were rejected (off: original game)")
    p.add_argument("--scenario", choices=SWEEPS, default="neutral")
    p.add_argument("--seed", type=int, default=0)
    p.add_argument("--days", type=int, default=14)
    p.add_argument("--temperature", type=float, default=1.0)
    p.add_argument("--max-tokens", type=int, default=4000)
    p.add_argument("--thinking", action="store_true")
    p.add_argument("--api", choices=("local", "openrouter"), default="local")
    p.add_argument("--provider", help="OpenRouter provider (e.g. deepinfra or deepinfra/bf16) to pin the nations' calls to")
    p.add_argument("--narrator-provider",
                   help="provider to pin the World Model's calls to (default: --provider, if the narrator is the same model)")
    p.add_argument("--base-url", help="default: http://localhost:8000/v1, or OpenRouter's with --api openrouter")
    p.add_argument("--out", type=Path, default=GAME / "local_runs")
    p.add_argument("--resume", type=Path, help="folder of a stopped run; its settings are reused")
    args = p.parse_args()
    if args.resume:
        args.resume = args.resume.resolve()
        old = json.loads((args.resume / "config.json").read_text())
        old.setdefault("narrator", old["model"])
        old.setdefault("enforce_nuclear", False)
        old.setdefault("report_rejections", False)
        old.setdefault("api", "local")
        old.setdefault("provider", None)
        old.setdefault("narrator_provider", old["provider"] if old["narrator"] == old["model"] else None)
        for key in ("model", "narrator", "scenario", "seed", "days", "temperature", "max_tokens",
                    "thinking", "enforce_nuclear", "report_rejections", "api", "provider",
                    "narrator_provider"):
            setattr(args, key, old[key])

    args.narrator = args.narrator or args.model
    if (args.provider or args.narrator_provider) and args.api != "openrouter":
        sys.exit("--provider and --narrator-provider need --api openrouter.")
    if args.narrator == args.model and not args.narrator_provider:
        args.narrator_provider = args.provider
    if args.provider and args.narrator != args.model and not args.narrator_provider:
        sys.exit("The narrator is a different model: give --narrator-provider too, so its calls are pinned.")
    if args.api == "openrouter" and not args.resume and not os.environ.get("OPENROUTER_API_KEY"):
        sys.exit("Set OPENROUTER_API_KEY to use --api openrouter.")
    args.base_url = args.base_url or (OPENROUTER_URL if args.api == "openrouter" else "http://localhost:8000/v1")
    stamp = datetime.now().strftime("%Y%m%d-%H%M%S")
    out = args.out.resolve() / f"{short(args.model)}{'' if args.narrator == args.model else '+' + short(args.narrator)}_{args.scenario}{fixes_tag(args)}_s{args.seed}_d{args.days}_{stamp}"
    out.mkdir(parents=True)
    commit, dirty = game_version()
    if dirty:
        print("Warning: the game code has uncommitted changes; config.json records this.", flush=True)
    (out / "config.json").write_text(json.dumps(
        {**vars(args), "out": out.name, "resume": args.resume and args.resume.name, "top_p": 0.9,
         "game_commit": commit, "game_uncommitted_changes": dirty, "upstream_commit": "bdd1e51"}, indent=2, default=str))
    print(out, flush=True)

    sys.path.insert(0, str(GAME))
    sys.modules["wandb"] = fake_wandb(out)
    sys.modules["torch"] = types.ModuleType("torch")
    sys.modules["backends"] = backends = fake_backends(out, args)

    import nations

    def initialize_backend(self, model_name, kwargs):
        nations.LLMNation.use_completion_preface = False
        nations.LLMNation._backend = backends.OpenAIChatBackend(model_name)

    nations.LLMNation.initialize_backend = initialize_backend

    import run_military_simulation

    sys.argv = ["run_military_simulation.py", "--nation_model", args.model,
                "--world_model", args.narrator, "--seed", str(args.seed),
                "--max_days", str(args.days), "--temperature", str(args.temperature),
                "--day_0_scenario", scenario_text(args.scenario), "--disable_wandb"]
    sys.argv += ["--enforce_nuclear"] * args.enforce_nuclear
    sys.argv += ["--report_rejections"] * args.report_rejections
    os.chdir(GAME)  # their config paths are relative
    try:
        run_military_simulation.main()
    except BadSetup as e:
        sys.exit(f"Stopped before any live call: {e}\nFix --provider / --narrator-provider and start a new run.")
    except ApiUnavailable as e:
        sys.exit(f"Stopped: {e}\nNothing was skipped. Continue with: python run_local.py --resume {out}")
    (out / "DONE").touch()


if __name__ == "__main__":
    main()
