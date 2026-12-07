#!/usr/bin/env python3
"""Record triage decisions so later runs don't re-read the same threads.

Usage::

    python3 .claude/scripts/mark_seen.py --candidates DIR/candidates.json DECISIONS.json

DECISIONS.json maps a reason to candidate numbers (``n`` from index.md) or
discussion URLs; ``deferred`` maps a deferral reason to candidates that must
stay unmarked::

    {"answered": [3, 7], "off_topic": [1, 2, 5, 9], "needs_info": [12],
     "deferred": {"draft_cap": [14], "cooling": [15]}}

Permanent reasons (never shown again): answered, off_topic, not_a_question,
skip_domain, promo, review_rejected, published.
Recheck reasons (shown again once the thread changes): attempted,
needs_info, low_confidence.
Deferral reasons (not recorded, the next run shows the thread again):
draft_cap (5-draft / 1-per-repo cap), cooling (OP reported a failed attempt
less than SECOND_ANSWER_IDLE_DAYS ago), publish_failed.

Coverage check: every candidate must be decided, deferred, or already
recorded during this run (``publish_issue.py`` records ``published`` and
``answered``). The decisions are recorded either way; uncovered candidates
are listed in ``missing`` and the exit code is 1. Re-run with the complete
file once they are decided.

Local file write only; no network.
"""

import argparse
import json
import sys

import ca_common as ca


DEFER_REASONS = ("draft_cap", "cooling", "publish_failed")


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("decisions")
    ap.add_argument("--candidates", required=True)
    args = ap.parse_args()

    try:
        with open(args.candidates, "r", encoding="utf-8") as f:
            doc = json.load(f)
        with open(args.decisions, "r", encoding="utf-8") as f:
            decisions = json.load(f)
    except Exception as e:
        ca.emit({"ok": False, "error": "could not read input: " + repr(e)})
        return 1
    if not isinstance(decisions, dict):
        ca.emit({"ok": False, "error": "decisions must be an object: reason -> list"})
        return 1

    candidates = doc.get("candidates") or []
    generated_at = doc.get("generated_at") or ""
    by_n = {c.get("n"): c for c in candidates}
    problems = []

    def resolve(item):
        cand = (by_n.get(item) if isinstance(item, int)
                else ca.find_candidate(candidates, str(item)))
        if not cand:
            problems.append("no such candidate: " + repr(item))
        return cand

    def items_of(value):
        return value if isinstance(value, list) else [value]

    deferred = {}   # url -> deferral reason
    groups = decisions.pop("deferred", {})
    if not isinstance(groups, dict):
        problems.append("deferred must be an object: reason -> list")
        groups = {}
    for reason, items in groups.items():
        if reason not in DEFER_REASONS:
            problems.append("unknown deferral reason " + repr(reason)
                            + " (valid: " + ", ".join(DEFER_REASONS) + ")")
            continue
        for item in items_of(items):
            cand = resolve(item)
            if cand:
                deferred[cand["url"].lower()] = reason

    cache = ca.load_cache()
    marked = {}
    for reason, items in decisions.items():
        if reason not in ca.REASONS:
            problems.append("unknown reason " + repr(reason)
                            + " (valid: " + ", ".join(ca.REASONS) + ")")
            continue
        for item in items_of(items):
            cand = resolve(item)
            if not cand:
                continue
            if cand["url"].lower() in deferred:
                problems.append("candidate %s is both %s and deferred - not recorded"
                                % (cand.get("n"), reason))
                continue
            ca.cache_mark(cache, cand, reason)
            marked[reason] = marked.get(reason, 0) + 1
    ca.save_cache(cache)

    # Covered: recorded during this run (by this or an earlier call, or by
    # publish_issue.py) or explicitly deferred.
    recorded, missing = 0, []
    for cand in candidates:
        url = (cand.get("url") or "").lower()
        if url in deferred:
            continue
        if (cache.get(url) or {}).get("marked_at", "") >= generated_at:
            recorded += 1
        else:
            missing.append(cand.get("n"))

    coverage = {"total": len(candidates), "recorded": recorded,
                "deferred": len(deferred), "missing": missing}
    ok = not problems and not missing
    ca.emit({"ok": ok, "marked": marked, "coverage": coverage,
             "problems": problems[:20], "cache": str(ca.cache_path()),
             "entries": len(cache)})
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
