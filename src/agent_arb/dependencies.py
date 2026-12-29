"""Dependent architectures (ADR 0004): model each document's parts, find what it relies on, link documents.

The model lists what one section says, with quotes, and nothing more. Candidate detection,
answer handling, linking between documents and the PRC-DEP-001 check are plain code, so the
same inputs always give the same links and findings.
"""

from __future__ import annotations

import json
import re
from importlib import resources
from pathlib import Path

import yaml

from .llm import Model, ModelError
from .manifest import Manifest
from .models import (
    Component,
    DataUse,
    DependencySource,
    Finding,
    Identifier,
    Interaction,
    InteractionModel,
    Link,
    ManifestEntry,
    Rule,
    Section,
)
from .verify import resolve_quote

CHECK_DEPENDENT_DOCUMENTS = "dependent-documents"
CHECKS = {CHECK_DEPENDENT_DOCUMENTS}
ANSWERS = {"document", "none", "not-a-dependency", "later", "unanswered"}
KINDS = {"service", "store", "queue", "topic", "external", "team", "other"}
MECHANISMS = {"call", "publish", "consume", "read", "write"}
OWNABLE_BY_JUDGEMENT = {"store", "queue", "topic", "other"}

# Words that do not tell two systems apart, so they are ignored when matching names.
_GENERIC = {
    "the", "a", "an", "of", "for", "and", "our", "their", "its",
    "service", "services", "api", "apis", "system", "systems", "platform", "svc", "app", "application",
    "team", "architecture", "design", "document", "overview", "spec", "specification", "v1", "v2", "v3",
}  # fmt: skip
_TOKEN = re.compile(r"[a-z0-9]+")
_SENTENCE = re.compile(r"(?<=[.!?])\s+|\n+")
_BACKTICK = re.compile(r"`([^`\n]{3,80})`")
_DOTTED = re.compile(r"\b[a-z][a-z0-9_-]*(?:\.[a-z][a-z0-9_-]*)+\b")
_URL = re.compile(r"https?://[^\s)>\]`]+")
_NOT_IDENTIFIERS = {"e.g", "i.e", "etc"}


# Names ------------------------------------------------------------------------------------------


def name_key(name: str) -> frozenset[str]:
    """The distinguishing words of a name, singular, so "the Payments API" and "payment" match."""
    return frozenset(_singular(w) for w in _TOKEN.findall(name.lower()) if w not in _GENERIC)


def _singular(w: str) -> str:
    if len(w) <= 3:
        return w
    if w.endswith("ies"):
        return w[:-3] + "y"
    if w.endswith(("sses", "shes", "ches", "xes", "uses")):
        return w[:-2]
    if w.endswith("s") and not w.endswith(("ss", "us", "is")):
        return w[:-1]
    return w


def names_match(a: str, b: str) -> bool:
    """True when one name's distinguishing words are all in the other's."""
    ka, kb = name_key(a), name_key(b)
    if not ka or not kb:
        return False
    return ka <= kb or kb <= ka


def identifier_key(value: str) -> str:
    return value.strip().strip("`'\".,;:()").lower()


# Extraction -------------------------------------------------------------------------------------


def _prompt() -> str:
    return (resources.files("agent_arb") / "prompts" / "interactions.md").read_text(encoding="utf-8")


def _sentence_with(value: str, text: str) -> str:
    for s in _SENTENCE.split(text):
        if value in s:
            return s.strip()
    return ""


def pattern_identifiers(section: Section) -> list[Identifier]:
    """Identifiers found without the model: code spans, dotted names such as payment.settled, and URLs."""
    found: list[str] = []
    for m in _BACKTICK.finditer(section.text):
        found.append(m.group(1).strip())
    for rx in (_URL, _DOTTED):
        for m in rx.finditer(section.text):
            found.append(m.group(0).rstrip("."))
    out: list[Identifier] = []
    seen: set[str] = set()
    for v in found:
        k = identifier_key(v)
        if len(k) < 5 or k in _NOT_IDENTIFIERS or k in seen:
            continue
        seen.add(k)
        out.append(Identifier(value=v, section_ref=section.ref, quote=_sentence_with(v, section.text)))
    return out


