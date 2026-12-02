# AGENTS.md

All build rules for this repo live in **CLAUDE.md**. Read it in full before making any
change and follow it exactly. If anything in this file, a prompt or a task description
conflicts with CLAUDE.md, CLAUDE.md wins. Don't add rules here; propose them as a PR
to CLAUDE.md.

## Working alongside Claude Code
- This repo is also worked on by Claude Code. One backlog item = one branch = one PR.
- Branches: `fix/fl-nnn-short-name` or `feat/fl-nnn-short-name`. PR title: `FL-nnn: ...`. When the session can push
  to only one branch, follow CLAUDE.md ("GitHub") instead.
- If a branch for the item already exists, stop and ask; don't start a parallel one.
- Model changes follow `docs/model-changes.md`, the only version of that rule; results go in
  `docs/model-log.md`, in the existing format.

## Review guidelines
The checklist, and the only severity scale (Important / Nit / Pre-existing), are in **REVIEW.md**.
