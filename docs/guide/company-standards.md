# Company standards

The built-in packs hold industry practice. Your own standards go in a company pack that you compile from a document you already have, approve rule by rule, and pass to every review with `--seeds`. Company rules can make a built-in rule stricter, replace it, or switch it off.

## 1. Compile a seed

A seed is any document that states your standards: a PDF, a Markdown file or a YAML file. Compiling happens on your machine without a model.

```bash
agent-arb rules compile standards.pdf --out acme.yaml --name acme
```

```text
7 rules (7 draft) written to acme.yaml. Run `agent-arb rules approve acme.yaml`.
```

How each format is read:

- **Markdown and PDF:** each bullet or line that reads like a requirement becomes one draft rule. That means it contains *must*, *shall*, *should*, *required*, *never*, *always*, *at least* or *no more than*, and is at least 25 characters long. The heading above it, and in a PDF the page, becomes the rule's locator, so every rule points back to where it came from.
- **YAML:** taken as rules as they are, either a list of rules or a whole pack.

The rule ids take their prefix from `--name`: `ACME-001`, `ACME-002` and so on.

## 2. Approve the drafts

Compiled rules are drafts, and drafts never run. Go through them:

```bash
agent-arb rules approve acme.yaml --reviewer "Platform architecture"
```

For each draft you see its id, severity, title, requirement, tags and source, then choose `a` approve, `e` edit, `r` reject or `s` skip for now. Editing lets you change the title, requirement, severity and tags before approving.

**Set the tags when you approve.** The compiler guesses tags from keywords. When it finds none, it uses `general`, which never matches a decision, so the rule would never run. In the example seed, "Every tier 1 service must run in at least three availability zones" compiles with the tag `general`. Edit it to `availability, multi-region, reliability` so it fires on decisions about where the service runs. The tag list is in [Rule format and vocabulary](../reference/rules.md#tag-vocabulary).

After approving, it is worth editing the YAML by hand for what the approve step does not ask about:

- `applies_when.min_tier: 1` for a rule that applies to tier 1 services only;
- `applies_when.data_classes` for rules about card, personal or health data;
- `expects` for the shapes the evidence must contain;
- `overrides` (below).

Then check the pack:

```bash
agent-arb rules validate acme.yaml
```

## 3. Override built-in rules

A company rule names a built-in rule by id and says what it does to it:

```yaml
- id: ACME-REL-001
  title: Tier 1 services run in three availability zones
  severity: high
  tags: [availability, multi-region, reliability]
  requirement: Any tier 1 service is deployed across at least three availability zones, and the design states behaviour on loss of one zone.
  applies_when: {min_tier: 1}
  overrides: {mode: tightens, rule: IND-REL-003, reason: Acme requires three zones for tier 1, not two.}
  source: {kind: company, name: Acme platform standards, locator: Reliability, text_reused: adapted}
  status: approved
```

| Mode | Use it when |
|---|---|
| `tightens` | Your rule is stricter. Both rules run. |
| `supersedes` | Your rule replaces the built-in one, for example a single mandated mechanism instead of a choice. |
| `waives` | The built-in rule does not apply in your company. Give the reason. |

The built-in defaults are written to be tightened. Service certificates may live at most 90 days (IND-SEC-S2S-004) and bearer tokens between services at most 60 minutes (IND-SEC-S2S-005), unless a company rule sets something shorter. For example, the Acme seed's "Tokens between services must never live longer than 15 minutes" becomes a rule that `tightens` IND-SEC-S2S-005.

To see what your packs change:

```bash
agent-arb rules list --seeds acme.yaml
```

```text
120 rules
  ACME-REL-001 tightens IND-REL-003
  ACME-SEC-001 supersedes IND-SEC-S2S-002
  ACME-COST-001 waives IND-COST-002
```

Every review prints the same notes at the start, so the author knows which company rules are in force.

## 4. Use the pack

```bash
agent-arb review design.md --seeds acme.yaml
agent-arb review design.md --seeds ./standards/        # every pack in a folder
agent-arb review design.md --seeds acme.yaml --project orders-rules.yaml
```

A project pack is for rules that apply to one system only. It has the highest precedence and uses the same format.

Keep company packs in version control. The record lists each pack's name, version and content hash, so a review can always be traced to the exact rules it used.

## 5. Find gaps

```bash
agent-arb rules coverage --seeds acme.yaml
```

This counts rules per tag and scope. A thin cell is a topic your standards say little about. To see why a rule did or did not fire on a decision, describe the decision as JSON and run `agent-arb rules select` on it; see the [command reference](../reference/cli.md#agent-arb-rules-select-decisionjson).

## For the skill

The skill reads packs as JSON. Compile and approve with the CLI, then convert:

```bash
python -c "import yaml,json; json.dump(yaml.safe_load(open('acme.yaml')), open('acme.json','w'), indent=1)"
```

Point the skill at the folder holding `acme.json` when it asks for company packs.

The full field list is in [Rule format and vocabulary](../reference/rules.md).