def _grounded(raw: dict, section: Section) -> str | None:
    quote, _ = resolve_quote(str(raw.get("quote", "")), section.text)
    return quote


def extract_section(
    section: Section, model: Model, manifest: Manifest, document_label: str = ""
) -> tuple[list[Component], list[Interaction], list[DataUse], list[Identifier]]:
    """One section, one prompt. Anything whose quote is not in the section is dropped."""
    system = _prompt()
    user = f"SECTION {section.ref}: {section.heading}\n\n{section.text}"
    manifest.add(
        ManifestEntry(
            step="interactions",
            document=document_label,
            sections=[section.ref],
            prompt_chars=len(system) + len(user),
            model=model.name,
        )
    )
    reply = model.complete_json(system, user)
    components: list[Component] = []
    for raw in reply.get("components", []) or []:
        if not isinstance(raw, dict) or not str(raw.get("name", "")).strip():
            continue
        quote = _grounded(raw, section)
        if quote is None:
            continue
        kind = str(raw.get("kind", "other")).lower()
        components.append(
            Component(
                name=str(raw["name"]).strip(),
                kind=kind if kind in KINDS else "other",  # type: ignore[arg-type]
                described_here=bool(raw.get("described_here", False)),
                section_ref=section.ref,
                quote=quote,
            )
        )
    interactions: list[Interaction] = []
    identifiers = pattern_identifiers(section)
    known = {identifier_key(i.value) for i in identifiers}
    for raw in reply.get("interactions", []) or []:
        if not isinstance(raw, dict) or not raw.get("source") or not raw.get("target"):
            continue
        quote = _grounded(raw, section)
        if quote is None:
            continue
        mech = str(raw.get("mechanism", "")).lower()
        ident = str(raw.get("identifier", "")).strip()
        if ident and ident.lower() not in section.text.lower():
            ident = ""  # an identifier the text does not contain is not evidence
        interactions.append(
            Interaction(
                source=str(raw["source"]).strip(),
                target=str(raw["target"]).strip(),
                mechanism=mech if mech in MECHANISMS else "",
                identifier=ident,
                section_ref=section.ref,
                quote=quote,
            )
        )
        if ident and identifier_key(ident) not in known:
            known.add(identifier_key(ident))
            identifiers.append(Identifier(value=ident, section_ref=section.ref, quote=quote))
    data: list[DataUse] = []
    for raw in reply.get("data", []) or []:
        if not isinstance(raw, dict) or not str(raw.get("entity", "")).strip():
            continue
        quote = _grounded(raw, section)
        if quote is None:
            continue
        data.append(
            DataUse(
                entity=str(raw["entity"]).strip(),
                owned=bool(raw.get("owned", False)),
                section_ref=section.ref,
                quote=quote,
            )
        )
    return components, interactions, data, identifiers


def document_title(sections: list[Section], fallback: str) -> str:
    for s in sections:
        if s.level == 1:
            return s.heading
    return fallback


def extract_model(
    document: str, sections: list[Section], model: Model, manifest: Manifest, document_label: str = ""
) -> tuple[InteractionModel, list[str]]:
    """The interaction model of a whole document, and the section refs skipped for a model error."""
    im = InteractionModel(document=document, title=document_title(sections, Path(document).stem))
    skipped: list[str] = []
    seen_ids: set[str] = set()
    for s in sections:
        try:
            comps, inters, data, idents = extract_section(s, model, manifest, document_label)
        except ModelError:
            skipped.append(s.ref)
            idents = pattern_identifiers(s)
            comps, inters, data = [], [], []
        im.components.extend(comps)
        im.interactions.extend(inters)
        im.data.extend(data)
        for i in idents:
            if identifier_key(i.value) not in seen_ids:
                seen_ids.add(identifier_key(i.value))
                im.identifiers.append(i)
    return im, skipped


# Candidates and answers -------------------------------------------------------------------------


