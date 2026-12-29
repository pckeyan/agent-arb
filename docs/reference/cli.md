# Command reference

Every command prints its own help with `--help`. This page lists them all in one place.

## `agent-arb init`

Writes the default configuration to `~/.config/agent-arb/config.toml` if none exists, then checks that the model endpoint answers and serves the configured model. Run it once after installing, and again after changing `[model]`. See [Configuration](config.md).

## `agent-arb version`

Prints the engine version. The same version is written into every record.

## `agent-arb ingest <document>`

Shows how a document splits into sections, without calling the model. Each line gives the section reference, its line range, its heading and its size.

```text
$ agent-arb ingest examples/orders-service-design.md
  S1  L1-4  # Orders Service: design document  (80 chars)
  S2  L5-12  ## Goals and non-goals  (405 chars)
  S3  L13-16  ## Context  (197 chars)
  S4  L17-20  ## Storage decision  (435 chars)
  ...
  S9  L39-41  ## Open questions  (139 chars)
```

Use it before a review to check that headings split the document where you expect. A section is the unit a prompt carries, so a long section with no subheadings becomes one large prompt. Markdown, PDF, Word (`.docx`) and plain text are supported. In a PDF, lines that look like headings are promoted to headings.

## `agent-arb review <document>`

Reviews a design document decision by decision and writes a record. See [Your first review](../guide/first-review.md) for a full session.

| Option | Meaning |
|---|---|
| `--seeds`, `-s <path>` | A compiled company pack file or a folder of them. Repeatable. Company rules override base rules by id. |
| `--project <path>` | A project-level pack file. It has the highest precedence. |
| `--out`, `-o <folder>` | Where the record and manifest are written. Default `.agent-arb` in the current folder. |
| `--tier <n>` | Service tier: 1 is most critical, 3 least. Default from `[review].default_tier`. |
| `--interactive` / `--no-interactive` | Interactive by default: you confirm decisions, answer for dependencies, walk through findings and set up the alignment page. Without a terminal, use `--no-interactive`. |
| `--challenge` / `--no-challenge` | Ask the board's advisory questions before showing findings for each decision, rather than after. Default from `[review].challenge_mode`. |
| `--model <name>` | Model name for this run, overriding the config. |
| `--approver "Name, Role"` | Add a pending approver to the alignment page. Repeatable. |
| `--document-version <label>` | A version label shown on the alignment page next to the content hash. |
| `--no-builtin` | Use only the packs you pass. Meant for tests. |

The review also reads `<document>.dependencies.yaml` next to the document if it exists, and the previous record in the output folder if there is one. See [Dependent architectures](../guide/dependencies.md).

Output, in the `--out` folder:

| File | Contents |
|---|---|
| `<document>.record.md` | The alignment document people read and accept. |
| `<document>.record.json` | Everything: decisions, every finding with its quote and disposition, advisory answers, compliance rows, packs used, interaction models, dependencies and links. |
| `<document>.manifest.jsonl` | One line per prompt: which step, which document and section, which rule ids, prompt size, model. It is appended to on every run. |

## `agent-arb sign <record.json>`

Records one stakeholder's decision on an existing record, then writes the Markdown again and works out the outcome. See [Sign-off and re-review](../guide/sign-off.md).

| Option | Meaning |
|---|---|
| `--name <name>` | Required. The approver's name. |
| `--role <role>` | Required. The approver's role, for example `Head of Platform`. |
| `--decision <d>` | `approved` (default), `approved-with-conditions` or `rejected`. |
| `--note <text>` | One line, shown next to the decision. |
| `--date <YYYY-MM-DD>` | The acceptance date. Default today. The date is the acceptance; there is no signature. |
| `--condition <text>` | Add a condition of acceptance. Repeatable. |
| `--owner A3=<name>` | Assign an owner to an action item. Repeatable. |

## `agent-arb rules compile <seed>`

Compiles a seed document into a draft pack, locally and without a model. See [Company standards](../guide/company-standards.md).

| Option | Meaning |
|---|---|
| `--out`, `-o <file>` | Where to write the pack. Default `company-pack.yaml`. |
| `--name <name>` | The pack name, which also sets the rule id prefix. Default: the seed's file name. |

## `agent-arb rules approve <pack.yaml>`

Takes you through every draft rule in a pack, one at a time: `a` approve, `e` edit the title, requirement, severity and tags then approve, `r` reject, `s` skip. Each decision records the reviewer and the date. Only approved rules ever run.

| Option | Meaning |
|---|---|
| `--reviewer <name>` | Recorded on every rule you approve or reject. Asked for if not given. |

## `agent-arb rules list`

Lists the approved rules after precedence is applied, one per line with id, severity, scope, target, type and title, then reports which base rules your packs override. Options: `--seeds`, `-s` (repeatable) and `--no-builtin`.

## `agent-arb rules coverage`

Counts rules per tag and scope. Thin cells show where your packs have gaps. Option: `--seeds`, `-s`.

## `agent-arb rules select <decision.json>`

Shows which rules one decision would pull in, given as JSON in the shape of `spec/decision.schema.json`. Use it to check why a rule did or did not fire. Options: `--tier` (default 2) and `--seeds`, `-s`.

```bash
echo '{"id":"D1","title":"t","section_ref":"S1","tags":["timeout"]}' > d.json
agent-arb rules select d.json --tier 1
```

## `agent-arb rules validate <path>`

Validates a pack file, or every pack in a folder, against the schema. It also checks for duplicate ids, check rules without a requirement, advisory rules without a question, and unknown engine checks. It exits non-zero on any failure, so it can run in CI.
