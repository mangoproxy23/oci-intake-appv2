# oci-intake-appv2 — merge + trailer purge: exact commands

**For:** Gus (repo owner, `mangoproxy23/oci-intake-appv2`)
**From:** Chris. Two jobs, in this order: (1) merge my PR #2, (2) rewrite the
commit-message trailers so the `claude` contributor card disappears from the
repo and every fork of it. Full background and rationale are in
`UPSTREAM_TRAILER_PURGE.md`; this file is just the commands. You also need
`purge-ai-trailers.py` (sent alongside this file).

Current state as of 2026-08-20, verified against both remotes:

- Upstream `main` = `b244f39`. Its history carries **48** `Claude-Session:` /
  `Co-Authored-By: Claude` trailer lines — those are what GitHub counts as the
  "claude" contributor.
- PR #2 (`Chris-Wegenek/oci-intake-app` → `main`) adds **5 commits, zero
  trailers, zero conflicts** — upstream `main` is already an ancestor of the PR
  head (`cdb8664`), so the merge is clean by construction.

---

## Step 1 — Merge PR #2 on GitHub (do this FIRST)

On https://github.com/mangoproxy23/oci-intake-appv2/pull/2 → **Merge pull
request** (regular merge is fine). Merging first means one purge covers the
whole combined history; purging first would invalidate the PR's base and force
it to be recreated.

## Step 2 — Fresh clone

Do not run the purge in an existing working copy.

```
git clone https://github.com/mangoproxy23/oci-intake-appv2.git purge-work
```
```
cd purge-work
```
```
git status
```
Must say `working tree clean`, on `main`.

## Step 3 — Baseline counts (so the result can be checked)

```
git log --format='%(trailers)' | grep -ci claude
```
Expect ~48 (49 if the merge commit message picked one up — it won't have).
```
git log --format='%an %cn' | grep -ci claude
```
Must be **0** already — no commit is *authored* by claude; only trailers are.

## Step 4 — Run the purge script

Copy `purge-ai-trailers.py` into the clone, then:

```
python3 purge-ai-trailers.py
```

It rewrites ONLY commits whose messages carry the trailers (plus descendants,
whose parent hashes must change). Code trees, authors, committers, and dates
are preserved byte-for-byte. It prints `new tip: <hash>` — use that hash below
as `<new-tip>`.

## Step 5 — Verify: all four gates must pass BEFORE pushing

```
git diff --stat HEAD <new-tip>
```
Gate 1: prints **nothing** — code identical.
```
git log --format='%(trailers)' <new-tip> | grep -ci claude
```
Gate 2: **0**.
```
git log --format='%an|%cn' <new-tip> | sort -u
```
Gate 3: only human names (Gus, Chris, mangoproxy23 — no claude/AI).
```
git rev-list --count HEAD; git rev-list --count <new-tip>
```
Gate 4: the two counts are **equal** — same history length, rewritten in place.

If any gate fails: stop. Nothing has been pushed; the real `main` is untouched.

## Step 6 — Push

```
git branch -f main <new-tip>
```
```
git push --force origin main
```
If branch protection blocks the force-push, temporarily allow it in repo
Settings → Branches, push, re-enable.

## Step 7 — Tell everyone to resync (hashes changed)

Collaborators with clones:
```
git fetch origin && git checkout main && git reset --hard origin/main
```
(Stash or branch local WIP first.)

Chris's fork resyncs the same way against upstream — he knows.

## Keeping it clean

- `.github/workflows/no-ai-trailers.yml` (arrived with PR #2) fails any future
  PR whose new commits carry AI trailers or AI-named authors. Leave it enabled.
- Install the local hook in every clone:
```
cp githooks/commit-msg .git/hooks/commit-msg && chmod +x .git/hooks/commit-msg
```
- If an agent does the committing: author/committer must be the human running
  it, no `Co-Authored-By` / `*-Session:` trailers. See `AGENT_POLICY.md`.
