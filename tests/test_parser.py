import unittest

from command_parser import parse_command
from models import TranscriptResult


def parse(text):
    return parse_command(TranscriptResult(text, 1.0))


class ParserTest(unittest.TestCase):
    def test_volume_direction(self):
        for direction in ("up", "down"):
            for text in (f"turn the volume {direction}", f"turn {direction} the volume", f"volume {direction}"):
                with self.subTest(text=text):
                    self.assertEqual(parse(text).params, {"cmd": f"volume_{direction}"})

    def test_no_unintended_actions(self):
        for text in ("turn volume", "unmute", "do not shut down", "shutdown instructions"):
            self.assertEqual(parse(text).action, "unknown", text)

    def test_text_is_literal(self):
        self.assertEqual(parse("type shut down").params, {"text": "shut down"})
        self.assertEqual(parse("please write Open Chrome").params, {"text": "Open Chrome"})
        self.assertEqual(parse("copy Volume Up").params, {"operation": "copy", "text": "Volume Up"})

    def test_documented_commands(self):
        self.assertEqual(parse("What time is it?").params, {"cmd": "time"})
        self.assertEqual(parse("Open VS Code").params, {"app": "vscode"})
        self.assertEqual(parse("Open github.com/Team").params, {"url": "https://github.com/Team"})
        self.assertEqual(parse("Navigate to news.ycombinator.com").action, "open_url")
