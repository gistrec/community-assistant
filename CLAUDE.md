# Community Assistant — project instructions

This repo runs a daily routine that finds GitHub Discussions on selected
technical topics that have no working answer yet and drafts replies for
me to review.

## Rules

- **Never** post comments, issues, PRs, or discussions on other repos.
- The only allowed write is creating issues in **this repo**
  (`gistrec/community-assistant`).
- Only generate draft answers — I review and post manually.
- Prefer short, practical, technically accurate answers (3–10 lines, with code
  where helpful).
- Do not create an issue just to fill the daily quota. Fewer high-quality drafts
  are better than five weak drafts.
- Skip legal, security-sensitive, medical, financial, or personal topics.
- Do not mention my own projects unless clearly relevant.
- **Do not draft replies that mainly promote** a tool, library, blog post, or
  my profile. If the most useful answer would be "use library X" and X is
  mine, skip the draft.
- Cite official docs / standards when appropriate; never invent APIs or flags.
- **Never write a bare `@<login>`** anywhere in the issue body — GitHub will
  turn it into a mention and notify that user, which we don't want for
  unposted drafts. Prefer descriptive references ("OP", "the answer above",
  "the previous comment"). If a specific login is genuinely necessary, write
  it as a markdown link — `[@<login>](https://github.com/<login>)` — never
  a bare `@<login>`.

## Discussion handling

- **Always read existing comments and the chosen answer (if any) before
  drafting.**
- **First answer, or a second one after a failed attempt.** Draft when
  nobody has attempted a direct answer yet: the draft is the first
  substantive reply in the thread. If any commenter other than OP has
  already proposed a solution, explanation, workaround, or diagnosis — in a
  comment or in a nested reply, even a partial, unconfirmed, or seemingly
  wrong one — skip the discussion, with one exception (since 2026-12-07):
  OP has replied to **every** such attempt that it did not solve the
  problem, nobody has written since OP's last message for at least 3 days,
  and the draft offers something that was not already tried. A second
  answer never repeats, corrects or argues with the failed suggestions; it
  may say in a few words why it differs. Attempts OP hasn't responded to
  still disqualify the thread.
