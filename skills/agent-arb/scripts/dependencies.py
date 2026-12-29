#!/usr/bin/env python3
"""Deterministic steps for dependent architectures (ADR 0004). Standard library only.

Usage:
  dependencies.py identifiers --section-text section.txt --ref S3
  dependencies.py candidates --model model.json
  dependencies.py links --name "payment gateway" --here model.json --there other-model.json [--quote "..."]
  dependencies.py check --dependencies dependencies.json --rule-id PRC-DEP-001 --severity high

A model file is an interaction model in the shape of record.schema.json's InteractionModel:
{"document", "title", "components", "interactions", "data", "identifiers"}. Every command prints JSON.
The logic matches agent_arb.dependencies; tests keep the two in step.
"""

import argparse
import json
import os
import re
import sys

GENERIC = {
    "the", "a", "an", "of", "for", "and", "our", "their", "its",
    "service", "services", "api", "apis", "system", "systems", "platform", "svc", "app", "application",
    "team", "architecture", "design", "document", "overview", "spec", "specification", "v1", "v2", "v3",
}  # fmt: skip
TOKEN = re.compile(r"[a-z0-9]+")
SENTENCE = re.compile(r"(?<=[.!?])\s+|\n+")
BACKTICK = re.compile(r"`([^`\n]{3,80})`")
DOTTED = re.compile(r"\b[a-z][a-z0-9_-]*(?:\.[a-z][a-z0-9_-]*)+\b")
URL = re.compile(r"https?://[^\s)>\]`]+")
NOT_IDENTIFIERS = {"e.g", "i.e", "etc"}
OWNABLE_BY_JUDGEMENT = ("store", "queue", "topic", "other")


def singular(w):
    if len(w) <= 3:
        return w
    if w.endswith("ies"):
        return w[:-3] + "y"
    if w.endswith(("sses", "shes", "ches", "xes", "uses")):
        return w[:-2]
    if w.endswith("s") and not w.endswith(("ss", "us", "is")):
        return w[:-1]
    return w


def name_key(name):
    return frozenset(singular(w) for w in TOKEN.findall(name.lower()) if w not in GENERIC)


def names_match(a, b):
    ka, kb = name_key(a), name_key(b)
    return bool(ka and kb) and (ka <= kb or kb <= ka)


def identifier_key(value):
    return value.strip().strip("`'\".,;:()").lower()


def identifiers(text, ref):
    found = [m.group(1).strip() for m in BACKTICK.finditer(text)]
    for rx in (URL, DOTTED):
        found.extend(m.group(0).rstrip(".") for m in rx.finditer(text))
    out, seen = [], set()
    for v in found:
        k = identifier_key(v)
        if len(k) < 5 or k in NOT_IDENTIFIERS or k in seen:
            continue
        seen.add(k)
        quote = next((s.strip() for s in SENTENCE.split(text) if v in s), "")
        out.append({"value": v, "section_ref": ref, "quote": quote})
    return out


def candidates(model):
    comps = model.get("components", [])
    # Services and external systems are own only when named like the document itself; see agent_arb.dependencies.
    stem = os.path.splitext(os.path.basename(model.get("document", "")))[0]
    own = [model.get("title", ""), stem] + [
        c["name"] for c in comps if c.get("described_here") and c.get("kind", "other") in OWNABLE_BY_JUDGEMENT
    ]
    teams = [c["name"] for c in comps if c.get("kind") == "team"]
    out = []

    def add(name, ref, quote):
        if not name_key(name) or any(names_match(name, o) for o in own):
            return
        if any(name_key(name) == name_key(c["name"]) for c in out):
            return
        out.append({"name": name, "section_ref": ref, "quote": quote, "answer": "unanswered"})

    for c in comps:
        if c.get("kind") != "team" and not (c.get("described_here") and c.get("kind", "other") in OWNABLE_BY_JUDGEMENT):
            add(c["name"], c.get("section_ref", ""), c.get("quote", ""))
    for i in model.get("interactions", []):
        for end in (i["target"], i["source"]):
            if not any(names_match(end, t) for t in teams):
                add(end, i.get("section_ref", ""), i.get("quote", ""))
    return out


def link(basis, name, here, there, hs="", hq="", ts="", tq=""):
    return {
        "dependency": name, "basis": basis, "here": here, "there": there,
        "here_section": hs, "here_quote": hq, "there_section": ts, "there_quote": tq,
    }  # fmt: skip


