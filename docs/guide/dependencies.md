# Dependent architectures

A design rarely stands alone. It calls other services, consumes their events, reads data they own, and shares stores with them. Agent ARB asks you for the architecture documents of those systems, reads them, and links them to the design under review, so the record shows what the design relies on and whether its owners have documented it. The design behind this is [ADR 0004](../adr/0004-dependent-architectures.md).

## What happens in a review

After you confirm the decisions:

1. **The design is modelled.** For each section, the model lists the components it names (services, stores, queues, topics, external systems, teams), the interactions between them, and the business data it owns or uses. Every item must carry a quote that is in the section, or it is dropped. Identifiers in code spans, dotted names such as `payment.settled` or `orders.internal`, and URLs are also found by pattern, without the model.
2. **External parties are listed.** A service or external system counts as this design's own only when its name matches the document's title or file name. Everything else is a candidate, together with the sentence it was found in. Teams are never candidates.
3. **You answer for each one.**
4. **Each document you supply is modelled the same way**, one section per prompt, and linked to the design.

## Answering the questions

```text
This design appears to rely on systems it does not describe:
  1. payment gateway S2 "Goals: accept orders from the web and mobile clients, charge the customer's card..."
  2. inventory service S3 "The order flow fans out to the payment gateway, the inventory service and the fu..."
For each, give the path of its architecture or design document (.md, .pdf, .docx), or [s] no document exists, [n] not a dependency, [l] later.
  1. payment gateway [l]: ~/designs/payment-gateway-design.md
     payment-gateway-design.md: Payment Gateway: design document, 5 sections. Is this the payment gateway design? [Y/n]:
  2. inventory service [l]: l
```

| Answer | Meaning | What the record shows |
|---|---|---|
| A path | The system's architecture or design document. Markdown, PDF and Word are read. The path is checked, and you confirm the document by its title. | The document's title and content hash, and the links found |
| `s` | No document exists. You are asked who owns the system. | PRC-DEP-001 is *unclear* for it |
| `n` | Not a dependency, for example a shared platform piece you do not want reviewed here. | Kept in the JSON for the audit trail, nothing else |
| `l` | Later. | PRC-DEP-001 *fails* for it, an action item is created, and a condition of acceptance is added |
| Enter | Accept the default in brackets: the previous answer if there is one, otherwise `l`. | |

Then you are asked once for anything the list missed:

```text
Any other system or domain this design depends on, or that depends on it?
  name (blank to finish): fraud scoring
  fraud scoring: path of its architecture or design document ..., or [s] ..., [n] ..., [l] later
```

Include systems that depend on this design as well, because a change here can break them.

## How documents are linked

Links are found by code, not the model, and each one records how it was found:

| Basis | Found when | Example |
|---|---|---|
| `stated` | The dependency's name matches the other document's title or one of the components it designs. | "payment gateway" here, *Payment Gateway: design document* there |
| `shared-identifier` | The same topic, table, endpoint, event or host name appears in both documents. | The trust domain `orders.internal` in both |
| `shared-data` | One document uses a business entity that the other owns. | Orders shows *payment status*, and the gateway is its system of record |

Each link keeps a quote from each document. They are in the JSON record under `links`. The alignment page shows the count and the bases for each dependency.

## Rule PRC-DEP-001

*Dependent architectures are supplied for review* is a high-severity practice rule decided by the engine, not the model:

| Situation | Verdict |
|---|---|
| Every external party has a document or is marked not a dependency | pass |
| The author says no document exists | unclear, one finding per dependency |
| No answer, or deferred | fail, one finding per dependency, each an action item |
| No external party found and none named | n/a |

Like any rule, a company pack can tighten it, for example to require a document for every dependency of a tier 1 service, or waive it.

## Running without a terminal

In CI nobody can answer, so put the answers in `<document>.dependencies.yaml` next to the document. Paths are relative to that file:

```yaml
dependencies:
  - {name: payment gateway, document: payment-gateway-design.md}
  - {name: inventory service, answer: later}
  - {name: platform team, answer: not-a-dependency}
  - {name: customer profile, answer: none, owner: CRM team}
```

`answer` is one of `document`, `none`, `not-a-dependency` or `later`, and defaults to `document` when a `document` path is given. Names are matched loosely, so `Payments API` matches `payment`. An entry that matches no candidate is treated as a dependency you named yourself. In an interactive review, the file's answers are offered as the defaults.

Without the file, a non-interactive review records every candidate as unanswered, so PRC-DEP-001 fails for each. That is deliberate: a pipeline cannot skip the question by not asking it.

## The next review

The record keeps every answer with the document's path and content hash. The next review of the same document, written to the same output folder, offers those answers as defaults, and says when a dependency's document has changed:

```text
  payment gateway: payment-gateway-design.md has changed since the last review
```

The alignment page marks it too. Answers in the `.dependencies.yaml` file take precedence over the previous record.

## Limits today

- The model decides what each section names. A small model misses components and gets data ownership wrong, which means fewer candidates and fewer shared-data links. A 7B-class model or larger does better.
- To avoid missing a dependency, any service not named like the document is asked about. Expect a few candidates that are really part of the design, and answer `n` for them.
- Diagrams are read only when they are written as text, such as Mermaid or PlantUML in a Markdown file. Images are not read.
- Links show *that* two designs touch, not whether they agree. Checks across linked documents, such as tier inheritance, availability composition, timeouts against stated latency, data classes, auth and versions, are the next phase in ADR 0004.

## In the skill

The skill runs the same step in conversation. The host model lists each section's components with quotes, and `scripts/dependencies.py` finds the identifiers, candidates and links and decides PRC-DEP-001, using the same logic as the CLI. See [Using the skill](skill.md).
