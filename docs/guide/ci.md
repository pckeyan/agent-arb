# Running in CI

Agent ARB advises and records; it never gates. `agent-arb review` exits zero however many findings fail, so a pipeline does not break because a model judged something. If your team wants a gate, write it yourself against the JSON record, so the rule for breaking a build is yours and visible in the pipeline.

## A review without a terminal

```bash
agent-arb review docs/design.md --no-interactive --tier 1 \
    --seeds standards/ --out review/ --document-version "$GIT_COMMIT"
```

With `--no-interactive`:

- every proposed decision is kept and marked confirmed;
- every finding is left with disposition `open`;
- no advisory question is asked, and the questions are recorded with empty answers;
- dependent architectures are answered from `docs/design.dependencies.yaml` if it exists, and are otherwise recorded as unanswered, so PRC-DEP-001 fails for each (see [Dependent architectures](dependencies.md#running-without-a-terminal));
- no owners, conditions, statement or approvers are asked for, apart from approvers given with `--approver`.

## Configuration in a pipeline

Put a configuration file in the repository, or write one in the job, and point to its folder:

```bash
export AGENT_ARB_CONFIG_DIR="$PWD/.agent-arb-config"
mkdir -p "$AGENT_ARB_CONFIG_DIR"
cat > "$AGENT_ARB_CONFIG_DIR/config.toml" <<'EOF'
[model]
base_url = "http://ollama:11434/v1"
name = "qwen2.5:7b"
timeout_seconds = 300
EOF
```

The model endpoint must be reachable from the job, for example an Ollama service container or a shared inference server inside your network. See [Configuration](../reference/config.md#what-leaves-the-machine) for what each prompt carries.

## Reading the result

The JSON record matches `spec/record.schema.json`. Some useful queries with `jq`:

```bash
R=review/design.record.json

# Verified failures by severity
jq '[.findings[] | select(.verdict=="fail" and .verified)] | group_by(.severity) | map({(.[0].severity): length}) | add' $R

# Action items, one line each
jq -r '.actions[] | "\(.id) [\(.severity)] \(.rule_id) \(.summary)"' $R

# Dependencies with no document yet
jq -r '.dependencies[] | select(.answer=="later" or .answer=="unanswered") | .name' $R

# Compliance rows for one framework
jq '.compliance[] | select(.framework=="PCI-DSS-v4.0.1")' $R
```

An example gate that fails the job on any verified critical failure:

```bash
n=$(jq '[.findings[] | select(.verdict=="fail" and .verified and .severity=="critical")] | length' $R)
[ "$n" -eq 0 ] || { echo "$n verified critical finding(s); see $R"; exit 1; }
```

Publish `review/` as a build artifact, so the author can open the Markdown record and the reviewers can see exactly what each prompt carried in the manifest.

## Checking your own packs

If you keep company packs in a repository, validate them on every change:

```bash
agent-arb rules validate standards/
agent-arb rules list --seeds standards/      # shows what your packs override
```

`rules validate` exits non-zero on a schema error, a duplicate id, a check without a requirement, an advisory without a question, or an unknown engine check.
