import datetime as dt
import json
import unittest
from unittest.mock import patch
from src import schedule_wordplay as s

class SchedulerTests(unittest.TestCase):
    def setUp(self):
        self.joke = {"id": "wp-1", "text": "test", "approved": True, "send_count": 0}

    def test_formats(self):
        for doc in ([self.joke], {"jokes": [self.joke], "metadata": 1}):
            self.assertIs(s.extract_jokes(doc)[0], self.joke)

    def test_invalid(self):
        for doc in ({}, [self.joke, self.joke], [{"id": "x"}]):
            with self.assertRaises(ValueError):
                s.extract_jokes(doc)

    def test_rotation(self):
        state = {"current_cycle_sent_ids": ["wp-1"], "cycle_number": 1}
        chosen, reshuffled = s.pick_joke([self.joke], state)
        self.assertTrue(reshuffled)
        self.assertEqual(chosen, self.joke)
        self.assertEqual(state["cycle_number"], 2)

    def test_dry_run_no_network(self):
        with patch.object(s.urllib.request, "urlopen") as network:
            result = s.schedule_buttondown("", "test", "test", dt.datetime.now(dt.timezone.utc), True)
            self.assertTrue(result.startswith("dry-run-"))
            network.assert_not_called()

    def test_no_blind_retry(self):
        with patch.object(s.urllib.request, "urlopen", side_effect=TimeoutError) as network:
            with self.assertRaises(RuntimeError):
                s.schedule_buttondown("test", "test", "test", dt.datetime.now(dt.timezone.utc), False)
            network.assert_called_once()

    def test_schedule_winter_and_summer(self):
        for month in (1, 7):
            now = dt.datetime(2027, month, 1, 11, 17, tzinfo=dt.timezone.utc)
            target = s.next_7am_pacific(now)
            self.assertEqual(target.day, 1)
            self.assertEqual(target.hour, 7)
            self.assertGreater(target, now)

    def test_admin_metadata(self):
        import ast
        from pathlib import Path
        tree = ast.parse(Path("jokes_admin.py").read_text(encoding="utf-8"))
        fn = next(n for n in tree.body if isinstance(n, ast.FunctionDef) and n.name == "new_joke")
        ns = {}
        exec(compile(ast.Module(body=[fn], type_ignores=[]), "<admin>", "exec"), ns)
        records = [ns["new_joke"]([], "test", "General") for _ in range(2)]
        s.extract_jokes(records)
        self.assertNotEqual(records[0]["id"], records[1]["id"])

    def test_real_dataset(self):
        from pathlib import Path
        doc = json.loads(Path("data/jokes.json").read_text(encoding="utf-8"))
        self.assertTrue(s.extract_jokes(doc))

if __name__ == "__main__":
    unittest.main()
