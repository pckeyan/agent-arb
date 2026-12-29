"""The agent-arb command line."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Annotated

import typer

from . import __version__
from .alignment import add_approver, assign_owner, derive_actions, document_hash, sign
from .compile import compile_seed, dump_pack
from .config import CONFIG_PATH, load_config, write_default_config
from .decisions import propose_decisions
from .dependencies import (
    CHECK_DEPENDENT_DOCUMENTS,
    CHECKS,
    answers_path,
    dependency_conditions,
    dependent_document_findings,
    document_title,
    extract_model,
    find_candidates,
    link_models,
    load_answers,
    merge_answers,
    previous_answers,
)
from .ingest import outline, read_document, split_sections
from .llm import Model, ModelError, OpenAICompatibleModel
from .manifest import Manifest
from .models import (
    AdvisoryAnswer,
    Decision,
    DependencySource,
    Finding,
    InteractionModel,
    Layer,
    Link,
    Outcome,
    Pack,
    PackRef,
    Record,
    Rule,
    RuleType,
    Status,
)
from .record import compliance_rows, level_summary, service_levels, write_record
from .review import advisories_for, judge_decision, judge_document
from .rules import RuleSet, load_builtin_packs, load_pack, load_packs_from_dir, load_tiers

app = typer.Typer(help="Agent ARB: an architecture review board you can run on your laptop.", no_args_is_help=True)
rules_app = typer.Typer(help="Compile, approve and inspect rule packs.", no_args_is_help=True)
app.add_typer(rules_app, name="rules")

LEVEL_AREAS = ("observability", "alerting", "resilience")


def _model_from_config() -> Model:
    cfg = load_config()
    return OpenAICompatibleModel(cfg.model.base_url, cfg.model.name, cfg.model.api_key, cfg.model.timeout_seconds)


def _load_all_packs(seeds: list[Path], project: Path | None, no_builtin: bool) -> list[Pack]:
    packs: list[Pack] = [] if no_builtin else load_builtin_packs()
    for s in seeds:
        if s.is_dir():
            packs.extend(load_packs_from_dir(s))
        elif s.suffix in {".yaml", ".yml"}:
            packs.append(load_pack(s))
        else:
            raise typer.BadParameter(f"{s} is not a compiled pack; run `agent-arb rules compile` first")
    if project is not None:
        p = load_pack(project)
        p.layer = Layer.PROJECT
        packs.append(p)
    return packs


@app.command()
def version() -> None:
    """Print the engine version."""
    typer.echo(f"agent-arb {__version__}")


@app.command()
def init() -> None:
    """Write the default config and check the model endpoint answers."""
    path = write_default_config()
    typer.echo(f"config: {path}")
    cfg = load_config()
    model = OpenAICompatibleModel(cfg.model.base_url, cfg.model.name, cfg.model.api_key, cfg.model.timeout_seconds)
    try:
        names = model.ping()
    except Exception as e:  # noqa: BLE001
        typer.secho(f"model endpoint {cfg.model.base_url} did not answer: {e}", fg="red")
        typer.echo("Start Ollama, or edit [model] in the config file to point at your endpoint.")
        raise typer.Exit(1) from None
    if cfg.model.name not in names:
        typer.secho(
            f"endpoint is up but model '{cfg.model.name}' is not loaded. Available: {', '.join(names) or 'none'}",
            fg="yellow",
        )
        typer.echo(f"Pull it (for Ollama: ollama pull {cfg.model.name}) or change [model].name in {CONFIG_PATH}.")
        raise typer.Exit(1)
    typer.secho(f"model '{cfg.model.name}' at {cfg.model.base_url} is ready", fg="green")


@app.command()
def ingest(document: Path) -> None:
    """Show how a document splits into sections. No model is used."""
    for s in split_sections(read_document(document)):
        typer.echo(f"{s.ref:>4}  L{s.start_line}-{s.end_line}  {'#' * s.level} {s.heading}  ({len(s.text)} chars)")


@app.command()
def review(
    document: Path,
    seeds: Annotated[
        list[Path], typer.Option("--seeds", "-s", help="Compiled company pack files or folders. Repeatable.")
    ] = None,
    project: Annotated[Path | None, typer.Option("--project", help="A project-level pack file.")] = None,
    out: Annotated[Path, typer.Option("--out", "-o", help="Output folder for the record and manifest.")] = Path(
        ".agent-arb"
    ),
    tier: Annotated[
        int | None, typer.Option("--tier", help="Service tier, 1 is most critical. Default from config.")
    ] = None,
    interactive: Annotated[
        bool, typer.Option("--interactive/--no-interactive", help="Confirm decisions and walk through findings.")
    ] = True,
    challenge: Annotated[
        bool | None, typer.Option("--challenge/--no-challenge", help="Ask advisory questions before showing findings.")
    ] = None,
    no_builtin: Annotated[bool, typer.Option("--no-builtin", help="Use only the packs you pass. For tests.")] = False,
    model_override: Annotated[str | None, typer.Option("--model", help="Model name, overriding config.")] = None,
    approvers: Annotated[
        list[str] | None,
        typer.Option("--approver", help='Stakeholder expected to accept, as "Name, Role". Repeatable.'),
    ] = None,
    document_version: Annotated[
        str, typer.Option("--document-version", help="Version label of the document, for the alignment page.")
    ] = "",
) -> None:
    """Review a design document decision by decision and write a record."""
    if seeds is None:
        seeds = []
    cfg = load_config()
    tier = tier if tier is not None else cfg.review.default_tier
    challenge = cfg.review.challenge_mode if challenge is None else challenge
    model = _model_from_config()
    if model_override:
        model.name = model_override  # type: ignore[attr-defined]
    packs = _load_all_packs(seeds, project, no_builtin)
    run_review(
        document,
        packs,
        model,
        out,
        tier,
        interactive,
        challenge,
        cfg.review.rules_per_prompt,
        approvers=[_split_approver(a) for a in approvers or []],
        document_version=document_version,
    )


def _split_approver(value: str) -> tuple[str, str]:
    name, _, role = value.partition(",")
    if not name.strip() or not role.strip():
        raise typer.BadParameter(f'approver must be "Name, Role", got {value!r}')
    return name.strip(), role.strip()


@app.command("sign")
def sign_cmd(
    record_path: Annotated[Path, typer.Argument(help="The .record.json written by review.")],
    name: Annotated[str, typer.Option("--name", help="Approver's name.")],
    role: Annotated[str, typer.Option("--role", help="Approver's role, for example 'Head of Platform'.")],
    decision: Annotated[
        str, typer.Option("--decision", help="approved, approved-with-conditions or rejected.")
    ] = "approved",
    note: Annotated[str, typer.Option("--note", help="One line, recorded next to the decision.")] = "",
    date: Annotated[str, typer.Option("--date", help="Acceptance date, YYYY-MM-DD. Default today.")] = "",
    conditions: Annotated[
        list[str] | None, typer.Option("--condition", help="Add a condition of acceptance. Repeatable.")
    ] = None,
    owners: Annotated[
        list[str] | None, typer.Option("--owner", help='Assign an action, as "A3=Name". Repeatable.')
    ] = None,
) -> None:
    """Record a stakeholder's acceptance on an existing record and re-render it. The date is the acceptance."""
    if decision not in {"approved", "approved-with-conditions", "rejected"}:
        raise typer.BadParameter("decision must be approved, approved-with-conditions or rejected")
    record = Record.model_validate_json(record_path.read_text(encoding="utf-8"))
    for c in conditions or []:
        if c not in record.conditions:
            record.conditions.append(c)
    for o in owners or []:
        action_id, _, owner = o.partition("=")
        try:
            assign_owner(record, action_id.strip(), owner.strip())
        except KeyError:
            raise typer.BadParameter(f"no action {action_id.strip()} in the record") from None
    approval = sign(record, name, role, decision, note, date)  # type: ignore[arg-type]
    stem = record_path.name.removesuffix(".record.json")
    rules = RuleSet(load_builtin_packs()).rules
    md, _ = write_record(record, rules, record_path.parent, stem)
    typer.secho(f"{approval.name} ({approval.role}): {approval.decision} on {approval.date}", fg="green")
    typer.echo(f"outcome: {record.outcome}")
    typer.echo(f"record: {md}")


