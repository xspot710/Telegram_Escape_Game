"""Offline regression tests with isolated synthetic scenes and Telegram mocks."""

import json
import os
from pathlib import Path
import runpy
import sys
import tempfile
from types import SimpleNamespace as Obj
import unittest
from unittest.mock import Mock, patch

from tp_game import TPGame, cli_game_loop


ROOT = Path(__file__).resolve().parents[1]


def room(name, actions, **extra):
    return dict(id=name, playerReach=0, locate={"zh": name},
                image="clue.jpg", description={"zh": name},
                possibleMoves={"zh": actions}, **extra)


class ProgressTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.addCleanup(os.chdir, Path.cwd())
        os.chdir(tmp.name)
        Path("saves").mkdir()
        self.template = Path("saves/states.json")
        self.template.write_text(json.dumps([
            room("start", [{"action": "go", "nextState": "gate"}]),
            room("gate", [{"action": "back", "nextState": "start"}],
                 password="puzzle", playersAttempts=0, unlocked=False,
                 unlockedState="end"),
            room("end", []),
            {"current_state": "start"},
        ]), encoding="utf-8")

    def test_independent_players_resume_without_changing_template(self):
        original = self.template.read_bytes()
        alice, bob = TPGame("a"), TPGame("b")
        self.assertTrue(alice.make_move("go"))
        self.assertTrue(bob.make_move("go"))
        self.assertTrue(bob.make_move("puzzle"))
        self.assertEqual(TPGame("a").current_state_id, "gate")
        self.assertEqual(TPGame("b").current_state_id, "end")
        self.assertEqual(self.template.read_bytes(), original)

    def test_invalid_action_does_not_create_save(self):
        self.assertFalse(TPGame("a").make_move("wrong"))
        self.assertFalse(TPGame.progress_path("a").exists())

    def test_password_attempt_and_return_action(self):
        game = TPGame("a")
        game.make_move("go")
        self.assertFalse(game.make_move("wrong"))
        game = TPGame("a")
        self.assertEqual(game.get_current_state()["playersAttempts"], 1)
        self.assertTrue(game.make_move("back"))
        self.assertEqual(TPGame("a").current_state_id, "start")

    def test_render_and_resume_do_not_increment_visits(self):
        game = TPGame("a")
        game.make_move("go")
        game.tg_display()
        game.get_possible_moves()
        self.assertEqual(game.get_current_state()["playerReach"], 1)
        self.assertEqual(TPGame("a").get_current_state()["playerReach"], 1)

    def test_failed_write_preserves_last_complete_save(self):
        game = TPGame("a")
        game.make_move("go")
        with patch("tp_game.json.dump", side_effect=OSError("disk full")):
            with self.assertRaises(OSError):
                game.make_move("back")
        self.assertEqual(TPGame("a").current_state_id, "gate")
        self.assertFalse(list(Path("saves").glob(".progress-*.tmp")))

    def test_rejects_unsafe_player_path(self):
        with self.assertRaises(ValueError):
            TPGame("../outside")

    def test_cli_keeps_text_clue_when_converter_missing(self):
        Path("images").mkdir()
        Path("images/clue.jpg").touch()
        with patch("tp_game.subprocess.run", side_effect=FileNotFoundError), \
                patch("builtins.print") as output:
            TPGame("a").display()
        output.assert_any_call("start")
        self.assertIn("clue.jpg", str(output.call_args_list))

    def test_cli_reset_then_exit(self):
        with patch("builtins.input", side_effect=["go", "reset", "exit"]), \
                patch("builtins.print"):
            cli_game_loop()
        self.assertFalse(TPGame.progress_path("local_player").exists())

    def mock_bot(self):
        bot = Mock()
        bot.message_handler.side_effect = lambda **kw: lambda handler: handler
        bot.callback_query_handler.side_effect = lambda **kw: lambda handler: handler
        fake = Obj(TeleBot=Mock(return_value=bot))
        types = Obj(InlineKeyboardMarkup=Mock(), InlineKeyboardButton=Obj, ForceReply=Mock())
        with patch.dict(sys.modules, {"telebot": fake, "telebot.types": types}), \
                patch.dict(os.environ, {}, clear=True):
            app = runpy.run_path(str(ROOT / "telebot_game.py"))
        bot.polling.assert_not_called()
        return app, bot

    def test_telegram_reset_removes_only_requesting_player(self):
        app, bot = self.mock_bot()
        cache = app["user_games"]
        for uid in [1, 2]:
            cache[uid] = TPGame(uid)
            cache[uid].make_move("go")
        msg = Obj(from_user=Obj(id=1), chat=Obj(id=1), text="/Delete_TP")
        app["handle_input"](msg)
        app["reset_progress"](msg)
        self.assertNotIn(1, cache)
        self.assertFalse(TPGame.progress_path(1).exists())
        self.assertEqual(TPGame(2).current_state_id, "gate")
        self.assertIn(2, cache)
        bot.message_handler.assert_any_call(commands=["Delete_TP"])

    def test_telegram_resume_and_wrong_answer_keep_input_button(self):
        TPGame(1).make_move("go")
        app, bot = self.mock_bot()
        app["image_to_file_id"]["clue.jpg"] = "mock"
        msg = Obj(from_user=Obj(id=1), chat=Obj(id=1), text="wrong", id=3)
        for handler in ("send_photo_to_group", "handle_input"):
            app[handler](msg)
            controls = bot.send_photo.call_args.kwargs["reply_markup"]
            self.assertIn("ask_input", [c.args[0].callback_data
                                        for c in controls.add.call_args_list])
            controls.reset_mock()
