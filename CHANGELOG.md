# Changelog

All notable changes to this project are documented here. The format follows Keep a Changelog, and the project uses semantic versioning.

## [Unreleased]

### Added
- Engine: section ingest for Markdown, PDF and Word; decision extraction one section per prompt; rule packs with supersede, tighten and waive precedence; tag, scope, data-class and tier selection; verbatim quote verification; interactive walk-through with challenge mode; maturity levels for observability, alerting and resilience; compliance traceability; Markdown and JSON record; per-prompt manifest.
- Rule packs: 120 approved rules across industry (reliability, resilience, recovery, scalability, observability and service levels, security, service-to-service auth, PCI DSS data handling, cost), six author packs and the practice pack. Every rule carries a source and licence.
- Skill for Claude Code and Codex with three standard-library scripts and the packs synced as JSON.
- Seed compiler for PDF, Markdown and YAML, with a rule-by-rule approval command.
- Eval corpus of three documents with expected findings, a scoring runner and a CI plumbing gate.
- Spec exported as JSON schemas, docs site, decision records, attribution and notice files.
- Evidence policy: decision proposals and findings must quote the text; near-miss quotes are snapped to the real sentence with number and length guards; failures without a quote are kept as unverified; passes without a quote are dropped.
- Judging in batches of a few rules per prompt so small models answer every rule.
- Tag families: a decision tagged with a specific concern (`metrics`, `backup`, `timeout`, `auth`) also matches rules tagged with its family (`observability`, `recovery` and `data`, `resilience`, `security`), in the engine and the skill script alike.
- Judge prompts ask for the explanation before the verdict and treat an absent requirement as a fail, not unclear.
- A fourth verdict, `n/a`: the judge decides whether a rule's concern is settled by this decision at all, so a database choice is not failed for saying nothing about retries. Not-applicable findings are counted in the record, not listed, and never lower a maturity level.
- Eval runner: `--out` keeps records, `--only` runs one document, and expected decisions accept any-of keyword slots.

- Alignment page at the top of every record: document content hash and version, outcome, statement, conditions, agreed decisions, action items with owners, disposition summary, and an approvals table with name, role, decision and date. Acceptance is digital, by date; there is no signature column. `agent-arb review --approver "Name, Role"` adds pending approvers, the interactive flow ends by asking for owners, conditions and approvers, and `agent-arb sign` records a decision, re-renders the record and derives the outcome.

- Dependent architectures, phase 1 of ADR 0004. Each document is read into an interaction model (components, interactions, owned and used data, identifiers), one section per prompt with every item quoted. The review lists the external parties it found and asks the author for each one's architecture document, or reads the answers from `<document>.dependencies.yaml` when run without a terminal. Supplied documents (Markdown, PDF or Word) are modelled the same way and linked by code, with a basis on each link: stated, shared identifier or shared data. New rule PRC-DEP-001, decided by the engine rather than the model, fails for a dependency with no answer or one deferred; deferred dependencies become conditions of acceptance; answers and document hashes are remembered for the next review. The record gains `interaction_model`, `dependencies` and `links`, and the alignment page a "Dependent architectures" table. Rules gain a `check` field and findings a `dependency` field. The skill gains `scripts/dependencies.py` and the interactions prompt.
- User guide on the documentation site: a walkthrough of a real first review, sign-off and re-review, dependent architectures, company standards, running in CI, using the skill, and troubleshooting, plus reference pages for every command, the configuration and the rule format. `docs/rule-authoring.md` is folded into the rule reference.

### Changed
- Rule review: every pack was reviewed rule by rule.
  - Rules stop matching on the broad `security` tag where a specific tag says it better: the service-to-service pack, IND-REC-003 and IND-SEC-004.
  - Whole-design questions run once per document instead of on every decision: IND-SEC-001, AUT-API-004, AUT-STAB-003 to 005, AUT-EVO-005 and PRC-DEC-006.
  - Default ceilings: service certificates last at most 90 days, and bearer tokens between services at most 60 minutes. A company rule can set shorter limits.
  - PCI DSS: PCI-001 cites 1.2.4 and 12.5.2, PCI-004 covers internal networks explicitly, and PCI-010 requires MFA for all access into the cardholder data environment, per 8.4.2.
  - Overlaps resolved. IND-REL-006 covers config only and IND-SEC-S2S-010 owns secrets. AUT-DIST-003 forbids two-phase commit and AUT-INT-006 owns compensation. AUT-EVO-003 covers consequences and status only. AUT-STR-005 is merged into PRC-DOC-002.
  - Other changes: AUT-DIST-001 narrowed to what a reviewer can check, AUT-STR-003 scoped to boundary decisions, IND-OBS-013 moved to level 3, PRC-DOC-005 raised to high, and sharper evidence hints on IND-RES-006.
- New rules AUT-DIST-007 (ordering without wall clocks) and AUT-DIST-008 (consensus with a majority quorum) from Lamport. Continuous Architecture in Practice is removed from the canon, because the existing rules already cover its checkable principles.
- The Markdown record is the alignment document only: alignment page, levels, service levels, summary. Per-decision findings, document-level findings, advisory answers, compliance traceability and packs used are in the JSON record.
- Evidence policy: a failure whose quote is not in the text is now kept as unverified with the quote removed, instead of being dropped. A pass with an ungrounded quote is still dropped.

### Known limits
- Small local models (3B class) quote rules instead of the document and therefore produce almost no verified passes. Use 7B or larger.
