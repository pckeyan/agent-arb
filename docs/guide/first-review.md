# Your first review

This page goes through one interactive review of the example design in the repository, `examples/orders-service-design.md`. It is reviewed at tier 1 with the fictional Acme company pack and `qwen2.5:7b`, and the payment gateway's design, `examples/payment-gateway-design.md`, is supplied as a dependent architecture. The output shown is from a real run, shortened where marked.

## Before you start

- Install the CLI and run `agent-arb init`; see [Install](../install.md).
- Use a 7B-class model or larger. The 3B default is fine for trying the tool, but it produces few verified findings.
- Check how the document splits into sections. A section is what one prompt carries:

```bash
agent-arb ingest examples/orders-service-design.md
```

## Run it

```bash
agent-arb review examples/orders-service-design.md --tier 1 \
    --seeds examples/seeds/acme-overrides.yaml \
    --approver "Priya Natarajan, Head of Platform" --document-version v3 \
    --model qwen2.5:7b
```

The review starts by saying what it loaded and which company rules change the built-in ones:

```text
9 sections, 120 approved rules from 17 packs, model qwen2.5:7b
  note: ACME-REL-001 tightens IND-REL-003
  note: ACME-SEC-001 supersedes IND-SEC-S2S-002
  note: ACME-COST-001 waives IND-COST-002
```

There are four points where it stops for you. At every prompt, Enter takes the default shown in brackets.

## 1. Confirm the decisions

The model reads one section at a time and proposes the decisions in it, each with a sentence copied from the text. A proposal whose quote is not in the section is dropped before you see it.

```text
  S4 Storage decision: 1 decision(s)
  S5 Payment handling: 1 decision(s)
  S6 Service-to-service calls: 6 decision(s)
  ...

Proposed decisions. For each: [k]eep, [e]dit title, [d]rop.

D1. Use a dedicated PostgreSQL cluster for orders
   section S4, scope architecture, tags reliability, availability, resilience, backup, recovery, storage
   "We chose a dedicated PostgreSQL cluster for orders because a shared schema would couple our release cycles."
   keep/edit/drop [k]:
...
D10. Alerts fire on error budget burn rate
   section S8, scope architecture, tags none
   "Alerts fire on error budget burn rate over one hour and six hour windows and page the orders on-call rotation; each alert links to a runbook."
   keep/edit/drop [k]:
```

What to look at:

