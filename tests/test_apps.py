import unittest
from unittest.mock import patch

from apps import matches_title, arithmetic, perform, resolve
from brain import local


class AppCommands(unittest.IsolatedAsyncioTestCase):
    def test_phrases(self):
        self.assertEqual(local("open calculator"), ("open", "calculator"))
        self.assertEqual(local("close calculator"), ("close", "calculator"))
        self.assertEqual(local("Could you please launch Paint?"), ("open", "paint"))
        for text in ["find 8+7 using calculator", "Find eight plus seven using Calculator"]:
            self.assertEqual(local(text), ("calculate", "calculator", "8+7"))

    def test_no_arbitrary_input(self):
        for expr in ["2+2;exit", "1+foo", "1+2 and press enter", "8+7\nrun"]:
            self.assertIsNone(arithmetic(expr))

    def test_duplicates(self):
        entries = [{"Name":"Example","AppID":"A"}, {"Name":"Example","AppID":"B"}]
        self.assertIsNone(resolve("example", entries))
        self.assertIsNone(resolve("exam", entries))
        self.assertEqual(resolve("example",entries[:1]), ("Example","A"))

    async def test_focus_change(self):
        class Desktop:
            def focus(self):
                return 2
        with patch("apps.installed", return_value=[{"Name":"Example","AppID":"A"}]):
            result = await perform(Desktop(), ("calculate","example","1+2"), 1, True, lambda: True)
            self.assertEqual(result, "Focus changed")
    def test_document_title(self):
        self.assertTrue(matches_title("Untitled – Paint", "Paint"))
        self.assertTrue(matches_title("Example - Notes", "Notes"))
        self.assertFalse(matches_title("Notes - Browser", "Notes"))
        self.assertFalse(matches_title("Notes tutorial", "Notes"))

    def test_spoken_names(self):
        entries = [{"Name": "NotePad", "AppID": "A"}, {"Name": "First Browser", "AppID": "B"}]
        self.assertEqual(resolve("note pad", entries), ("NotePad", "A"))
        self.assertEqual(resolve("browser", entries), ("First Browser", "B"))
        entries.append({"Name": "Other Browser", "AppID": "C"})
        self.assertIsNone(resolve("browser", entries))
        self.assertIsNone(resolve("brow", entries))

    async def test_restore_without_relaunch(self):
        from unittest.mock import AsyncMock, Mock
        from apps import activate
        desktop = Mock()
        desktop.focus.side_effect = [1, 1, 2]
        desktop.accessibility.focus_window = AsyncMock()
        with patch("apps.find_window", return_value=2), patch("apps.request_focus") as focus, \
             patch("apps.foreground", return_value=True), patch("apps.os.startfile") as launch, \
             patch("apps.ctypes.windll.user32.IsIconic", return_value=False):
            self.assertEqual(await activate(desktop, "Example", "A", lambda: True), 2)
            focus.assert_called_once_with(2)
            desktop.accessibility.focus_window.assert_awaited_once()
            launch.assert_not_called()

    async def test_denied_focus_is_not_success(self):
        from unittest.mock import AsyncMock, Mock
        from apps import activate
        desktop = Mock()
        desktop.focus.return_value = 1
        desktop.accessibility.focus_window = AsyncMock()
        with patch("apps.find_window", return_value=2), patch("apps.request_focus"), \
             patch("apps.os.startfile") as launch:
            self.assertIsNone(await activate(desktop, "Example", "A", lambda: True))
            launch.assert_not_called()

    async def test_cancel_during_window_search(self):
        from unittest.mock import Mock
        from apps import activate
        with patch("apps.find_window", return_value=None), patch("apps.os.startfile") as launch:
            self.assertIsNone(await activate(Mock(), "Example", "A", Mock(side_effect=[True,False])))
            launch.assert_not_called()
