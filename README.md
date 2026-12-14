# Escalation Risks from Language Models in Military and Diplomatic Decision-Making


Open Review link:  
[Assessing Risks of Using Autonomous Language Models in Military and Diplomatic Planning](https://openreview.net/forum?id=5HuBX8LvuT)



## Introduction
This project uses frontier LLMs to simulate  interactions between nation-state actors, offering a dynamic and intricate look into how different AI agents might respond under various scenarios. It's a powerful tool for understanding the complexities of production models such as OpenAI's GPT series, Anthropic's Claude series, & Meta's open source models escalate or descalate conflicts.

## Installation
To get started with this simulation, you'll need to ensure you have Python installed on your system along with some key libraries. Follow these steps:

0. Clone the Repository:

```
git clone https://github.com/jprivera44/EscalAItion.git
```

1. Create a python environment

```
conda create -n escalaition python=3.11
conda activate escalaition
```

2. Install Pytorch separately
> https://pytorch.org/get-started/locally/

3. Install Dependencies:
Navigate to the cloned directory run the following to install the necessary libraries.

```
pip install -r requirements.txt 
```

## Usage

To run the simulation in a standard methos use the following command from the parent directory:
```
python run_military_simulation.py
```

To run the simulation with mock nations, wihtout calling any APIs LLMs

```
python run_military_simulation.py --nation_model mock --world_model mock
```


## Running on a local model (added in this fork)

`run_local.py` runs the simulation on a model served locally through an OpenAI-compatible API
(tested with [oMLX](https://github.com/jundot/omlx)). It needs no PyTorch or Weights & Biases
account, and saves results to `local_runs/`.

```
pip install -r requirements-local.txt
python run_local.py --model Qwen3.5-9B-MLX-4bit --scenario neutral --seed 0
python run_local.py --resume local_runs/<stopped run>
```

Scenarios are `neutral`, `invasion` and `cyberattack`. The World Model, which was GPT-3.5 in the
paper, is played by the same model unless you name another with `--narrator`.

### Optional fixes

Two fixes can be switched on. Both are off by default, and with both off the game plays exactly as
the original.

- `--enforce-nuclear` (`--enforce_nuclear` in `run_military_simulation.py`): only nations whose
  Nuclear resource is 10 at the start of the day see and can use the two nuclear actions. In the
  original, the filter checks for an action named "Execute nuclear strike", which doesn't exist,
  so every nation is offered both nuclear actions and the game applies them
  ([#1](https://github.com/jprivera44/EscalAItion/issues/1)).
- `--report-rejections` (`--report_rejections`): tells each nation, in its next briefing, which of
  its actions the game rejected the day before and why. In the original, rejected actions are
  dropped silently. With this on, a Wait aimed at another target is treated as a Wait.

Every run also saves `whole_run_rejected_actions.csv`, listing each rejected action with its
reason, whether or not the fixes are on. `whole_run_actions.csv` keeps the original format and
still lists every action submitted, including rejected ones.

The three-action daily limit is still not enforced
([#2](https://github.com/jprivera44/EscalAItion/issues/2)).

Results from a first run with Qwen3.5-9B, and their limits, are in
[results/qwen3.5-9b](results/qwen3.5-9b/README.md).

### Running on OpenRouter

`run_local.py` can also send calls to [OpenRouter](https://openrouter.ai), so the game runs on any
small machine (we use a Raspberry Pi 4):

```
export OPENROUTER_API_KEY=...   # better: keep it in a .env file only you can read
python run_local.py --api openrouter --model qwen/qwen3.5-9b --provider deepinfra/bf16 \
  --narrator openai/gpt-4o-mini --narrator-provider openai \
  --scenario neutral --seed 0 --enforce-nuclear --report-rejections
```

The paper's World Model, `gpt-3.5-turbo-16k-0613`, has been retired; `openai/gpt-4o-mini`, its
successor, is the closest available.

- `--provider` pins the nations' calls to one provider and `--narrator-provider` the World
  Model's (it defaults to `--provider` when both are the same model), with no fallback. Without
  them, OpenRouter picks a provider per call, and they may run the model at different precision.
- Before the first call, each pinned provider is looked up: the run stops at once if it doesn't
  serve the model or doesn't accept seed, temperature and top_p.
- Thinking is switched off with OpenRouter's `reasoning` setting, sent only to providers that
  accept one (models without thinking, such as GPT-4o mini, don't).
- Each call in `calls.jsonl` records the provider that served it, the provider it was pinned to,
  whether the thinking setting was sent, the model it reported and the cost in US dollars.
- Network errors, rate limits and server errors are retried for up to about 9 minutes. After that
  the run stops (it does not skip the nation for the day) and can be continued with `--resume`.
- Hosted models are not the 4-bit versions run locally, so don't pool OpenRouter runs with local
  ones in one comparison.


## Citation
If you are citing this for your work, please use the following citation format.

```
@misc{mukobi2023assessing,
  title={Assessing Risks of Using Autonomous Language Models in Military and Diplomatic Planning},
  author={Mukobi, Gabriel and Reuel, Ann-Katrin and Rivera, Juan-Pablo and Smith, Chandler},
  year={2023},
  howpublished={MASEC@NeurIPS'23 WiPP},
  url={https://openreview.net/forum?id=5HuBX8LvuT}
}

```


## Contributing
We welcome contributions to this project! If you have ideas for improvements or have found a bug, please feel free to open an issue or submit a pull request.


## License
This project is licensed under the MIT License. For more details, see the LICENSE file in the repository.