def find_candidates(im: InteractionModel) -> list[DependencySource]:
    """External parties: components the document does not design, and interaction ends it does not own.

    Small models mark nearly every service as described here, so for services and external systems
    that judgement is not used: one is this design's own only when its name matches the document's
    title or file name. Stores, queues and topics keep the model's judgement. Asking about one too
    many is cheap, since the author answers "not a dependency"; missing one is not.
    """
    own = [im.title, Path(im.document).stem] + [
        c.name for c in im.components if c.described_here and c.kind in OWNABLE_BY_JUDGEMENT
    ]

    def is_own(name: str) -> bool:
        return any(names_match(name, o) for o in own)

    out: list[DependencySource] = []

    def add(name: str, section_ref: str, quote: str) -> None:
        if not name_key(name) or is_own(name):
            return
        if any(name_key(name) == name_key(c.name) for c in out):
            return
        out.append(DependencySource(name=name, section_ref=section_ref, quote=quote))

    for c in im.components:
        if c.kind != "team" and not (c.described_here and c.kind in OWNABLE_BY_JUDGEMENT):
            add(c.name, c.section_ref, c.quote)
    for i in im.interactions:
        for end in (i.target, i.source):
            if not any(names_match(end, c.name) and c.kind == "team" for c in im.components):
                add(end, i.section_ref, i.quote)
    return out


def answers_path(document: Path) -> Path:
    """Where a run without a terminal finds the author's answers: next to the document."""
    return document.with_name(f"{document.stem}.dependencies.yaml")


def load_answers(path: Path) -> list[DependencySource]:
    """Read ``<document>.dependencies.yaml``. Document paths are relative to the file."""
    raw = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
    out: list[DependencySource] = []
    for entry in raw.get("dependencies", []) or []:
        if not isinstance(entry, dict) or not str(entry.get("name", "")).strip():
            continue
        doc = str(entry.get("document", "")).strip()
        answer = str(entry.get("answer", "document" if doc else "unanswered")).strip().lower()
        if answer not in ANSWERS:
            raise ValueError(f"{path}: {entry['name']}: answer must be one of {sorted(ANSWERS)}")
        if answer == "document" and not doc:
            raise ValueError(f"{path}: {entry['name']}: answer is document but no document path is given")
        out.append(
            DependencySource(
                name=str(entry["name"]).strip(),
                answer=answer,  # type: ignore[arg-type]
                path=str((path.parent / doc).resolve()) if doc else "",
                owner=str(entry.get("owner", "")).strip(),
            )
        )
    return out


