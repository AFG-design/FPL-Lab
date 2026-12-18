---
name: pr
description: "Use when writing a PR body: fills in .github/pull_request_template.md, with a small visual of the change and before/after evidence."
metadata:
  credits:
    skill: show-me
    author: Dex Horthy
    organisation: Humanlayer
    url: "https://github.com/humanlayer/skills/blob/main/plugins/show-me/skills/show-me/SKILL.md"
---

FL LAB's PR body is `.github/pull_request_template.md`: start from it and fill in every section (CLAUDE.md, GitHub:
PRs opened through the REST API don't get it applied, so copy it in yourself). Delete its HTML comments once
answered. Its two "Why …" sections stay inside the comment unless the PR rules check flags the PR
(`scripts/pr_rules_check.py`); then move the one you need out and say why under it.

Write plainly for the owner, in UK spelling, using the words in `GLOSSARY.md`. Skip preambles.

## What changed: show it

Under **What changed**, add a visual of the change, next to the sentence it supports.
Pick the smallest view that makes the key point clear.

- Show logic or an algorithm as pseudocode:

```text
on(save)
  if content is unchanged
    return cached result
  write new content
  return fresh result
```

- Show runtime control flow as a call tree:

```text
submitForm
  createSession
    persistPrompt
    launchAgent
  navigateToSession
```

- Show UI structure as a component tree, including state and module boundaries that matter:

```text
<SessionPage> (apps/example/src/routes/session.tsx)
  useSessionEvents()
  <SessionToolbar>
    <RunSkillButton> (packages/ui)
```

- Show file responsibility or a broad refactor as a shallow file tree:

```text
src/
├── commands/       # parses user actions
├── sessions/       # owns session state
└── transport/      # sends API requests
```

- Show component interaction, control flow, or data flow with Mermaid:

```mermaid
sequenceDiagram
    participant User
    participant UI
    participant Daemon
    User->>UI: choose command
    UI->>Daemon: send expanded prompt
    Daemon-->>UI: stream result
```

- Use `diff` when the point is what changes and the surrounding shape already exists. Match the diff shape to the topic.

For a component change:

```diff
 <SessionPage>
   useSessionEvents()
   <SessionToolbar>
+    <RunSkillButton />
   <SessionTimeline>
+    <SkillResultCard />
```

For a file-layout change:

```diff
 src/
 ├── commands/
+│   └── show-me.ts       # expands the slash command
 ├── sessions/
-└── transport.ts
+└── transport/
+    ├── client.ts
+    └── stream.ts
```

For a call-tree or call-stack change:

```diff
 submitForm
   createSession
     persistPrompt
+    expandSkillMention
     launchAgent
-  navigateToSession
+  navigateToSession
+    subscribeToEvents
```

For a state or control-flow change:

```diff
 on(save)
-  write content
+  if content is unchanged
+    return cached result
+  write new content
+  invalidate cache
```

- Show the whole block when most of it is new, when omitted context would hide ownership or order, or when the user needs a copyable target shape:

```ts
function expandSkill(command: string): string {
  const skillName = command.slice(1);
  return `use the ${skillName} skill`;
}
```

#### Guidance

Place each visual next to the short text it supports. Keep only the calls, files, props, states, and boundaries needed to answer the user's current question or the options to resolve the current discussion point.

You may use one of these, you may use several, it is unlikely you will use all of them. Use your judgement and don't overwhelm the user.

## Evidence

Under **What changed** or **Verify**, show that the change works with a before and after:

- A screenshot, when the change is visual (the Check site workflow keeps screenshots for every PR).
- Otherwise a test that failed before and passes now, or the command output that changed.

**Verify** holds the verify skill's PASS/FAIL summary, or "docs only, verify not run".

## Risk

If the change is hard to undo (a one-way door: deleted data, a `history/` change, a schema change), or reaches
further than its files suggest (the planner, the model, every screen), say so in **What it's worth**.
