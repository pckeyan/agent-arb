"""Data models shared by the CLI, the skill and the evals.

The JSON schemas under ``spec/`` are generated from these classes by
``scripts/export_spec.py``; the skill reads those schemas, so a change here
is a change to the contract between the two engines.
"""

from __future__ import annotations

from datetime import UTC, datetime
from enum import StrEnum
from typing import Literal

from pydantic import BaseModel, Field


class Severity(StrEnum):
    INFO = "info"
    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"
    CRITICAL = "critical"


class Scope(StrEnum):
    ARCHITECTURE = "architecture"
    DESIGN = "design"
    IMPLEMENTATION = "implementation"
    PRACTICE = "practice"


class Target(StrEnum):
    DECISION = "decision"
    DOCUMENT = "document"


class RuleType(StrEnum):
    CHECK = "check"
    ADVISORY = "advisory"


class Layer(StrEnum):
    BASE = "base"
    COMPANY = "company"
    PROJECT = "project"


class Status(StrEnum):
    DRAFT = "draft"
    APPROVED = "approved"
    REJECTED = "rejected"


DATA_CLASSES = ("cardholder-data", "personal-data", "health-data", "credentials", "financial-data")


class Source(BaseModel):
    """Where a rule came from. Every rule has one; the attribution file is built from these."""

    kind: Literal["public-domain", "cc-by", "mit", "author-principle", "reference", "company"]
    name: str
    locator: str = ""
    url: str = ""
    licence: str = ""
    text_reused: Literal["none", "adapted"] = "none"


class AppliesWhen(BaseModel):
    """Conditions that must hold for a rule to be selected. Empty means always."""

    data_classes: list[str] = Field(default_factory=list)
    tags_any: list[str] = Field(default_factory=list)
    min_tier: int | None = None


class Override(BaseModel):
    """How a company or project rule changes a base rule."""

    mode: Literal["supersedes", "tightens", "waives"]
    rule: str
    reason: str = ""


class Rule(BaseModel):
    id: str
    title: str
    scope: Scope = Scope.ARCHITECTURE
    target: Target = Target.DECISION
    type: RuleType = RuleType.CHECK
    severity: Severity = Severity.MEDIUM
    tags: list[str] = Field(default_factory=list)
    requirement: str = ""
    question: str = ""
    evidence_hints: list[str] = Field(default_factory=list)
    expects: list[str] = Field(default_factory=list)
    applies_when: AppliesWhen = Field(default_factory=AppliesWhen)
    level: int | None = None
    check: str = ""
    """A built-in engine check that decides this rule instead of the model, for example dependent-documents."""
    compliance_refs: list[str] = Field(default_factory=list)
    source: Source
    status: Status = Status.APPROVED
    overrides: Override | None = None
    reviewed_by: str = ""
    reviewed_on: str = ""


class Pack(BaseModel):
    name: str
    layer: Layer
    version: str = "0.0.0"
    description: str = ""
    rules: list[Rule] = Field(default_factory=list)
    content_hash: str = ""


class Option(BaseModel):
    name: str
    tradeoff: str = ""


class Section(BaseModel):
    ref: str
    heading: str
    level: int
    start_line: int
    end_line: int
    text: str


class Decision(BaseModel):
    id: str
    title: str
    section_ref: str
    scope: Scope = Scope.ARCHITECTURE
    context: str = ""
    options: list[Option] = Field(default_factory=list)
    chosen: str = ""
    implications: str = ""
    evidence_quote: str = ""
    tags: list[str] = Field(default_factory=list)
    data_classes: list[str] = Field(default_factory=list)
    confirmed: bool = False


class Finding(BaseModel):
    rule_id: str
    decision_id: str | None
    verdict: Literal["pass", "fail", "unclear", "n/a"]
    """n/a: the rule concerns a mechanism this decision does not involve, as judged from the text."""
    severity: Severity
    quote: str = ""
    explanation: str = ""
    verified: bool = False
    dependency: str | None = None
    """The dependent system this finding is about, when it is about one."""
    disposition: Literal["open", "accepted", "disputed", "revised", "waived"] = "open"
    rationale: str = ""


class AdvisoryAnswer(BaseModel):
    rule_id: str
    decision_id: str | None
    question: str
    answer: str = ""


class ManifestEntry(BaseModel):
    step: str
    document: str = ""
    """Empty for the reviewed document; the file name of a dependent document otherwise."""
    decision_id: str | None = None
    sections: list[str] = Field(default_factory=list)
    rule_ids: list[str] = Field(default_factory=list)
    prompt_chars: int = 0
    model: str = ""
    at: str = Field(default_factory=lambda: datetime.now(UTC).isoformat())