def previous_answers(record_json: Path) -> list[DependencySource]:
    """Answers from the last review of the same document, offered as defaults."""
    if not record_json.exists():
        return []
    try:
        data = json.loads(record_json.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return []
    out: list[DependencySource] = []
    for d in data.get("dependencies", []) or []:
        try:
            src = DependencySource.model_validate(d)
        except ValueError:
            continue
        src.model = None
        out.append(src)
    return out


def merge_answers(
    candidates: list[DependencySource], answers: list[DependencySource], previous: list[DependencySource]
) -> list[DependencySource]:
    """Candidates with the author's answers applied: the answer file first, then the last review's answers.

    An answer that matches no candidate is a dependency the author named; it is kept.
    """
    merged = [c.model_copy() for c in candidates]
    for layer in (previous, answers):  # later layers win
        for a in layer:
            match = next((m for m in merged if names_match(m.name, a.name)), None)
            if match is None:
                merged.append(a.model_copy(update={"added_by_author": True}))
                continue
            if a.path != match.path or a.document_hash:
                match.document_hash = a.document_hash  # the hash seen last time, compared after loading
            match.answer = a.answer
            match.path = a.path
            match.owner = a.owner or match.owner
    return merged


# Links ------------------------------------------------------------------------------------------


def link_models(dependency: str, here: InteractionModel, there: InteractionModel, here_quote: str = "") -> list[Link]:
    """Links found without the model: the name stated, a shared identifier, or data one side owns."""
    links: list[Link] = []
    here_section = next((c.section_ref for c in here.components if names_match(c.name, dependency)), "")
    if names_match(dependency, there.title):
        links.append(
            Link(
                dependency=dependency,
                basis="stated",
                here=dependency,
                there=there.title,
                here_section=here_section,
                here_quote=here_quote,
                there_quote=there.title,
            )
        )
    else:
        for c in there.components:
            if c.described_here and names_match(dependency, c.name):
                links.append(
                    Link(
                        dependency=dependency,
                        basis="stated",
                        here=dependency,
                        there=c.name,
                        here_section=here_section,
                        here_quote=here_quote,
                        there_section=c.section_ref,
                        there_quote=c.quote,
                    )
                )
                break
    theirs = {identifier_key(i.value): i for i in there.identifiers}
    for i in here.identifiers:
        t = theirs.get(identifier_key(i.value))
        if t is not None:
            links.append(
                Link(
                    dependency=dependency,
                    basis="shared-identifier",
                    here=i.value,
                    there=t.value,
                    here_section=i.section_ref,
                    here_quote=i.quote,
                    there_section=t.section_ref,
                    there_quote=t.quote,
                )
            )
    seen: set[tuple[frozenset[str], bool]] = set()
    for d in here.data:
        for t in there.data:
            if d.owned == t.owned or not names_match(d.entity, t.entity):
                continue
            key = (name_key(d.entity), d.owned)
            if key in seen:
                continue
            seen.add(key)
            links.append(
                Link(
                    dependency=dependency,
                    basis="shared-data",
                    here=f"{d.entity} ({'owned here' if d.owned else 'used here'})",
                    there=f"{t.entity} ({'owned there' if t.owned else 'used there'})",
                    here_section=d.section_ref,
                    here_quote=d.quote,
                    there_section=t.section_ref,
                    there_quote=t.quote,
                )
            )
    return links


# The PRC-DEP-001 check --------------------------------------------------------------------------


def dependent_document_findings(rule: Rule, sources: list[DependencySource]) -> list[Finding]:
    """One finding per dependency that lacks a document, or one pass. Decided by code, not the model."""

    def finding(verdict: str, s: DependencySource | None, explanation: str) -> Finding:
        quote = s.quote if s else ""
        return Finding(
            rule_id=rule.id,
            decision_id=None,
            verdict=verdict,  # type: ignore[arg-type]
            severity=rule.severity,
            quote=quote,
            explanation=explanation,
            verified=bool(quote),  # quotes were checked against the section when they were extracted
            dependency=s.name if s else None,
        )

    if not sources:
        return [finding("n/a", None, "No external party was found in the document and the author named none.")]
    out: list[Finding] = []
    for s in sources:
        named = " The author named this dependency." if s.added_by_author else ""
        if s.answer in {"unanswered", "later"}:
            when = "was deferred" if s.answer == "later" else "has no answer"
            out.append(finding("fail", s, f"The architecture document for {s.name} {when}.{named}"))
        elif s.answer == "none":
            owner = f", owned by {s.owner}" if s.owner else ", with no owner named"
            out.append(
                finding("unclear", s, f"The author says no architecture document exists for {s.name}{owner}.{named}")
            )
    if out:
        return out
    supplied = [s.name for s in sources if s.answer == "document"]
    dropped = [s.name for s in sources if s.answer == "not-a-dependency"]
    parts = []
    if supplied:
        parts.append(f"Documents were supplied for {', '.join(supplied)}.")
    if dropped:
        parts.append(f"Marked not a dependency: {', '.join(dropped)}.")
    first = next((s for s in sources if s.answer == "document" and s.quote), None)
    return [finding("pass", first, " ".join(parts))]


def dependency_conditions(sources: list[DependencySource]) -> list[str]:
    """A dependency without an answer, or deferred, is a condition of acceptance."""
    return [
        f"Supply the architecture or design document for {s.name}, and review this design's links to it."
        for s in sources
        if s.answer in {"unanswered", "later"}
    ]