def run_review(
    document: Path,
    packs: list[Pack],
    model: Model,
    out: Path,
    tier: int,
    interactive: bool,
    challenge: bool,
    rules_per_prompt: int = 6,
    approvers: list[tuple[str, str]] | None = None,
    document_version: str = "",
) -> Record:
    """The whole flow. Shared by the CLI and the evals."""
    ruleset = RuleSet(packs)
    text = read_document(document)
    sections = split_sections(text)
    by_ref = {s.ref: s for s in sections}
    out.mkdir(parents=True, exist_ok=True)
    manifest = Manifest(out / f"{document.stem}.manifest.jsonl")
    typer.echo(
        f"{len(sections)} sections, {len(ruleset.rules)} approved rules from {len(packs)} packs, model {model.name}"
    )
    for base, over, mode in ruleset.shadowed:
        typer.echo(f"  note: {over} {mode} {base}")

    # 1. decisions, one section per prompt
    decisions: list[Decision] = []
    for s in sections:
        try:
            found, dropped = propose_decisions(s, model, manifest, start_index=len(decisions) + 1)
        except ModelError as e:
            typer.secho(f"  {s.ref} {s.heading}: model error, skipped ({e})", fg="yellow")
            continue
        decisions.extend(found)
        note = f", {dropped} dropped for an evidence quote not in the text" if dropped else ""
        typer.echo(f"  {s.ref} {s.heading}: {len(found)} decision(s){note}")
    if interactive:
        decisions = _confirm_decisions(decisions)
    else:
        for d in decisions:
            d.confirmed = True

    # 2. per decision: select, advisories, judge, verify, walk-through
    findings: list[Finding] = []
    advisories: list[AdvisoryAnswer] = []
    # 1b. dependent architectures (ADR 0004): ask for, model and link them
    interaction_model, skipped = extract_model(document.name, sections, model, manifest)
    interaction_model.document_hash = document_hash(document)
    if skipped:
        typer.secho(f"  interactions: model error in {', '.join(skipped)}, skipped", fg="yellow")
    file_answers = answers_path(document)
    try:
        answers = load_answers(file_answers) if file_answers.exists() else []
    except ValueError as e:
        typer.secho(f"  {e}", fg="red")
        answers = []
    sources = merge_answers(
        find_candidates(interaction_model), answers, previous_answers(out / f"{document.stem}.record.json")
    )
    if interactive:
        sources = _ask_dependencies(sources)
    links = _load_dependencies(sources, interaction_model, model, manifest)
    typer.echo(
        f"  dependencies: {len(sources)} external part{'y' if len(sources) == 1 else 'ies'}, "
        f"{sum(1 for s in sources if s.answer == 'document')} document(s) supplied, {len(links)} link(s)"
    )

    for d in decisions:
        section = by_ref[d.section_ref]
        selected = ruleset.select(d, tier)
        advs = advisories_for(d, selected)
        if interactive and challenge:
            _ask_advisories(d, advs)
        try:
            kept, dropped = judge_decision(d, section, selected, model, manifest, rules_per_prompt)
        except ModelError as e:
            typer.secho(f"  {d.id}: model error, no findings ({e})", fg="yellow")
            kept, dropped = [], []
        if dropped:
            typer.echo(f"  {d.id}: dropped {len(dropped)} finding(s) whose quote was not in the text")
        if interactive:
            _walk_through(d, kept, ruleset.rules)
            if not challenge:
                _ask_advisories(d, advs)
        findings.extend(kept)
        advisories.extend(advs)
        typer.echo(f"  {d.id} {d.title}: {len(selected)} rules, {sum(1 for f in kept if f.verdict == 'fail')} failed")

    # 3. document-target rules against the outline
    all_doc_rules = ruleset.document_rules(tier)
    doc_rules = [r for r in all_doc_rules if not r.check]
    doc_advs = advisories_for(None, doc_rules)
    try:
        doc_kept, _ = judge_document(outline(sections), doc_rules, model, manifest)
    except ModelError as e:
        typer.secho(f"  document: model error ({e})", fg="yellow")
        doc_kept = []
    # Rules decided by the engine, not the model.
    for r in all_doc_rules:
        if r.check == CHECK_DEPENDENT_DOCUMENTS:
            doc_kept.extend(dependent_document_findings(r, sources))
    if interactive:
        _walk_through(None, doc_kept, ruleset.rules)
        _ask_advisories(None, doc_advs)
    findings.extend(doc_kept)
    advisories.extend(doc_advs)

    # 4. summaries and record
    tiers = load_tiers()
    targets = tiers.get("targets", {}) if isinstance(tiers, dict) else {}
    target = int(targets.get(str(tier), targets.get("default", 2)))
    levels = [level_summary(area, ruleset.rules, findings, target) for area in LEVEL_AREAS]
    record = Record(
        engine="agent-arb",
        engine_version=__version__,
        model=model.name,
        document=document.name,
        tier=tier,
        packs=[
            PackRef(name=p.name, layer=p.layer, version=p.version, content_hash=p.content_hash, rule_count=len(p.rules))
            for p in packs
        ],
        decisions=decisions,
        findings=findings,
        advisories=advisories,
        levels=[lv for lv in levels if lv.observed or lv.missing_rule_ids],
        compliance=compliance_rows(ruleset.rules, findings),
        service_levels=service_levels(text),
        document_hash=document_hash(document),
        document_version=document_version,
        actions=derive_actions(findings, ruleset.rules),
        conditions=dependency_conditions(sources),
        interaction_model=interaction_model,
        dependencies=sources,
        links=links,
    )
    for name, role in approvers or []:
        add_approver(record, name, role)
    if interactive:
        _ask_alignment(record)
    md, js = write_record(record, ruleset.rules, out, document.stem)
    typer.secho(f"record: {md}\n        {js}\nmanifest: {manifest.path}", fg="green")
    return record


