# Claude Code skills

The UI and animation skills in this folder are copied unchanged from
[emilkowalski/skills](https://github.com/emilkowalski/skills) at commit
`64eb3deb9a5fbfa041faf783e0bc3fd635872e9c` (15 Nov 2026), under the MIT licence in
`LICENSE-emilkowalski-skills`.

Five upstream skills are left out because they don't fit a static vanilla-JS site: `animate-expo`
(React Native), `write-swift` (Swift), `ask-sonner` (a React toast library), `gestures` (drag and
swipe UI) and `prototype` (multi-version prototypes). `ask-emil` and a few others still mention
them by name; they aren't installed here, so skip those suggestions.

To update them, copy the `skills/` folder from a newer commit of that repo over this one, delete the
five skills above again, and change the commit above.

They are guidance for Claude Code sessions only: nothing here is built, tested or published on the site.
The project rules in `CLAUDE.md` still win (keep the existing design, UK spelling, test at 390px and 1280px).

## Matt Pocock's engineering skills

The engineering and productivity skills (`implement`, `tdd`, `diagnosing-bugs`, `grill-me`, `handoff`, `retro`
and the rest) are copied unchanged
from [mattpocock/skills](https://github.com/mattpocock/skills) at commit
`bbadaa631c37af594e5a05c9cefacd9956136b18` (27 Nov 2026), under the MIT licence in
`LICENSE-mattpocock-skills`. Only `skills/engineering/` and `skills/productivity/` are installed;
`in-progress`, `deprecated` and `misc` (TypeScript and pre-commit tooling) are left out.

Where they disagree with `CLAUDE.md` (for example on tickets, PRs or merging), `CLAUDE.md` wins: the
backlog sheet stays the source of truth, and nothing merges without the owner's say-so.

Changed here (FL-318, 18 Dec 2026): the seven skills built on a GitHub Issues tracker with triage labels
(`ask-matt`, `setup-matt-pocock-skills`, `to-spec`, `to-tickets`, `triage`, `implement-spec`, `wayfinder`) were
deleted, because the backlog sheet is the tracker and `implement-spec` merged branches itself. `implement` and
`code-review` read an FL ID's row in the sheet instead of an issue tracker. `pr` fills in
`.github/pull_request_template.md` instead of its own layout. Their
`code-review` shares a name with the built-in `/code-review`.

To update them, copy those two folders from a newer commit over the matching folders here and change
the commit above.
