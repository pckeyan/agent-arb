# 4. Dependent architectures are asked for, modelled and linked, not guessed

Status: proposed. Date: 2026-12-28.

## Context

A review reads one document. A design rarely stands alone: it calls other services, consumes their events, reads data they own and shares stores with them. Until now nothing in the review looked past the document's own text, so a tier 1 service that relies on a tier 3 one, or a timeout shorter than the dependency's stated latency, passed unnoticed.

Two things make this hard. Designs often do not say "we depend on X"; the dependency shows only through a shared topic, a table, or an entity another team owns. And the default model is small, so it cannot be trusted to read two whole documents and spot conflicts between them.

## Decision

**The author supplies the dependent documents when asked.** After the decisions are confirmed, the review lists the external parties it found in the document, each with the quote it was found in, and asks the author for each one: the path to its architecture or design document (Markdown, PDF or Word), that no document exists (with an owner), that it is not a dependency, or that the answer comes later. It then asks once for anything it missed. There is no command-line flag for this. A run without a terminal reads the same answers from `<document>.dependencies.yaml` next to the document, and the skill asks in chat.

**Each document becomes an interaction model.** One section per prompt, as everywhere else, the model lists components, interactions, data the design owns or uses, and identifiers such as topic, table or endpoint names. Every item carries a quote that must be in the section, or it is dropped. Identifiers in code spans and dotted or CamelCase event names are also found by a pattern, without the model.

**Links between documents carry their basis.** A link is `stated` when the candidate's name matches the other document's title or one of its components, `shared-identifier` when the same identifier appears in both, or `shared-data` when one document uses an entity the other owns. These three are found by code, not the model. Later phases add `inferred`, proposed by the model from two short quotes, and `confirmed`, accepted by the author. A finding on an `inferred` link is at most `unclear`; only the other bases can fail a review. The ceiling is enforced in code.

**Supplying the documents is a rule.** PRC-DEP-001, a document-level rule in the practice pack, fails when an external party has no answer or was deferred, and is unclear when the author said no document exists. It is checked by the engine, not judged by the model, so a company pack can tighten or waive it like any other rule. A deferred dependency also becomes a condition of acceptance, so the record cannot be approved without conditions while it is open.

**Answers are remembered.** The record keeps each dependency's answer, path and content hash. The next review of the same document offers them as defaults and says when a dependency document has changed since.

## Phases

1. Interaction model for the reviewed document and each supplied document, candidate detection, the question step and the answer file, the `stated`, `shared-identifier` and `shared-data` links, PRC-DEP-001, and dependencies on the alignment page.
2. Cross-reference checks on linked pairs: tier inheritance, availability composition, timeout against stated latency, data classes sent against those accepted, auth mode and version. Pairwise `inferred` links with the verdict ceiling. Reuse of approved records from a shared landscape folder.
3. Domain language conflicts, the context-map relationship between domains, an `impact` command listing consumers a changed design breaks, and owners of affected domains added as pending approvers.

## Consequences

The model's job stays narrow: list what one section says, with quotes. Comparison across documents is code, so its findings are reproducible and point at a quote in each document. The author does more work up front, supplying documents, and a missing one is visible on the first page rather than silent. Reviews take longer by one extraction prompt per section of every supplied document. Image-only diagrams are not read; diagrams written as text are read as ordinary section text.
