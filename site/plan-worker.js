// The planner's solver in a background thread (FL-363), so the page never freezes while it works and several solves can
// run side by side. One message in, one out: { id, inp } -> { id, r } or { id, error }. Started by solveJob in
// js/views/planner.js, which solves on the page itself if this file or a worker isn't available.
/* global importScripts, FPLSolver, Module */
importScripts("plan-solver.js", "vendor/highs.js");
const fresh = () => Module({ locateFile: f => "vendor/" + f });
let highs = null;
self.onmessage = async e => {
  const { id, inp } = e.data;
  try {
    highs = highs || await fresh();
    const r = await FPLSolver.solve(highs, inp, async () => (highs = await fresh()));
    self.postMessage({ id, r });
  } catch (err) {
    self.postMessage({ id, error: String(err?.message || err) });
  }
};