class PackRef(BaseModel):
    name: str
    layer: Layer
    version: str
    content_hash: str
    rule_count: int


class LevelSummary(BaseModel):
    area: str
    observed: int
    target: int
    missing_rule_ids: list[str] = Field(default_factory=list)


class ComplianceRow(BaseModel):
    framework: str
    reference: str
    rule_id: str
    decision_id: str | None
    verdict: str
    disposition: str


Outcome = Literal["pending", "approved", "approved-with-conditions", "not-approved"]
ApprovalDecision = Literal["pending", "approved", "approved-with-conditions", "rejected"]


class Approval(BaseModel):
    """One stakeholder's acceptance. The date is the acceptance; a pending row has none."""

    name: str
    role: str
    decision: ApprovalDecision = "pending"
    date: str = ""
    note: str = ""


class Action(BaseModel):
    """Something the document owner must do before or after acceptance, derived from a failed finding."""

    id: str = ""
    rule_id: str
    decision_id: str | None
    severity: Severity
    summary: str
    owner: str = ""
    status: Literal["open", "disputed", "done"] = "open"


class Component(BaseModel):
    """A service, store, queue, topic or external system a document mentions."""

    name: str
    kind: Literal["service", "store", "queue", "topic", "external", "team", "other"] = "other"
    described_here: bool = False
    """True when this document designs or runs the component; False when it belongs to someone else."""
    section_ref: str = ""
    quote: str = ""


class Interaction(BaseModel):
    source: str
    target: str
    mechanism: str = ""
    """call, publish, consume, read or write."""
    identifier: str = ""
    section_ref: str = ""
    quote: str = ""


class DataUse(BaseModel):
    entity: str
    owned: bool = False
    """True when this document's system is the system of record for the entity."""
    section_ref: str = ""
    quote: str = ""


class Identifier(BaseModel):
    """A concrete name two documents can share: a topic, table, endpoint, event or host."""

    value: str
    section_ref: str = ""
    quote: str = ""


class InteractionModel(BaseModel):
    """What one document says about the parts of a system and how they interact. Every item carries a quote."""

    document: str
    title: str = ""
    document_hash: str = ""
    components: list[Component] = Field(default_factory=list)
    interactions: list[Interaction] = Field(default_factory=list)
    data: list[DataUse] = Field(default_factory=list)
    identifiers: list[Identifier] = Field(default_factory=list)


DependencyAnswer = Literal["document", "none", "not-a-dependency", "later", "unanswered"]
LinkBasis = Literal["stated", "shared-identifier", "shared-data", "inferred", "confirmed"]


class Link(BaseModel):
    """Evidence that the reviewed design and a dependent design touch. The basis says how it was found."""

    dependency: str
    basis: LinkBasis
    here: str
    there: str
    here_section: str = ""
    here_quote: str = ""
    there_section: str = ""
    there_quote: str = ""


class DependencySource(BaseModel):
    """One external party and what the author said about its architecture document."""

    name: str
    answer: DependencyAnswer = "unanswered"
    path: str = ""
    document_title: str = ""
    document_hash: str = ""
    owner: str = ""
    section_ref: str = ""
    quote: str = ""
    added_by_author: bool = False
    changed_since_last_review: bool = False
    model: InteractionModel | None = None


class Record(BaseModel):
    engine: str
    engine_version: str
    model: str
    document: str
    tier: int
    created_at: str = Field(default_factory=lambda: datetime.now(UTC).isoformat())
    packs: list[PackRef] = Field(default_factory=list)
    decisions: list[Decision] = Field(default_factory=list)
    findings: list[Finding] = Field(default_factory=list)
    advisories: list[AdvisoryAnswer] = Field(default_factory=list)
    levels: list[LevelSummary] = Field(default_factory=list)
    compliance: list[ComplianceRow] = Field(default_factory=list)
    service_levels: list[str] = Field(default_factory=list)
    # Alignment: the page stakeholders accept.
    document_hash: str = ""
    document_version: str = ""
    outcome: Outcome = "pending"
    statement: str = ""
    conditions: list[str] = Field(default_factory=list)
    actions: list[Action] = Field(default_factory=list)
    approvals: list[Approval] = Field(default_factory=list)
    # Dependent architectures (ADR 0004).
    interaction_model: InteractionModel | None = None
    dependencies: list[DependencySource] = Field(default_factory=list)
    links: list[Link] = Field(default_factory=list)
