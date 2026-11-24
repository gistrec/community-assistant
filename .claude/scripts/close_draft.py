#!/usr/bin/env python3
"""Close reviewed draft issues in gistrec/community-assistant.

Manual tool for the maintainer; /daily never calls it. It applies the label
lifecycle from the README in one go, through the API, so it does not depend
on the GitHub web UI:

    posted   -> remove needs-review, add posted,  close as completed
    skipped  -> remove needs-review, add skipped, close as not planned

Usage::

    python3 .claude/scripts/close_draft.py posted 127 --url https://github.com/.../discussions/1#discussioncomment-2
    python3 .claude/scripts/close_draft.py skipped 124 125 126 [--stale]
    python3 .claude/scripts/close_draft.py accepted 114      # add answer-accepted (issue may be closed)
    python3 .claude/scripts/close_draft.py rejected 105      # add answer-rejected
    ... [--dry-run]

``--url`` (posted only) leaves a "Posted manually: <url>" comment, as in the
older issues. Only issues labelled ``draft`` are touched.
"""

import argparse
import json
import sys

import ca_common as ca


ACTIONS = {
    "posted": {"add": ["posted"], "remove": ["needs-review"], "reason": "completed"},
    "skipped": {"add": ["skipped"], "remove": ["needs-review"], "reason": "not planned"},
    "accepted": {"add": ["answer-accepted"], "remove": [], "reason": None},
    "rejected": {"add": ["answer-rejected"], "remove": [], "reason": None},
}


def gh(args, dry_run):
    if dry_run:
        print("  would run: gh " + " ".join(args))
        return
    code, out, err = ca.run_gh(args)
    if code != 0:
        raise ca.GhError(err.strip()[:300] or "gh exited with " + str(code))


def handle(number, action, url, stale, dry_run):
    code, out, err = ca.run_gh(["issue", "view", str(number), "-R", ca.REPO,
                                "--json", "state,labels,title"])
    if code != 0:
        raise ca.GhError(err.strip()[:300])
    issue = json.loads(out)
    labels = {l["name"] for l in issue["labels"]}
    if "draft" not in labels:
        raise ca.GhError("not a draft issue (no 'draft' label)")
    spec = ACTIONS[action]
    if action in ("accepted", "rejected") and "posted" not in labels:
        raise ca.GhError("outcome labels go on top of 'posted', and this issue is not posted")
    if action in ("posted", "skipped") and ({"posted", "skipped"} - {spec["add"][0]}) & labels:
        raise ca.GhError("already labelled " + ", ".join(sorted(labels & {"posted", "skipped"})))

    add = [l for l in spec["add"] + (["stale"] if stale else []) if l not in labels]
    remove = [l for l in spec["remove"] if l in labels]
    print("#%s %s" % (number, issue["title"][:80]))
    if add or remove:
        args = ["issue", "edit", str(number), "-R", ca.REPO]
        for l in add:
            args += ["--add-label", l]
        for l in remove:
            args += ["--remove-label", l]
        gh(args, dry_run)
    if url:
        gh(["issue", "comment", str(number), "-R", ca.REPO,
            "--body", "Posted manually: " + url], dry_run)
    if spec["reason"] and issue["state"] == "OPEN":
        gh(["issue", "close", str(number), "-R", ca.REPO, "--reason", spec["reason"]], dry_run)
    elif spec["reason"]:
        # Already closed: the reason cannot be changed with `gh issue close`,
        # and reopening + closing would notify every subscriber again.
        print("  already closed, close reason left as is")


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("action", choices=sorted(ACTIONS))
    ap.add_argument("numbers", nargs="+", type=int)
    ap.add_argument("--url", help="link to the posted reply (posted only, single issue)")
    ap.add_argument("--stale", action="store_true", help="also add the 'stale' label")
    ap.add_argument("--dry-run", action="store_true")
    a = ap.parse_args()
    if a.url and (a.action != "posted" or len(a.numbers) != 1):
        ap.error("--url needs action 'posted' and exactly one issue")
    if a.url and not ca.DISCUSSION_URL_RE.search(a.url):
        ap.error("--url does not look like a discussion link")

    failed = 0
    for n in a.numbers:
        try:
            handle(n, a.action, a.url, a.stale, a.dry_run)
        except ca.GhError as e:
            failed += 1
            print("#%s FAILED: %s" % (n, e), file=sys.stderr)
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