def links(name, here, there, here_quote=""):
    out = []
    hs = next((c.get("section_ref", "") for c in here.get("components", []) if names_match(c["name"], name)), "")
    if names_match(name, there.get("title", "")):
        out.append(link("stated", name, name, there["title"], hs, here_quote, "", there["title"]))
    else:
        for c in there.get("components", []):
            if c.get("described_here") and names_match(name, c["name"]):
                out.append(link("stated", name, name, c["name"], hs, here_quote, c.get("section_ref", ""), c.get("quote", "")))  # noqa: E501
                break
    theirs = {identifier_key(i["value"]): i for i in there.get("identifiers", [])}
    for i in here.get("identifiers", []):
        t = theirs.get(identifier_key(i["value"]))
        if t:
            out.append(link("shared-identifier", name, i["value"], t["value"], i.get("section_ref", ""), i.get("quote", ""), t.get("section_ref", ""), t.get("quote", "")))  # noqa: E501
    seen = set()
    for d in here.get("data", []):
        for t in there.get("data", []):
            if bool(d.get("owned")) == bool(t.get("owned")) or not names_match(d["entity"], t["entity"]):
                continue
            key = (name_key(d["entity"]), bool(d.get("owned")))
            if key in seen:
                continue
            seen.add(key)
            h = f"{d['entity']} ({'owned here' if d.get('owned') else 'used here'})"
            th = f"{t['entity']} ({'owned there' if t.get('owned') else 'used there'})"
            out.append(link("shared-data", name, h, th, d.get("section_ref", ""), d.get("quote", ""), t.get("section_ref", ""), t.get("quote", "")))  # noqa: E501
    return out


def check(sources, rule_id, severity):
    def finding(verdict, s, explanation):
        quote = s.get("quote", "") if s else ""
        return {
            "rule_id": rule_id, "decision_id": None, "verdict": verdict, "severity": severity, "quote": quote,
            "explanation": explanation, "verified": bool(quote), "dependency": s["name"] if s else None,
        }  # fmt: skip

    if not sources:
        return [finding("n/a", None, "No external party was found in the document and the author named none.")]
    out = []
    for s in sources:
        named = " The author named this dependency." if s.get("added_by_author") else ""
        answer = s.get("answer", "unanswered")
        if answer in ("unanswered", "later"):
            when = "was deferred" if answer == "later" else "has no answer"
            out.append(finding("fail", s, f"The architecture document for {s['name']} {when}.{named}"))
        elif answer == "none":
            owner = f", owned by {s['owner']}" if s.get("owner") else ", with no owner named"
            out.append(finding("unclear", s, f"The author says no architecture document exists for {s['name']}{owner}.{named}"))  # noqa: E501
    if out:
        return out
    supplied = [s["name"] for s in sources if s.get("answer") == "document"]
    dropped = [s["name"] for s in sources if s.get("answer") == "not-a-dependency"]
    parts = []
    if supplied:
        parts.append(f"Documents were supplied for {', '.join(supplied)}.")
    if dropped:
        parts.append(f"Marked not a dependency: {', '.join(dropped)}.")
    first = next((s for s in sources if s.get("answer") == "document" and s.get("quote")), None)
    return [finding("pass", first, " ".join(parts))]


def load(path):
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def main():
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("identifiers")
    p.add_argument("--section-text", required=True)
    p.add_argument("--ref", default="")
    p = sub.add_parser("candidates")
    p.add_argument("--model", required=True)
    p = sub.add_parser("links")
    p.add_argument("--name", required=True)
    p.add_argument("--here", required=True)
    p.add_argument("--there", required=True)
    p.add_argument("--quote", default="")
    p = sub.add_parser("check")
    p.add_argument("--dependencies", required=True)
    p.add_argument("--rule-id", default="PRC-DEP-001")
    p.add_argument("--severity", default="high")
    a = ap.parse_args()
    if a.cmd == "identifiers":
        with open(a.section_text, encoding="utf-8") as f:
            result = {"identifiers": identifiers(f.read(), a.ref)}
    elif a.cmd == "candidates":
        result = {"candidates": candidates(load(a.model))}
    elif a.cmd == "links":
        result = {"links": links(a.name, load(a.here), load(a.there), a.quote)}
    else:
        deps = load(a.dependencies)
        result = {"findings": check(deps.get("dependencies", deps) if isinstance(deps, dict) else deps, a.rule_id, a.severity)}  # noqa: E501
    json.dump(result, sys.stdout, indent=1)
    sys.stdout.write("\n")


if __name__ == "__main__":
    main()