def _ask_alignment(record: Record) -> None:
    """The last interactive step: the author states the outcome they are asking for and its conditions."""
    typer.echo(f"\nAlignment. {len(record.actions)} action item(s) will go on the first page.")
    for a in record.actions:
        owner = typer.prompt(f"  {a.id} [{a.severity}] {a.rule_id} {a.summary}\n  owner", default="").strip()
        a.owner = owner
    while True:
        c = typer.prompt("  condition of acceptance (blank to finish)", default="").strip()
        if not c:
            break
        record.conditions.append(c)
    record.statement = typer.prompt("  one-line statement for approvers", default="").strip()
    outcomes: dict[str, Outcome] = {
        "p": "pending",
        "a": "approved",
        "c": "approved-with-conditions",
        "n": "not-approved",
    }
    menu = "  outcome requested: [p]ending, [a]pproved, approved with [c]onditions, [n]ot approved"
    choice = typer.prompt(menu, default="p")
    record.outcome = outcomes.get(choice.strip().lower()[:1], "pending")
    while True:
        who = typer.prompt('  approver as "Name, Role" (blank to finish)', default="").strip()
        if not who:
            break
        try:
            add_approver(record, *_split_approver(who))
        except typer.BadParameter as e:
            typer.secho(f"  {e}", fg="yellow")


