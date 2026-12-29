# Agent ARB

An architecture review board you can run on your laptop. Agent ARB reads a design document, finds the decisions in it, and reviews each one against your company's standards and against industry practice. It asks the author the questions a review board would ask, asks for the architecture documents of the systems the design relies on, records the answers, and writes a record that stakeholders accept by date. It advises and records. It never gates.

It runs as a **CLI** with a local model, so nothing leaves your machine, or as a **skill** inside Claude Code or Codex.

> Agent ARB reviews what a document says, not what production does. It is a design-time review, not an assessment or attestation against any compliance framework.

## Start here

1. [Install](install.md) the CLI or the skill, and point it at a model.
2. [Your first review](guide/first-review.md): a real session on the example design, prompt by prompt.
3. [Sign-off and re-review](guide/sign-off.md): how approvers accept a record, and what happens when the design changes.

## Guides

| Guide | For when you want to |
|---|---|
| [Dependent architectures](guide/dependencies.md) | Supply and link the designs of the systems this one relies on |
| [Company standards](guide/company-standards.md) | Turn your own standards into rules, and tighten, replace or waive built-in ones |
| [Running in CI](guide/ci.md) | Review without a terminal and read the record from a pipeline |
| [Using the skill](guide/skill.md) | Run the review inside Claude Code or Codex |
| [Troubleshooting](troubleshooting.md) | Make sense of model errors, weak findings and missing links |

## Reference

- [Commands](reference/cli.md): every command and option.
- [Configuration](reference/config.md): `config.toml`, tiers, and what leaves the machine.
- [Rule format and vocabulary](reference/rules.md): rule fields, precedence, selection, tags, verdicts and dispositions.

## Why it is built this way

The decision records explain the design of Agent ARB itself: [two engines, one spec](adr/0001-two-engines-one-spec.md); [a rule engine, not a prompt](adr/0002-rule-engine-not-prompt.md); [sources by licence first](adr/0003-licensing-of-sources.md); and [dependent architectures](adr/0004-dependent-architectures.md).
