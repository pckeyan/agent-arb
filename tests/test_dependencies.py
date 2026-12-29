"""Dependent architectures (ADR 0004): candidates, answers, links and the PRC-DEP-001 check."""

import json
import shutil
from pathlib import Path

import pytest

from agent_arb import cli
from agent_arb.cli import run_review
from agent_arb.dependencies import (
    dependent_document_findings,
    find_candidates,
    link_models,
    load_answers,
    merge_answers,
    name_key,
    names_match,
    pattern_identifiers,
)
from agent_arb.llm import FakeModel
from agent_arb.models import (
    Component,
    DataUse,
    DependencySource,
    Identifier,
    Interaction,
    InteractionModel,
    Section,
)
from agent_arb.rules import RuleSet, load_builtin_packs

ROOT = Path(__file__).resolve().parents[1]
PAYMENTS = ROOT / "examples" / "payment-gateway-design.md"


def _rule():
    return RuleSet(load_builtin_packs()).rules["PRC-DEP-001"]


def test_names_ignore_generic_words_and_plurals() -> None:
    assert name_key("the Payments API") == frozenset({"payment"})
    assert names_match("payment gateway", "Payment Gateway: design document")
    assert names_match("inventory service", "Inventory")
    assert not names_match("inventory service", "payment gateway")
    assert not names_match("the service", "the platform")  # nothing distinguishing on either side


def test_pattern_identifiers_find_topics_and_trust_domains() -> None:
    text = "## Interfaces\nPublished to the `payment.settled` topic, e.g. for orders.internal workloads."
    section = Section(ref="S1", heading="I", level=2, start_line=1, end_line=2, text=text)
    found = {i.value for i in pattern_identifiers(section)}
    assert found == {"payment.settled", "orders.internal"}


def test_candidates_skip_own_components_and_teams() -> None:
    im = InteractionModel(
        document="orders-service-design.md",
        title="Orders Service: design document",
        components=[
            Component(name="orders service", kind="service", described_here=True, quote="q1"),
            Component(name="payment gateway", kind="service", described_here=True, quote="q2", section_ref="S2"),
            Component(name="platform team", kind="team", quote="q3"),
            Component(name="orders database", kind="store", described_here=True, quote="q6"),
        ],
        interactions=[
            Interaction(source="orders service", target="inventory", mechanism="call", quote="q4", section_ref="S3"),
            Interaction(source="orders", target="the Payment Gateway", mechanism="call", quote="q5"),
        ],
    )
    names = [c.name for c in find_candidates(im)]
    # A service the model calls "described here" is still asked about unless it is named like the document.
    assert names == ["payment gateway", "inventory"]


def test_answers_file_and_previous_review_are_merged(tmp_path: Path) -> None:
    (tmp_path / "pay.md").write_text("# Pay\n")
    answers = tmp_path / "d.dependencies.yaml"
    answers.write_text(
        "dependencies:\n"
        "  - {name: Payment Gateway, document: pay.md}\n"
        "  - {name: CRM, answer: none, owner: CRM team}\n"
    )
    loaded = load_answers(answers)
    assert loaded[0].answer == "document" and loaded[0].path == str((tmp_path / "pay.md").resolve())
    candidates = [DependencySource(name="payment gateway", quote="q"), DependencySource(name="inventory service")]
    previous = [DependencySource(name="inventory", answer="later")]
    merged = merge_answers(candidates, loaded, previous)
    by = {m.name: m for m in merged}
    assert by["payment gateway"].answer == "document" and by["payment gateway"].quote == "q"
    assert by["inventory service"].answer == "later"
    assert by["CRM"].added_by_author and by["CRM"].owner == "CRM team"


def test_answers_file_rejects_unknown_answers(tmp_path: Path) -> None:
    bad = tmp_path / "d.dependencies.yaml"
    bad.write_text("dependencies:\n  - {name: X, answer: maybe}\n")
    with pytest.raises(ValueError):
        load_answers(bad)


def test_links_carry_their_basis() -> None:
    here = InteractionModel(
        document="orders.md",
        identifiers=[Identifier(value="payment.settled", section_ref="S4", quote="We consume payment.settled.")],
        data=[DataUse(entity="payment status", owned=False, section_ref="S4", quote="We show payment status.")],
    )
    there = InteractionModel(
        document="pay.md",
        title="Payment Gateway",
        identifiers=[Identifier(value="`payment.settled`", section_ref="S3", quote="Published to payment.settled.")],
        data=[DataUse(entity="Payment statuses", owned=True, section_ref="S2", quote="We own payment status.")],
    )
    links = link_models("payment gateway", here, there, "calls the payment gateway")
    assert [lk.basis for lk in links] == ["stated", "shared-identifier", "shared-data"]
    assert links[2].here == "payment status (used here)" and links[2].there_quote == "We own payment status."