DEPENDENCY_MENU = (
    "path of its architecture or design document (.md, .pdf, .docx), "
    "or [s] no document exists, [n] not a dependency, [l] later"
)
DOCUMENT_SUFFIXES = {".md", ".markdown", ".txt", ".pdf", ".docx"}


def _ask_dependencies(sources: list[DependencySource]) -> list[DependencySource]:
    """Ask the author for the architecture document of every external party, then for any that were missed."""
    if sources:
        typer.echo("\nThis design appears to rely on systems it does not describe:")
        for i, s in enumerate(sources, start=1):
            where = f" {s.section_ref}" if s.section_ref else ""
            quote = f' "{s.quote[:100]}"' if s.quote else ""
            typer.echo(f"  {i}. {s.name}{where}{quote}")
        typer.echo(f"For each, give the {DEPENDENCY_MENU}.")
        for i, s in enumerate(sources, start=1):
            _ask_one_dependency(f"  {i}. {s.name}", s)
    typer.echo("\nAny other system or domain this design depends on, or that depends on it?")
    while True:
        name = typer.prompt("  name (blank to finish)", default="", show_default=False).strip()
        if not name:
            break
        s = DependencySource(name=name, added_by_author=True)
        _ask_one_dependency(f"  {name}: {DEPENDENCY_MENU}\n  ", s)
        sources.append(s)
    return sources


