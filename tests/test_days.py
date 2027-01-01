import json
import tempfile
import unittest
from io import StringIO
from pathlib import Path
from unittest.mock import Mock, patch

import world
from lab import days
from simulation.events import Event


class Days(unittest.TestCase):
    def test_runs_and_share(self):
        kinds = ["study", "study", "sleep", "study", "rest"]
        events = [Event(f"x:{i*60}", (i+1)*60, kind, "Wizard", "camp") for i, kind in enumerate(kinds)]
        events.append(Event("x:0", 120, "train", "Knight", "camp"))
        with patch.object(days, "Clock", return_value=Mock(minute=30)), patch.object(days, "advance", return_value=events):
            rows = days.play(None, 1)
        self.assertEqual(rows["Wizard"], dict(hours=dict(study=2.5, rest=1), sleep=1,
                                              different=2, longest=2, study_train=2.5/3.5))
        self.assertEqual(rows["Everyone"]["study_train"], 4/5)
        self.assertEqual(rows["Everyone"]["different"], 3)
        self.assertEqual(rows["Ranger"]["study_train"], 0)

    def test_copy(self):
        with tempfile.TemporaryDirectory() as folder:
            save = Path(folder)/"save.db"
            out = Path(folder)/"days.json"
            world.init(save, world.START)
            before = save.read_bytes()
            with patch("sys.argv", ["days", "--save", str(save), "--out", str(out)]), patch("builtins.print"):
                days.main()
            self.assertEqual(before, save.read_bytes())
            self.assertTrue(json.loads(out.read_text())["Everyone"]["hours"])

    def test_a_failed_model_is_reported(self):
        for failed in (True, False):
            with tempfile.TemporaryDirectory() as folder:
                out = Path(folder)/"days.json"
                mind = Mock(calls=12, failed=failed)
                with patch("sys.argv", ["days", "local", "--fresh", "--out", str(out)]), patch.object(days, "runner"), \
                        patch.object(days, "discover", return_value={"local": Mock()}), patch.object(days, "Mind", return_value=mind), \
                        patch.object(days, "play", return_value={}), patch("signal.signal"), patch("sys.stderr", StringIO()) as errors:
                    days.main()
                self.assertEqual("WARNING: The model failed after 12 requests" in errors.getvalue(), failed)
                self.assertEqual(json.loads(out.read_text()), dict(decisions=12, mind_failed=failed))

    def test_interrupt(self):
        with patch("sys.argv", ["days", "local", "--fresh"]), patch.object(days, "discover", return_value={"local": Mock()}), \
                patch.object(days, "runner") as runner, patch.object(days, "play", side_effect=KeyboardInterrupt), patch("signal.signal"):
            with self.assertRaises(KeyboardInterrupt):
                days.main()
            runner.stop.assert_called_once()