- **Is it really a decision?** A decision is a choice that could have gone another way. Drop restatements of requirements and background.
- **Are the tags right?** Tags decide which rules run. D10 has no tags, so only practice rules will judge it. Choose `e` and give it `alerting, observability, slo` to bring in the alerting rules. The vocabulary is in [Rule format and vocabulary](../reference/rules.md#tag-vocabulary).
- **Is one choice split into several?** Here the model split S6 into six decisions. That is acceptable, but every decision is judged against the practice rules separately, so more decisions mean more findings.

## 2. Answer for dependent architectures

Next the review lists the systems the design relies on but does not describe, with the sentence each was found in:

```text
This design appears to rely on systems it does not describe:
  1. checkout API S5 "The checkout API receives the card number, expiry and card verification code from the client."
  2. payment gateway S5 "We tokenise the primary account number at the edge using the payment gateway's vault so that only a "
  3. cloud key management service S5 "Stored tokens are encrypted at rest with keys held in the cloud key management service and rotated y"
  4. logging library S5 "Logs are scrubbed of the account number by a redaction filter in the logging library before shipping"
  5. inventory S6 "Calls to inventory have a 300 ms timeout and are retried twice with exponential backoff and jitter."
  6. fulfilment queue S3 "the inventory service and the fulfilment queue."
  7. fulfilment topic S7 "Orders publishes an OrderPlaced event to the fulfilment topic using a transactional outbox, so an or"
For each, give the path of its architecture or design document (.md, .pdf, .docx), or [s] no document exists, [n] not a dependency, [l] later.
```

For each one, type a path, `s`, `n` or `l`. In this example, sensible answers would be:

| Candidate | Answer | Why |
|---|---|---|
| checkout API | `n` | It is the orders service's own API, not a dependency. |
| payment gateway | `examples/payment-gateway-design.md` | The gateway team's design. |
| cloud key management service | `s`, owner "Cloud platform" | A provider service with no internal design document. |
| logging library | `n` | A library, not a system with its own architecture. |
| inventory | `l` | The inventory team's document is not ready yet. |
| fulfilment queue, fulfilment topic | the fulfilment design, or `l` | |

Each path is checked, and you confirm the document by its title:

```text
     payment-gateway-design.md: Payment Gateway: design document, 5 sections. Is this the payment gateway design? [Y/n]:
```

Then you are asked once for anything the list missed. Each supplied document is read one section at a time and linked to the design:

```text
  payment gateway: payment-gateway-design.md, 5 sections, 2 link(s)
  dependencies: 7 external parties, 1 document(s) supplied, 2 link(s)
```

Both links are real: the gateway is named in its own title (*stated*), and the trust domain `orders.internal` appears in both documents (*shared identifier*). Every candidate answered `l` becomes a failed PRC-DEP-001 finding, an action item and a condition of acceptance. More in [Dependent architectures](dependencies.md).

## 3. Walk through the findings

For each decision, the selected rules are judged a few at a time, and quotes are checked against the section. Then you see every failed or unclear finding:

```text
D1 Use a dedicated PostgreSQL cluster for orders: 21 finding(s) to walk through. [a]ccept, [d]ispute, [r]evise, [w]aive, [s]kip

  ACME-REL-001 [high] Tier 1 services run in three availability zones: fail
  The decision states that the PostgreSQL cluster runs in two availability zones, which does not meet the requirement of three availability zones as stated in the rule. ...
  quote: "The cluster runs in two availability zones with synchronous replication and a replication lag alarm at 500 ms."
  disposition [a]:
```

This is a good finding. The company rule tightened the built-in two-zone rule to three for tier 1, and the quote is real. Your choices:

| Key | Disposition | Use it when | You are asked for |
|---|---|---|---|
| `a` | accepted | You agree and will act. | |
| `d` | disputed | You think the finding is wrong. | A rationale |
| `r` | revised | You have changed, or will change, the design. | A rationale |
| `w` | waived | The rule does not apply here, for a reason the board should see. | A rationale |
| `s` | open | You want to leave it for now. | |

**Do not just press Enter through the list.** The default is accept, and every accepted failure becomes an action item, even one the model could not quote. In this run, accepting every default produced 78 action items, most of them repeats of the practice rules PRC-DEC-001 to 003 on each of the ten decisions. Read each finding. Dispute those that misread the text, waive those that do not apply, and skip those you are unsure of. A skipped failure becomes an action only if its quote was verified.

How to read a finding:

- **`fail` with a quote**: the quote is verified to be in the document. It is the strongest kind of finding.
- **`fail` ending in `[no quote offered; ...]` or `[... unverified]`**: the model says something is missing but could not point at the text. Check it yourself.
- **`unclear` with "The model returned no finding for this rule."**: the model skipped the rule. That says nothing about your design. See [Troubleshooting](../troubleshooting.md#weak-or-noisy-findings).

After each decision's findings, the board's advisory questions for it follow. Type an answer or press Enter to leave it blank; the answers go into the JSON record:

```text
D4 Workload identities are issued by SPIRE under the trust domain orders.internal.: 2 question(s) from the board.
  Is this a one-way door or a two-way door? What would it cost to reverse it in a year, and what would it cost to defer it until more is known?
  answer []:
```

With `--challenge`, these questions come before the findings instead, so you explain the decision before you see what the board thinks of it.

Last come the document-level rules, judged once against the outline, including PRC-DEP-001 for each deferred dependency.

## 4. Set up the alignment page

Finally, the review asks for what goes on the page your approvers sign:

```text
Alignment. 78 action item(s) will go on the first page.
  A1 [critical] ACME-SEC-001 Internal traffic uses the Acme platform CA for mutual TLS
  owner []:
  ...
  condition of acceptance (blank to finish) []:
  one-line statement for approvers []:
  outcome requested: [p]ending, [a]pproved, approved with [c]onditions, [n]ot approved [p]:
  approver as "Name, Role" (blank to finish) []:
```

Give an owner for each action (a team name is fine), add any conditions beyond the dependency ones, write one sentence for approvers, and leave the outcome as pending until they decide.

## The record

```text
record: .agent-arb/orders-service-design.record.md
        .agent-arb/orders-service-design.record.json
manifest: .agent-arb/orders-service-design.manifest.jsonl
```

The Markdown starts with the alignment page:

```text
**Document.** `orders-service-design.md`, version v3, content hash `617e7ab08614507c`. Reviewed 2026-12-29 with model `qwen2.5:7b` at service tier 1.
**Outcome.** Pending. Not all approvers have decided.
**Conditions.**
1. Supply the architecture or design document for checkout API, and review this design's links to it.
...
### Dependent architectures
| Dependency | Answer | Document | Links |
| payment gateway | document supplied | Payment Gateway: design document (`f87dae698a54d0a1`) | 2 (shared-identifier, stated) |
| inventory | deferred |  |  |
```

It continues with the decisions, action items, disposition summary and approvals, and then:

- **Levels.** For observability, alerting and resilience: the highest level at which every selected rule passed, against the target for the tier. In this run resilience was observed at level 0 against a target of 3, with the missing rules listed.
- **Service levels stated in the document.** Every sentence mentioning a percentile, availability, error budget, SLO, SLA, RPO or RTO, so approvers can see the commitments at a glance.
- **Summary.** Here: 10 decisions, 131 findings, 78 failed and 10 not applicable; failed by severity critical 1, high 28, medium 49.

The JSON holds everything else: every finding with its quote, verdict, disposition and rationale, the advisory answers, the compliance rows, the packs used with their content hashes, and the interaction models, dependencies and links. The manifest lists what every prompt carried.

## Next

- Ask your approvers to sign: [Sign-off and re-review](sign-off.md).
- Turn your own standards into rules: [Company standards](company-standards.md).
- Run it in a pipeline: [Running in CI](ci.md).
