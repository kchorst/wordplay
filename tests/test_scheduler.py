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

    def test_real_dataset(self):
        from pathlib import Path
        doc = json.loads(Path("data/jokes.json").read_text(encoding="utf-8"))
        self.assertTrue(s.extract_jokes(doc))

if __name__ == "__main__":
    unittest.main()
