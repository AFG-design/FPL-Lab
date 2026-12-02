"""strategy_replay.py --params: model params reach every projection, typos fail loudly, and the projection cache file
is keyed by the params so a cached default run is never replayed as a variant."""
import os, sys, unittest
from unittest.mock import patch

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import strategy_replay as sr  # noqa: E402


class ReplayParams(unittest.TestCase):
    def tearDown(self):
        sr.MODEL_PARAMS.clear()

    def test_parse_accepts_known_keys(self):
        self.assertEqual(sr.parse_model_params('{"cal_slope": 0.95, "cal_int": 0.04}'), {"cal_slope": 0.95, "cal_int": 0.04})
        self.assertEqual(sr.parse_model_params("{}"), {})

    def test_parse_rejects_typos_non_objects_and_replay_keys(self):
        for bad in ('{"cal_slop": 0.95}', "[1]", "not json", '{"sim": 5}', '{"use_flags": true}'):
            with self.assertRaises(SystemExit, msg=bad):
                sr.parse_model_params(bad)

    def test_cache_tag_depends_on_params(self):
        self.assertEqual(sr._params_tag(), "")
        sr.MODEL_PARAMS.update({"cal_slope": 0.95})
        a = sr._params_tag()
        sr.MODEL_PARAMS.update({"cal_slope": 1.0})
        self.assertTrue(a.startswith("_p"))
        self.assertNotEqual(a, sr._params_tag())

    def test_params_reach_project(self):
        sr.MODEL_PARAMS.update({"cal_slope": 0.95})
        seen = {}

        def fake_project(cx, k, h, params):
            seen.update(params)
            return {"players": {}}
        ctx = {"elements": {}, "fixtures": []}
        with patch.object(sr, "project", side_effect=fake_project):
            sr.make_projections(ctx, lambda pid, k: None, {}, 5, 38, 10)
        self.assertEqual(seen, {"cal_slope": 0.95, "use_flags": False, "sim": 10})


if __name__ == "__main__":
    unittest.main()
