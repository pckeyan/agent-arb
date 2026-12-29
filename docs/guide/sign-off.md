# Sign-off and re-review

A review ends with a record. The first page of `<document>.record.md` is the alignment page, the page stakeholders read and accept. This page explains how acceptance is recorded and what happens when the design changes.

## What is on the alignment page

| Part | What it holds |
|---|---|
| Purpose | One paragraph on what the page is and how acceptance works. |
| Document | The file name, the version label from `--document-version`, and a content hash. The acceptance applies to that revision only. |
| Outcome | Pending, approved, approved with conditions, or not approved. |
| Statement | The author's one line for approvers. |
| Conditions | What must be true for the acceptance to hold. A dependency whose document was deferred is added here automatically. |
| Agreed decisions | Every confirmed decision, with the option chosen and its section. |
| Action items | Every failure the author must act on, with severity, owner and status. |
| Dependent architectures | The systems this design relies on, what the author said about each, and how many links were found. See [Dependent architectures](dependencies.md). |
| Disposition summary | How many failed or unclear findings were accepted, disputed, revised, waived or left open. |
| Approvals | Name, role, decision and date for each approver. |

Below the alignment page come the maturity levels, the service levels stated in the document, and a summary. The Markdown stops there. Every finding, with its quote, verdict, disposition and rationale, is in `<document>.record.json`.

## Where action items come from

A finding becomes an action item when its verdict is `fail` and either:

- its quote was verified against the document; or
- the engine decided it rather than the model (PRC-DEP-001); or
- the author accepted, disputed or revised it in the walk-through.

A waived finding never becomes an action item; the waiver and its rationale are recorded instead. An unverified failure that nobody looked at stays in the JSON only, because a claim the model could not ground in the text is not a commitment.

## Adding approvers

Name them when you run the review:

```bash
agent-arb review design.md --approver "Priya Natarajan, Head of Platform" --approver "Daniel Okafor, Security Architect"
```

In an interactive review you are also asked for approvers at the end. Each approver starts as a pending row with no date.

## Recording a decision

Acceptance is digital. The date entered against an approver's name is the acceptance; there is no signature column.

```bash
agent-arb sign .agent-arb/design.record.json --name "Daniel Okafor" --role "Security Architect" \
    --decision approved-with-conditions --note "rotate keys before launch" \
    --condition "State the retry budget before launch" --owner A3="orders team"
```

`sign` updates the JSON, writes the Markdown again and works out the outcome:

| Approvals so far | Outcome |
|---|---|
| Anyone rejected | Not approved |
| Anyone still pending | Pending |
| Anyone approved with conditions, or the record has conditions | Approved with conditions |
| Everyone approved and there are no conditions | Approved |

A name and role that are already on the page update that row; a new name adds a row. `--date` records an acceptance made on an earlier day. Only the person named, or someone they delegate to, should record their decision.

## When the design changes

The acceptance applies to one content hash. A changed document needs a new review:

```bash
agent-arb review design.md --document-version v4
```

The new review writes a new record in the same output folder, replacing the previous one, and approvers sign again. Before running it, keep a copy of the accepted record, or commit the output folder to version control, which is the simplest way to keep the history. The manifest is appended to rather than replaced, so it keeps a line for every prompt of every run.

What the new review carries over: the answers for dependent architectures, offered as defaults, together with a note for each dependency whose document has changed since the last review.

## In the skill

The skill writes the same two files. When a stakeholder decides, the host updates their row in the approvals table in both files and sets the outcome by the same rules. It never changes an approver's row on their behalf.