def _ask_one_dependency(label: str, s: DependencySource) -> None:
    default = {"document": s.path, "none": "s", "not-a-dependency": "n", "later": "l"}.get(s.answer, "l")
    for _ in range(3):
        raw = typer.prompt(label, default=default).strip()
        choice = raw.lower()
        if choice in {"s", "n", "l"}:
            s.answer = {"s": "none", "n": "not-a-dependency", "l": "later"}[choice]  # type: ignore[assignment]
            s.path = ""
            if choice == "s":
                s.owner = typer.prompt("     owner or team", default=s.owner).strip()
            return
        path = Path(raw).expanduser()
        if not path.is_file():
            typer.secho(f"     {path} is not a file", fg="yellow")
            continue
        if path.suffix.lower() not in DOCUMENT_SUFFIXES:
            typer.secho(f"     {path.suffix} is not a supported document type", fg="yellow")
            continue
        try:
            secs = split_sections(read_document(path))
        except Exception as e:  # noqa: BLE001
            typer.secho(f"     {path} could not be read: {e}", fg="yellow")
            continue
        title = document_title(secs, path.stem)
        question = f"     {path.name}: {title}, {len(secs)} sections. Is this the {s.name} design?"
        if typer.confirm(question, default=True):
            s.answer = "document"
            s.path = str(path.resolve())
            return
    typer.secho("     no usable answer; recorded as later", fg="yellow")
    s.answer = "later"
    s.path = ""


def _load_dependencies(
    sources: list[DependencySource], here: InteractionModel, model: Model, manifest: Manifest
) -> list[Link]:
    """Model every supplied document, one section per prompt, and link it to the reviewed design."""
    links: list[Link] = []
    for s in sources:
        if s.answer != "document":
            continue
        path = Path(s.path)
        try:
            secs = split_sections(read_document(path))
        except Exception as e:  # noqa: BLE001
            typer.secho(f"  {s.name}: {path} could not be read ({e}); recorded as unanswered", fg="yellow")
            s.answer = "unanswered"
            continue
        new_hash = document_hash(path)
        s.changed_since_last_review = bool(s.document_hash) and s.document_hash != new_hash
        if s.changed_since_last_review:
            typer.secho(f"  {s.name}: {path.name} has changed since the last review", fg="yellow")
        s.document_hash = new_hash
        s.document_title = document_title(secs, path.stem)
        there, skipped = extract_model(path.name, secs, model, manifest, document_label=path.name)
        there.document_hash = new_hash
        if skipped:
            typer.secho(f"  {s.name}: model error in {', '.join(skipped)}, skipped", fg="yellow")
        s.model = there
        found = link_models(s.name, here, there, s.quote)
        links.extend(found)
        typer.echo(f"  {s.name}: {path.name}, {len(secs)} sections, {len(found)} link(s)")
    return links


