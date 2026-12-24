# One My team tab for the Planner (FL-368, mock-up)

Throwaway. The question: is one tab that changes while you edit clearer than My team plus Build? Nothing on the site loads
this folder. Verdict (owner, 24 Dec 2026): build it, and keep the switch to your real FPL team while you edit.

- `planner-one-tab-laptop.png`, `planner-one-tab-phone.png`: before and after, step by step.
- `built-laptop.png`, `built-phone.png`: before and after on the real site, as built.
- `proto-one-tab.js`, `proto-one-tab.css`: overrides for the real Planner. Money, hits, Fill and Save are the site's own.

To try it, work on a copy of `site/` that has `data.json` and `data-extra.json` (see "Run locally" in the README). Put the
script in `js/` and load it in `index.html` just before `js/main.js`; put the stylesheet in `styles/` and load it last. Then
serve the copy and open `#planner`.