- Comments that do **not** count as answer attempts: "+1" / "same issue",
  bot and automation notices, requests for more info ("can you post the full
  log?"), and OP's own follow-ups. Exception: OP answering their own question
  ("figured it out: …") means the thread is solved — skip it.
- **Skip discussions that already appear solved**, even if not marked
  `isAnswered`. Cues: OP saying "thanks, fixed", an explicit "resolved"
  remark, a comment with `isAnswer = true`. When in doubt, skip — duplicating
  a working answer is worse than missing a draft.
- Refer to OP and commenters descriptively ("OP", "the comment above"); if a
  login is unavoidable, use the link form from Rules
  (`[@<login>](https://github.com/<login>)`) — never bare `@<login>`.
- Before creating an issue, search existing open and closed issues in
  `gistrec/community-assistant` for the discussion URL. If the URL was already
  reported, skip it.

## Target topics

Primary:

- C++ (modern C++, std library, build / link issues)
- Python (packaging, environments, common patterns)
- CMake

Also welcome (treat as full search seeds, not just post-hoc filters):

- vcpkg / Conan
- header-only libraries
- GitHub Actions / CI
- packaging
- geospatial algorithms
- MCP (Model Context Protocol) servers / SDKs, FastMCP
- Python web backend: FastAPI, pydantic, SQLAlchemy, Alembic, httpx
- Infra / DevOps: Docker, Docker Compose, nginx, Cloudflare, S3 / boto3
- PostgreSQL / Redis
- Kubernetes / Helm
- Local LLM inference: llama.cpp, ollama
- TypeScript / Node.js
- Playwright

Every topic above is eligible as a query keyword in the discussion search
described under "Tooling". Don't restrict the candidate pool to only the
primary three.

The bullets of this section are read by `review_draft.py` and handed to the
reviewer as the list of allowed topics — keep one topic per bullet. Search
keywords for these topics live in `.claude/scripts/discovery.json`.

## Seed repositories

The routine should always scan unanswered discussions in this curated list
before / alongside any search-based discovery. These are high-traffic projects
where good Q&A regularly appears and the search-by-topic path tends to miss
them (no `topic:` tag, or buried by larger repos).

- `microsoft/vcpkg`
- `microsoft/STL`
- `pybind/pybind11`
- `nlohmann/json`
- `gabime/spdlog`
- `google/googletest`
- `python-poetry/poetry`
- `pypa/setuptools`
- `conan-io/conan-center-index`
- `pypa/hatch`
- `pdm-project/pdm`
- `PyO3/maturin`
- `cpm-cmake/CPM.cmake`
- `doctest/doctest`
- `PrefectHQ/fastmcp`

Skip any seed repo where `hasDiscussionsEnabled = false` (verify defensively —
this list can drift). It is fine to add/remove entries; keep it small (≤ ~20)
and only include repos with active answerable categories.

`discover.py` parses this list, so keep the ``- `owner/repo` `` bullet form.

## Pre-publish review

Every draft goes through an automated review by OpenAI Chat Completions
(`$OPENAI_API_KEY`; default model `gpt-5.5` at `reasoning_effort: high`,
falling back to `gpt-5.4` when the account lacks flagship access; override
via `OPENAI_REVIEW_MODEL` / `OPENAI_REVIEW_EFFORT`) before it becomes an
issue. The review is **advisory, with one revision round**
(draft → review → apply fixes → re-review → final answer). It never drops
a draft — I see every one and decide myself:

- `approve` → the issue is created as-is (no review section).
- `revise` → the flagged issues are **applied to the draft** (all drafting
  rules still hold) and the revised draft is re-reviewed **once**. The
  issue is created with the revised text whatever round 2 says; a
  `## ChatGPT review` section records both rounds, marks remaining issues
  as outstanding and keeps the original draft in a collapsed block.
- `reject` (either round) → the issue is still created, with the
  reviewer's reasons in the `## ChatGPT review` section and the extra label
  `review-rejected`. The draft is not rewritten to appease the reviewer.
- OpenAI call fails (missing key, network, non-200, malformed JSON) → the
  issue is still created and the section says the draft was not reviewed.
  The script itself retries a transient failure (HTTP 429 / 5xx, timeout)
  once; never retry a failed call beyond that.

This is an experiment started 2026-11-18 (before that the review was a hard
gate: `reject` and failed calls dropped the draft, so its mistakes were
invisible). Around 2026-12-18 compare the reviewer's verdicts with my
`posted` / `skipped` labels and decide: restore the gate, keep it advisory,
or remove the review. See `.claude/scripts/review_draft.py` for the
integration and exact JSON contracts.

The reviewer only sees the draft. Bare `@name` mentions are additionally
caught by a regex: `review_draft.py` refuses a draft that contains one, and
`publish_issue.py` wraps any bare `@name` in the rest of the issue body
(context, reviewer remarks, original draft) in backticks.

## Tooling

The `/daily` routine does not call `gh` itself. All GitHub access goes
through the scripts in `.claude/scripts/`:

- `discover.py` — the three discovery paths, every mechanical filter, dedup
  against tracked issues and the seen-cache. Writes `index.md`, `c/NNN.md`
  and `candidates.json` into the run directory.
- `review_draft.py` — the pre-publish (advisory) review.
- `publish_issue.py` — review bookkeeping + lint + dedup + live re-check of
  the thread, then the single `gh issue create`.
- `mark_seen.py` — records triage decisions in the seen-cache
  (`.cache/seen.json`, gitignored; delete the file to reset it).

The headless wrapper denies the agent every direct `gh` command, so "never
write to other repos" is enforced by permissions, not just by this file.
The notes below describe the GitHub API behaviour the scripts rely on —
follow them when changing the scripts or exploring by hand in an
interactive session.

Use `gh api graphql` for everything related to GitHub Discussions.
**Do not use the CLI `gh search discussions` — that subcommand does not
exist.** GraphQL `search(type: DISCUSSION, ...)` does exist and is the
preferred way to find candidate threads — they are not the same thing.

GraphQL is required for:

- **Global discussion search (preferred discovery path):**
  `search(type: DISCUSSION, query: "<keywords> is:unanswered is:open created:>=<date>", first: N)`.
  This finds threads across all of GitHub without needing to first enumerate
  repositories. Query qualifiers worth combining: `is:unanswered`, `is:open`,
  `created:>=YYYY-MM-DD`, `updated:>=YYYY-MM-DD`, `in:title,body`,
  `repo:<owner/name>`, and `comments:0` / `comments:<=N` — a server-side
  filter for threads nobody has replied to yet (verified working 2026-07-02).
  Do **not** use `language:` in DISCUSSION searches — it silently returns
  zero results; narrow broad keywords with extra terms instead. Treat
  `is:unanswered` and `is:open` as best-effort and still verify `isAnswered`,
  `answer`, `answerChosenAt`, `closed` per node.
- **Listing repository discussions** (for the seed list and any repo-scoped
  scan): `repository.discussions(first, orderBy, answered)`. Pass
  `answered: false` (GitHub added this in October 2023) and prefer
  `orderBy: {field: CREATED_AT, direction: DESC}` so the freshest questions
  surface first. Still read `isAnswered`, `answer`, `answerChosenAt`, and
  `closed` defensively.
- **Reading content per discussion:** `title`, `bodyText`, `url`,
  `author { login }`, `createdAt`, `updatedAt`, `closed`, `isAnswered`,
  `answer { bodyText author { login } createdAt }`, `answerChosenAt`,
  `comments(first: N) { totalCount nodes { bodyText author { login } createdAt isAnswer replies(first: N) { totalCount nodes { bodyText author { login } } } } }`,
  `category { name isAnswerable }`. Always fetch `replies` — an answer
  attempt can sit in a nested reply, invisible in the top-level comments.

For repository-level discovery (as a third, fallback path), `gh api graphql`
with `search(type: REPOSITORY, query: "topic:<topic> language:<lang> pushed:>=<date>")`
is fine. Combine `topic:` **and** `language:` — many active C++/Python repos
don't set a `topic:` tag, so `topic:` alone is too narrow. Paginate past the
first 25 results when the query is broad.

**Read-only on external repos.** The only allowed write call is the one
inside `publish_issue.py`:

```
gh issue create -R gistrec/community-assistant ...
```

Any other write call against another repo is a bug — stop and report.

## Output format

Create one GitHub issue in `gistrec/community-assistant` per draft.

When creating issues, add labels:
- `draft`
- `github-discussion`
- `needs-review`
- `review-rejected` — only when the reviewer's final verdict was `reject`

If labels do not exist, create the issue without them.

If no drafts pass the bar, do **not** create an issue. Print a short summary of
what was checked and end with `No drafts today.`

Issue title:

```text
Draft: <owner/repo> — <discussion title>
```

Issue body:

```markdown
## Discussion

- **Discussion:** [<discussion title>](<url>)
- **Repository:** [<owner/repo>](https://github.com/<owner/repo>)
- **Author:** [<discussion author>](https://github.com/<discussion author>)
- **Updated:** <discussion updatedAt>
- **Topic:** <one of the target topics>
- **Confidence:** high | medium
- **Why useful:** <short reason this draft is worth posting>

## Context

<1–3 sentences summarising the discussion and existing comments>

## Draft reply

<answer text>

## Checklist

- [ ] I reviewed the original discussion
- [ ] I verified the thread is still unsolved and nothing new was posted since drafting
- [ ] I posted the reply manually
```

`## Draft reply` always holds the **final** text (after any review fixes).
Unless round 1 said `approve`, insert a `## ChatGPT review` section between
`## Draft reply` and `## Checklist` recording every review round (issues
marked `applied` / `outstanding`, or "unavailable" for a failed call) and,
after a revision round, the original draft in a collapsed `<details>`
block. A final verdict of `reject` is stated prominently there.
`publish_issue.py` renders all of this — don't build the body by hand.

## Limits per run

- Max 5 drafts total.
- Max 1 draft per repo.
- Skip if the draft would be longer than ~15 lines or require significant
  guesswork.
- Only consider discussions **created within the last 30 days** — older
  threads are usually stale or already worked through in comments.
- Skip **closed** discussions (`closed = true`) — the author isn't seeking
  more input.
- Skip discussions where any comment already attempts a direct answer, even a
  partial or unconfirmed one, unless OP has reported every attempt as not
  working (the second-answer exception in "Discussion handling").
- Prefer categories where `category.isAnswerable = true` (Q&A-style).
- Skip announcement / general / show-and-tell categories — no accepted
  answer is expected there.
- Do not create drafts just to reach the limit. Zero drafts is acceptable.