def test_prc_dep_001_verdicts() -> None:
    rule = _rule()
    assert rule.check == "dependent-documents"
    assert [f.verdict for f in dependent_document_findings(rule, [])] == ["n/a"]
    sources = [
        DependencySource(name="a", answer="document", quote="uses a"),
        DependencySource(name="b", answer="later", quote="calls b"),
        DependencySource(name="c", answer="none", owner="C team", quote="reads c"),
        DependencySource(name="d", answer="not-a-dependency"),
    ]
    got = {f.dependency: f.verdict for f in dependent_document_findings(rule, sources)}
    assert got == {"b": "fail", "c": "unclear"}
    ok = dependent_document_findings(rule, [sources[0], sources[3]])
    assert [f.verdict for f in ok] == ["pass"] and ok[0].verified


def _orders_with_answers(tmp_path: Path, example_doc: Path) -> Path:
    doc = tmp_path / "orders-service-design.md"
    shutil.copy(example_doc, doc)
    shutil.copy(PAYMENTS, tmp_path / "payment-gateway-design.md")
    (tmp_path / "orders-service-design.dependencies.yaml").write_text(
        "dependencies:\n"
        "  - {name: payment gateway, document: payment-gateway-design.md}\n"
        "  - {name: inventory service, answer: later}\n"
        "  - {name: fulfilment queue, answer: not-a-dependency}\n"
        "  - {name: fulfilment topic, answer: none, owner: Fulfilment team}\n"
    )
    return doc


def test_review_links_a_supplied_dependency(example_doc: Path, fake_model: FakeModel, tmp_path: Path) -> None:
    doc = _orders_with_answers(tmp_path, example_doc)
    out = tmp_path / "out"
    record = run_review(doc, load_builtin_packs(), fake_model, out, tier=1, interactive=False, challenge=False)

    by = {s.name: s for s in record.dependencies}
    pay = by["payment gateway"]
    assert pay.answer == "document" and pay.document_title == "Payment Gateway: design document"
    assert pay.model is not None and pay.quote, "the candidate keeps the sentence it was found in"
    bases = {lk.basis for lk in record.links if lk.dependency == "payment gateway"}
    assert bases == {"stated", "shared-identifier"}  # the trust domain orders.internal is in both documents

    dep = {f.dependency: f.verdict for f in record.findings if f.rule_id == "PRC-DEP-001"}
    assert dep == {"inventory service": "fail", "fulfilment topic": "unclear"}
    assert any(a.rule_id == "PRC-DEP-001" and "inventory service" in a.summary for a in record.actions)
    assert record.conditions == [
        "Supply the architecture or design document for inventory service, and review this design's links to it."
    ]

    manifest = [json.loads(x) for x in (out / "orders-service-design.manifest.jsonl").read_text().splitlines()]
    dep_steps = [m for m in manifest if m["document"] == "payment-gateway-design.md"]
    assert dep_steps and all(m["step"] == "interactions" and len(m["sections"]) == 1 for m in dep_steps)

    md = (out / "orders-service-design.record.md").read_text()
    assert "### Dependent architectures" in md
    assert "| payment gateway | document supplied |" in md and "| inventory service | deferred |" in md

    # A second review remembers the answers and notices the dependency's document changed.
    (doc.parent / "orders-service-design.dependencies.yaml").unlink()
    with (tmp_path / "payment-gateway-design.md").open("a") as f:
        f.write("\nA new paragraph.\n")
    again = run_review(doc, load_builtin_packs(), fake_model, out, tier=1, interactive=False, challenge=False)
    pay2 = {s.name: s for s in again.dependencies}["payment gateway"]
    assert pay2.answer == "document" and pay2.changed_since_last_review


def test_interactive_questions(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    shutil.copy(PAYMENTS, tmp_path / "pay.md")
    replies = iter([str(tmp_path / "nope.md"), str(tmp_path / "pay.md"), "s", "CRM team", "Fraud", "l", ""])
    monkeypatch.setattr(cli.typer, "prompt", lambda *a, **k: next(replies))
    monkeypatch.setattr(cli.typer, "confirm", lambda *a, **k: True)
    sources = cli._ask_dependencies(
        [DependencySource(name="payment gateway", quote="q"), DependencySource(name="customer service")]
    )
    by = {s.name: s for s in sources}
    assert by["payment gateway"].answer == "document" and by["payment gateway"].path.endswith("pay.md")
    assert by["customer service"].answer == "none" and by["customer service"].owner == "CRM team"
    assert by["Fraud"].answer == "later" and by["Fraud"].added_by_author
