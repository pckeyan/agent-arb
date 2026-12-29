# Troubleshooting

## The model endpoint

**`model endpoint http://localhost:11434/v1 did not answer`**
Nothing is listening at `[model].base_url`. Start Ollama (`ollama serve`, or open the app), or point `base_url` at your server. See [Configuration](reference/config.md).

**`endpoint is up but model 'llama3.2:3b' is not loaded`**
The server answers but does not serve that model. Pull it (`ollama pull llama3.2:3b`) or set `[model].name` to one of the models listed.

**`S4 Storage decision: model error, skipped (model call failed: ...)`**
One prompt failed twice: a timeout, a server error, or a reply with no JSON object. The review carries on without that section's decisions or findings. Raise `timeout_seconds` for a slow machine, or try a model that follows JSON instructions better. The manifest shows which prompt it was.

## Weak or noisy findings

**Many findings say "The model returned no finding for this rule."**
The model skipped rules in a batch, so each skipped rule is reported as unclear rather than disappearing. Lower `[review].rules_per_prompt` (try 3 or 4), or use a larger model.

**`D4: dropped 1 finding(s) whose quote was not in the text`**
The model passed a rule but quoted something that is not in the section, often the rule itself. A pass must point at evidence, so it is dropped. Occasional drops are normal. Frequent drops mean the model is too small to quote accurately.

**A finding ends with `[the quote offered was not in the text; unverified]` or `[no quote offered; ...]`**
The model failed the rule but could not quote the document. The failure is kept so you can judge it, but it is marked unverified. It becomes an action item only if you accept, dispute or revise it in the walk-through.

**A finding ends with `[quote matched to the nearest sentence]`**
The model paraphrased a sentence closely, and the quote was replaced with the real sentence from the document. The finding counts as verified.

**Practice rules fail on almost every decision.**
Rules such as PRC-DEC-001 to 003 ask each decision to state its problem, the options rejected and the trade-off. Design documents often state only the choice. The findings are fair, but if your documents follow a different convention, waive or supersede those rules in a company pack; see [Company standards](guide/company-standards.md#3-override-built-in-rules).

**Few decisions are found.**
Check the split with `agent-arb ingest <document>`. A document with few headings becomes a few very large sections. For PDFs, headings are guessed from short numbered or title-case lines; exporting the design to Markdown or Word usually splits it better. A larger model also finds more decisions.

**A rule you expected did not fire.**
Describe the decision as JSON and run `agent-arb rules select` on it. The usual causes are a scope mismatch, a tag that is not in the decision's tags or their families, or `min_tier` excluding the tier you passed. See [How rules are selected](reference/rules.md#how-rules-are-selected-for-a-decision).

## Dependent architectures

**Too many candidates, some of which are part of the design itself.**
Any service not named like the document is asked about, because small models claim nearly every service as the design's own. Answer `n` for those. The answers are remembered for the next review.

**A dependency you know about is missing from the list.**
Name it when asked "Any other system or domain this design depends on?", or add it to `<document>.dependencies.yaml`.

**PRC-DEP-001 fails for every candidate in CI.**
A run without a terminal cannot ask, so every candidate is unanswered. Add `<document>.dependencies.yaml` next to the document; see [Running without a terminal](guide/dependencies.md#running-without-a-terminal).

**`payment gateway: ... could not be read; recorded as unanswered`**
The path in the answers file does not exist or is not a supported type. Paths are relative to the answers file, not to the current folder.

**No links were found for a supplied document.**
The two documents share no name, identifier or owned data that the model listed. Links only show that two designs touch; their absence is information, not an error. A larger model finds more components and data.

## Records

**The previous record was replaced.**
Each review writes `<document>.record.md` and `.record.json` again in the output folder. Commit the folder, or use a different `--out` per revision, to keep the history.

**`sign` says `no action A7 in the record`.**
Action ids are numbered per record. Open the Markdown record for the current ids.
