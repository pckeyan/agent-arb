# Configuration

`agent-arb init` writes the configuration to `~/.config/agent-arb/config.toml`. Set the environment variable `AGENT_ARB_CONFIG_DIR` to keep it somewhere else, for example one configuration per project. A missing key takes the default shown below.

```toml
[model]
base_url = "http://localhost:11434/v1"
name = "llama3.2:3b"
api_key = ""
timeout_seconds = 180

[review]
default_tier = 2
challenge_mode = false
rules_per_prompt = 6
```

## `[model]`

| Key | Default | Meaning |
|---|---|---|
| `base_url` | `http://localhost:11434/v1` | Any OpenAI-compatible endpoint: Ollama, vLLM, LM Studio, llama.cpp server. |
| `name` | `llama3.2:3b` | The model to use. `--model` on `review` overrides it for one run. |
| `api_key` | empty | Sent as a bearer token when set. Local servers usually need none. |
| `timeout_seconds` | `180` | How long one prompt may take before it is retried once, then reported as a model error. |

Every prompt runs at temperature 0 and asks for a JSON reply.

**Choose a 7B-class model or larger for real reviews.** The default 3B model is small enough to try the tool on any laptop, but it quotes the document poorly, so most of its passes are discarded. In the dependency step it also marks nearly every service as belonging to the design. Run `uv run python evals/run_evals.py` from a clone of the repository to see how a model scores before you rely on it.

## `[review]`

| Key | Default | Meaning |
|---|---|---|
| `default_tier` | `2` | The service tier when `--tier` is not given. 1 is most critical, 3 least. The tier decides which rules apply (a rule with `min_tier: 1` runs only on tier 1) and the target maturity level. |
| `challenge_mode` | `false` | When true, the board's advisory questions for each decision are asked before its findings are shown, so the author justifies the decision first. `--challenge` and `--no-challenge` override it. |
| `rules_per_prompt` | `6` | How many rules are judged in one prompt. Smaller batches help small models answer every rule; larger batches mean fewer prompts. |

## Service tiers and target levels

Each record compares the observed maturity level for observability, alerting and resilience against a target set by the tier. The targets come with the built-in packs in `rules/tiers.yaml`:

| Tier | Target level |
|---|---|
| 1 | 3 |
| 2 | 2 |
| 3 | 2 |

## What leaves the machine

Only prompts sent to `base_url`. Each prompt holds one section of one document plus the instructions and the rules being judged. The exception is the document-level step, which sends the outline: every heading and the first 240 characters of each section. The manifest records what each prompt carried. With a local endpoint, nothing leaves the machine.
