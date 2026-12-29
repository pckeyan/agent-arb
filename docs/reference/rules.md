# Rule format and vocabulary

A rule is a YAML object inside a pack file. The schema is `spec/rule.schema.json`, and `agent-arb rules validate` checks a pack against it. To write your own company rules, start with [Company standards](../guide/company-standards.md).

## A pack

```yaml
name: acme-standards        # unique across the packs you load
layer: company              # base, company or project
version: 1.0.0
description: What this pack covers.
rules:
  - id: ACME-REL-001
    ...
```

## Rule fields

| Field | Default | Meaning |
|---|---|---|
| `id` | required | A stable identifier. Prefix it by pack, for example `IND-OBS-003` or `ACME-SEC-001`. |
| `title` | required | One line, the requirement in brief. It becomes the action item's text. |
| `scope` | `architecture` | `architecture`, `design`, `implementation` or `practice`. A rule fires only on decisions of the same scope. Practice rules fire on every decision. |
| `target` | `decision` | `decision` runs once per decision. `document` runs once per review, against the outline. |
| `type` | `check` | `check` gives a verdict with a quote. `advisory` gives a question for the author, and the answer is recorded. |
| `severity` | `medium` | `info`, `low`, `medium`, `high` or `critical`. |
| `tags` | `[]` | For non-practice rules, at least one tag must match the decision's tags or their families (below). |
| `requirement` | | What the document must say. Required for a check. |
| `question` | | What the board asks. Required for an advisory. |
| `evidence_hints` | `[]` | Words that usually show the requirement is met. |
| `expects` | `[]` | Shapes the evidence must contain, for example `percentage`, `window`, `lifetime`. They are shown to the judge with the requirement. |
| `applies_when` | | Extra conditions, all of which must hold: `data_classes` (the decision handles one of these), `tags_any` (the decision's expanded tags include one of these), and `min_tier` (the rule applies when the tier number is at most this, so `min_tier: 1` means tier 1 only). |
| `level` | | Maturity level 1 to 4, for observability, alerting and resilience rules. |
| `compliance_refs` | `[]` | Framework references such as `PCI-DSS-v4.0.1 3.5.1`. They feed the compliance table in the JSON record. |
| `check` | | A built-in engine check that decides the rule instead of the model. Today there is one: `dependent-documents`, used by PRC-DEP-001. |
| `source` | required | Where the rule comes from: `kind` (`public-domain`, `cc-by`, `mit`, `author-principle`, `reference` or `company`), `name`, `locator`, `url`, `licence`, and `text_reused` (`none` or `adapted`). |
| `overrides` | | For company and project rules: `{mode, rule, reason}`, where `mode` is `supersedes`, `tightens` or `waives`. |
| `status` | `approved` | `draft`, `approved` or `rejected`. Only approved rules run. Compiled rules start as drafts. |
| `reviewed_by`, `reviewed_on` | | Set by `agent-arb rules approve`. |

Write the requirement so a reviewer could check it from the document alone, and say what the text has to contain. Keep the source's wording out of it and cite the source instead.

## Precedence

Packs load in layer order: base, then company, then project. A later rule changes an earlier one by id:

| Mode | Effect |
|---|---|
| `supersedes` | The base rule is removed and this rule runs in its place. |
| `tightens` | Both run. Use it when your rule is stricter, for example three zones instead of two. |
| `waives` | The base rule is removed and nothing runs in its place. The waiver and its reason are reported by `rules list` and at the start of each review. |

## How rules are selected for a decision

For each confirmed decision, a rule is selected when all of these hold:

1. Its target is `decision`.
2. Its scope matches the decision's scope, or it is a practice rule.
3. It is a practice rule, it has no tags, one of its `applies_when.data_classes` matches the decision, or one of its tags is in the decision's expanded tags.
4. Every `applies_when` condition holds for the decision and the tier.

`agent-arb rules select` shows the result for a decision you describe.

## Tag vocabulary

Decision tags come from this list only. The model is asked to choose from it, and other tags are dropped.

`reliability`, `availability`, `resilience`, `failure`, `timeout`, `retry`, `backpressure`, `spof`, `recovery`, `backup`, `data`, `durability`, `replication`, `consistency`, `scalability`, `capacity`, `performance`, `latency`, `observability`, `metrics`, `logging`, `tracing`, `alerting`, `slo`, `security`, `auth`, `authz`, `identity`, `tls`, `secrets`, `pci`, `cardholder-data`, `encryption`, `key-management`, `cost`, `messaging`, `integration`, `idempotency`, `ordering`, `api`, `versioning`, `concurrency`, `threads`, `domain`, `boundaries`, `coupling`, `delivery`, `deployment`, `testing`, `caching`, `storage`, `network`, `multi-region`, `tenancy`

Practice rules may use other tags, such as `decision-record` or `tradeoff`, because they fire on every decision whatever its tags.

## Tag families

A decision with a specific tag also matches rules tagged with its family. A `timeout` decision is a resilience decision, and a `backup` decision is both a recovery and a data decision.

| Family | Members |
|---|---|
| `observability` | metrics, logging, tracing, alerting, slo |
| `resilience` | timeout, retry, backpressure, failure, spof |
| `reliability` | availability, spof, multi-region |
| `security` | auth, authz, identity, tls, secrets, pci, cardholder-data, encryption, key-management |
| `recovery` | backup, durability, replication |
| `data` | storage, backup, replication, durability, consistency, caching |
| `integration` | messaging, api |

## Data classes

`cardholder-data`, `personal-data`, `health-data`, `credentials`, `financial-data`. A decision carries a data class when its section says such data is handled. Rules with `applies_when.data_classes` run only on those decisions.

## Verdicts

| Verdict | Meaning |
|---|---|
| `pass` | The document meets the rule. It must quote the document, or the finding is dropped. |
| `fail` | The document does not meet the rule, including by saying nothing about it. A failure whose quote is not in the text is kept, marked unverified. |
| `unclear` | The topic is covered but not in enough detail to judge. |
| `n/a` | The rule concerns something this decision does not involve. Counted in the record, not listed, and never lowers a maturity level. |

## Dispositions

What the author decides about each failed or unclear finding during the walk-through. Only failures become action items; an unclear finding stays in the record.

| Disposition | Meaning | Becomes an action item? |
|---|---|---|
| `accepted` | The author agrees and will act. | Yes, for a failure |
| `disputed` | The author disagrees, with a rationale. | Yes, with status `disputed` |
| `revised` | The author has changed, or will change, the design, with a rationale. | Yes |
| `waived` | Not applying here, with a rationale. | No. The waiver is recorded instead. |
| `open` | Skipped. | Only if the failure was verified against the text, or decided by the engine |

## The built-in packs

| Pack | Rules |
|---|---|
| Industry: reliability, resilience, recovery, scalability, observability, security, service-to-service auth, PCI DSS, cost | 67 |
| Authors: distributed foundations, integration, stability and operations, structure and domain, evolution and delivery, API and concurrency | 37 |
| Practice: decision records, documentation, dependent architectures | 16 |

`agent-arb rules list` prints every rule. Every rule's source and licence are listed in `ATTRIBUTIONS.md`.