def _confirm_decisions(decisions: list[Decision]) -> list[Decision]:
    typer.echo("\nProposed decisions. For each: [k]eep, [e]dit title, [d]rop.")
    kept: list[Decision] = []
    for d in decisions:
        typer.echo(
            f"\n{d.id}. {d.title}\n   section {d.section_ref}, scope {d.scope}, tags {', '.join(d.tags) or 'none'}"
        )
        if d.evidence_quote:
            typer.echo(f'   "{d.evidence_quote[:160]}"')
        choice = typer.prompt("   keep/edit/drop", default="k").strip().lower()[:1]
        if choice == "d":
            continue
        if choice == "e":
            d.title = typer.prompt("   title", default=d.title)
            tags = typer.prompt("   tags (comma separated)", default=", ".join(d.tags))
            d.tags = [t.strip() for t in tags.split(",") if t.strip()]
        d.confirmed = True
        kept.append(d)
    for i, d in enumerate(kept, start=1):
        d.id = f"D{i}"
    return kept


def _walk_through(decision: Decision | None, findings: list[Finding], rules: dict[str, Rule]) -> None:
    fails = [f for f in findings if f.verdict in {"fail", "unclear"}]
    if not fails:
        return
    head = f"{decision.id} {decision.title}" if decision else "Document-level"
    typer.echo(f"\n{head}: {len(fails)} finding(s) to walk through. [a]ccept, [d]ispute, [r]evise, [w]aive, [s]kip")
    for f in fails:
        title = rules[f.rule_id].title if f.rule_id in rules else f.rule_id
        typer.echo(f"\n  {f.rule_id} [{f.severity}] {title}: {f.verdict}")
        typer.echo(f"  {f.explanation}")
        if f.quote:
            typer.echo(f'  quote: "{f.quote[:200]}"')
        choice = typer.prompt("  disposition", default="a").strip().lower()[:1]
        mapping = {"a": "accepted", "d": "disputed", "r": "revised", "w": "waived", "s": "open"}
        f.disposition = mapping.get(choice, "open")  # type: ignore[assignment]
        if f.disposition in {"disputed", "revised", "waived"}:
            f.rationale = typer.prompt("  rationale", default="")


def _ask_advisories(decision: Decision | None, advisories: list[AdvisoryAnswer]) -> None:
    if not advisories:
        return
    head = f"{decision.id} {decision.title}" if decision else "Document-level"
    typer.echo(f"\n{head}: {len(advisories)} question(s) from the board.")
    for a in advisories:
        a.answer = typer.prompt(f"  {a.question}\n  answer", default="").strip()


@rules_app.command("compile")
def rules_compile(
    seed: Path,
    out: Annotated[Path, typer.Option("--out", "-o")] = Path("company-pack.yaml"),
    name: Annotated[str | None, typer.Option("--name")] = None,
) -> None:
    """Compile a seed document (PDF, Markdown or YAML) into a draft pack. No model is used."""
    pack = compile_seed(seed, name or seed.stem)
    dump_pack(pack, out)
    drafts = sum(1 for r in pack.rules if r.status == Status.DRAFT)
    typer.echo(f"{len(pack.rules)} rules ({drafts} draft) written to {out}. Run `agent-arb rules approve {out}`.")


@rules_app.command("approve")
def rules_approve(pack_path: Path, reviewer: Annotated[str, typer.Option("--reviewer")] = "") -> None:
    """Walk through draft rules and approve, edit, reject or skip each."""
    from datetime import date

    pack = load_pack(pack_path)
    reviewer = reviewer or typer.prompt("reviewer name")
    for r in pack.rules:
        if r.status != Status.DRAFT:
            continue
        typer.echo(
            f"\n{r.id} [{r.severity}] {r.title}\n  {r.requirement}\n  tags: {', '.join(r.tags)}  source: {r.source.name} {r.source.locator}"  # noqa: E501
        )
        choice = typer.prompt("  [a]pprove, [e]dit, [r]eject, [s]kip", default="a").strip().lower()[:1]
        if choice == "s":
            continue
        if choice == "r":
            r.status = Status.REJECTED
        else:
            if choice == "e":
                r.title = typer.prompt("  title", default=r.title)
                r.requirement = typer.prompt("  requirement", default=r.requirement)
                r.severity = typer.prompt("  severity", default=r.severity)  # type: ignore[assignment]
                tags = typer.prompt("  tags", default=", ".join(r.tags))
                r.tags = [t.strip() for t in tags.split(",") if t.strip()]
            r.status = Status.APPROVED
        r.reviewed_by = reviewer
        r.reviewed_on = date.today().isoformat()
    pack.version = pack.version.replace("-draft", "")
    dump_pack(pack, pack_path)
    approved = sum(1 for r in pack.rules if r.status == Status.APPROVED)
    typer.echo(
        f"{approved} approved, {sum(1 for r in pack.rules if r.status == Status.DRAFT)} still draft, written to {pack_path}"  # noqa: E501
    )


