"""The skill's standard-library scripts must agree with the engine."""

import json
import subprocess
import sys
from pathlib import Path

from agent_arb.models import Decision, Scope
from agent_arb.rules import RuleSet, load_builtin_packs

ROOT = Path(__file__).resolve().parents[1]
SKILL = ROOT / "skills" / "agent-arb"


def _sync() -> None:
    subprocess.run([sys.executable, str(ROOT / "scripts" / "sync_packs.py")], check=True, capture_output=True)


def test_select_rules_script_matches_engine(tmp_path: Path) -> None:
    _sync()
    d = Decision(
        id="D1",
        title="t",
        section_ref="S1",
        scope=Scope.ARCHITECTURE,
        tags=["auth", "metrics", "backup"],
        data_classes=["cardholder-data"],
    )
    dj = tmp_path / "d.json"
    dj.write_text(d.model_dump_json())
    out = subprocess.run(
        [sys.executable, str(SKILL / "scripts" / "select_rules.py"), "--decision", str(dj), "--tier", "1"],
        check=True,
        capture_output=True,
        text=True,
    ).stdout
    script_ids = {r["id"] for r in json.loads(out)["rules"]}
    engine_ids = {r.id for r in RuleSet(load_builtin_packs()).select(d, tier=1)}
    assert script_ids == engine_ids


def test_verify_quotes_script(tmp_path: Path) -> None:
    section = tmp_path / "s.txt"
    section.write_text("The cluster runs in two availability zones with synchronous replication.")
    findings = tmp_path / "f.json"
    findings.write_text(
        json.dumps(
            {
                "findings": [
                    {"rule_id": "A", "verdict": "fail", "quote": "runs in two availability zones"},
                    {"rule_id": "B", "verdict": "pass", "quote": "runs in three zones"},
                    {"rule_id": "B2", "verdict": "fail", "quote": "runs in three zones"},
                    {
                        "rule_id": "C",
                        "verdict": "pass",
                        "quote": "the cluster is in two availability zones using synchronous replication",
                    },
                ]
            }
        )
    )
    out = json.loads(
        subprocess.run(
            [
                sys.executable,
                str(SKILL / "scripts" / "verify_quotes.py"),
                "--findings",
                str(findings),
                "--section-text",
                str(section),
            ],
            check=True,
            capture_output=True,
            text=True,
        ).stdout
    )
    assert [f["rule_id"] for f in out["kept"]] == ["A", "B2", "C"]
    assert [f["rule_id"] for f in out["dropped"]] == ["B"]
    assert out["kept"][1]["quote"] == "" and not out["kept"][1]["verified"]
    assert out["kept"][2]["quote"].startswith("The cluster runs")


def test_split_sections_script_matches_engine() -> None:
    from agent_arb.ingest import read_document, split_sections

    doc = ROOT / "examples" / "orders-service-design.md"
    out = json.loads(
        subprocess.run(
            [sys.executable, str(SKILL / "scripts" / "split_sections.py"), str(doc)],
            check=True,
            capture_output=True,
            text=True,
        ).stdout
    )
    engine = split_sections(read_document(doc))
    assert [(s["ref"], s["heading"], s["start_line"], s["end_line"]) for s in out] == [
        (s.ref, s.heading, s.start_line, s.end_line) for s in engine
    ]


def test_dependencies_script_matches_engine(tmp_path: Path) -> None:
    from agent_arb.dependencies import dependent_document_findings, find_candidates, link_models, pattern_identifiers
    from agent_arb.models import (
        Component,
        DataUse,
        DependencySource,
        Identifier,
        Interaction,
        InteractionModel,
        Section,
    )

    script = SKILL / "scripts" / "dependencies.py"

    def run(*args: str) -> dict:
        out = subprocess.run([sys.executable, str(script), *args], check=True, capture_output=True, text=True)
        return json.loads(out.stdout)

    text = "## Interfaces\nPublished to `payment.settled` for orders.internal, see https://pay.example/docs."
    (tmp_path / "s.txt").write_text(text)
    section = Section(ref="S3", heading="Interfaces", level=2, start_line=1, end_line=2, text=text)
    assert run("identifiers", "--section-text", str(tmp_path / "s.txt"), "--ref", "S3")["identifiers"] == [
        i.model_dump() for i in pattern_identifiers(section)
    ]

    here = InteractionModel(
        document="orders.md",
        title="Orders Service",
        components=[
            Component(name="orders service", described_here=True, quote="a"),
            Component(name="payment gateway", section_ref="S2", quote="b"),
            Component(name="platform team", kind="team", quote="c"),
        ],
        interactions=[Interaction(source="orders", target="Inventory", mechanism="call", section_ref="S4", quote="d")],
        identifiers=[Identifier(value="payment.settled", section_ref="S4", quote="e")],
        data=[DataUse(entity="payment statuses", owned=False, section_ref="S4", quote="f")],
    )
    there = InteractionModel(
        document="pay.md",
        title="Payment Gateway",
        identifiers=[Identifier(value="`payment.settled`", section_ref="S3", quote="g")],
        data=[DataUse(entity="payment status", owned=True, section_ref="S2", quote="h")],
    )
    (tmp_path / "here.json").write_text(here.model_dump_json())
    (tmp_path / "there.json").write_text(there.model_dump_json())
    engine_candidates = [
        {"name": c.name, "section_ref": c.section_ref, "quote": c.quote, "answer": c.answer}
        for c in find_candidates(here)
    ]
    assert run("candidates", "--model", str(tmp_path / "here.json"))["candidates"] == engine_candidates
    got = run("links", "--name", "payment gateway", "--here", str(tmp_path / "here.json"),
              "--there", str(tmp_path / "there.json"), "--quote", "b")["links"]  # fmt: skip
    assert got == [lk.model_dump() for lk in link_models("payment gateway", here, there, "b")]

    rule = RuleSet(load_builtin_packs()).rules["PRC-DEP-001"]
    sources = [
        DependencySource(name="a", answer="later", quote="x"),
        DependencySource(name="b", answer="none", owner="B team", added_by_author=True),
    ]
    (tmp_path / "deps.json").write_text(json.dumps({"dependencies": [s.model_dump() for s in sources]}))
    script_findings = run("check", "--dependencies", str(tmp_path / "deps.json"))["findings"]
    engine = [
        {k: v for k, v in f.model_dump().items() if k not in {"disposition", "rationale"}}
        for f in dependent_document_findings(rule, sources)
    ]
    assert script_findings == engine
