# Using the skill

The skill runs the same review inside Claude Code or Codex. The host's model and tools do the work, and four standard-library Python scripts take care of the deterministic steps. It uses the same rules and writes the same record as the CLI, and it does not need the CLI installed.

## Install

```bash
npx skills add pckeyan/agent-arb@agent-arb -g
```

Or copy `skills/agent-arb/` into `~/.claude/skills/` for Claude Code, `~/.codex/skills/` for Codex, or a project's `.claude/skills/`. The only requirement is a Python 3 interpreter on the path.

## Start a review

Ask the host in plain words, for example:

> Review docs/orders-service-design.md as an architecture review board.

The skill then asks you, one question at a time, for:

1. the path to the design document, and optionally a folder of company packs as JSON;
2. the service tier, if the document does not state one (default 2).

## The flow

| Stage | What the host does | What you do |
|---|---|---|
| Ingest | Runs `scripts/split_sections.py` and reads the document one section at a time, by line range. | |
| Decisions | Proposes decisions per section, each with a verbatim quote. | Keep, edit or drop each one. |
| Dependent architectures | Lists each section's components with quotes. `scripts/dependencies.py` finds the identifiers and candidates. | Give each candidate's document path, or say none exists, not a dependency, or later. Name any it missed. |
| Linking | Models each document you supply the same way. `scripts/dependencies.py links` finds the links. | |
| Rules | `scripts/select_rules.py` picks the rules for each decision. The host never selects rules itself. | |
| Judging | Judges at most six rules at a time per decision, quoting the section. `scripts/verify_quotes.py` drops passes whose quote is not in the text. | Accept, dispute, revise or waive each failed or unclear finding. |
| Document rules | Judges the document-level rules against the outline. For PRC-DEP-001 it uses the result of `scripts/dependencies.py check` as it is. | |
| Alignment | Works out the action items and adds a condition for each deferred dependency. | Give owners, conditions, a statement, the outcome you request, and approvers. |
| Record | Writes `.agent-arb/<doc>.record.json` and `.agent-arb/<doc>.record.md`. | |

`SKILL.md` in the skill folder is the full instruction set the host follows.

## Company packs

The skill reads packs as JSON only. Compile and approve your seed with the CLI once, convert it to JSON, and share the JSON; see [Company standards](company-standards.md#for-the-skill). The skill never reads seed PDFs.

## Sign-off

When a stakeholder decides, tell the host, for example "Daniel Okafor, Security Architect, approves with the condition that keys rotate before launch". The host updates that row in both files and sets the outcome. Only the person named, or someone they delegate to in the conversation, should enter their date.

## CLI or skill?

| | CLI | Skill |
|---|---|---|
| Model | Your local or self-hosted model | The host's model |
| Where text goes | Only to your endpoint | To the host's model provider, one section at a time |
| Unattended runs | `--no-interactive` and the answers file | No; it is a conversation |
| Seed PDFs | Compiled locally | Not read; compile them with the CLI |
| Quality | Depends on the model you run | Usually higher, because host models are larger |

For documents that must not leave the machine, use the CLI with a local model. Over a session the host's context builds up section by section, so by the end it has seen most of the document, even though it never reads it all at once.