@rules_app.command("list")
def rules_list(
    seeds: Annotated[list[Path], typer.Option("--seeds", "-s")] = None,
    no_builtin: Annotated[bool, typer.Option("--no-builtin")] = False,
) -> None:
    """List approved rules after precedence, and report overridden base rules."""
    if seeds is None:
        seeds = []
    rs = RuleSet(_load_all_packs(seeds, None, no_builtin))
    for r in rs.rules.values():
        typer.echo(f"{r.id:<16} {r.severity:<8} {r.scope:<14} {r.target:<9} {r.type:<8} {r.title}")
    typer.echo(f"\n{len(rs.rules)} rules")
    for base, over, mode in rs.shadowed:
        typer.echo(f"  {over} {mode} {base}")


@rules_app.command("coverage")
def rules_coverage(seeds: Annotated[list[Path], typer.Option("--seeds", "-s")] = None) -> None:
    """Rules per tag and scope. Thin cells are the gap list."""
    if seeds is None:
        seeds = []
    rs = RuleSet(_load_all_packs(seeds, None, False))
    grid = rs.coverage()
    scopes = ["architecture", "design", "implementation", "practice"]
    typer.echo(f"{'tag':<18}" + "".join(f"{s:>16}" for s in scopes))
    for tag in sorted(grid):
        typer.echo(f"{tag:<18}" + "".join(f"{grid[tag].get(s, 0):>16}" for s in scopes))


@rules_app.command("select")
def rules_select(
    decision_json: Path, tier: int = 2, seeds: Annotated[list[Path], typer.Option("--seeds", "-s")] = None
) -> None:
    """Show which rules a decision (as JSON) would pull in. For debugging packs."""
    if seeds is None:
        seeds = []
    d = Decision.model_validate(json.loads(decision_json.read_text(encoding="utf-8")))
    rs = RuleSet(_load_all_packs(seeds, None, False))
    for r in rs.select(d, tier):
        typer.echo(f"{r.id:<16} {r.type:<8} {r.title}")


@rules_app.command("validate")
def rules_validate(path: Path) -> None:
    """Validate a pack file or folder against the schema."""
    paths = sorted(path.rglob("*.yaml")) if path.is_dir() else [path]
    bad = 0
    for p in paths:
        if p.name in {"canon.yaml", "tiers.yaml"}:
            continue
        try:
            pack = load_pack(p)
            ids = [r.id for r in pack.rules]
            dupes = {i for i in ids if ids.count(i) > 1}
            if dupes:
                raise ValueError(f"duplicate ids {sorted(dupes)}")
            for r in pack.rules:
                if r.type == RuleType.CHECK and not r.requirement:
                    raise ValueError(f"{r.id}: check rule without requirement")
                if r.type == RuleType.ADVISORY and not r.question:
                    raise ValueError(f"{r.id}: advisory rule without question")
                if r.check and r.check not in CHECKS:
                    raise ValueError(f"{r.id}: unknown check {r.check!r}; known: {sorted(CHECKS)}")
            typer.echo(f"ok   {p} ({len(pack.rules)} rules)")
        except Exception as e:  # noqa: BLE001
            bad += 1
            typer.secho(f"FAIL {p}: {e}", fg="red")
    if bad:
        raise typer.Exit(1)


if __name__ == "__main__":
    app()
