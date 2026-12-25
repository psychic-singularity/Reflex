import unittest
from unittest.mock import patch

from apps import matches_title, request, perform, resolve
from brain import normalize_command


class AppCommands(unittest.IsolatedAsyncioTestCase):
    def test_launch_only(self):
        self.assertEqual(request(normalize_command("please launch paint")), ("open","paint"))
        self.assertIsNone(request("close paint"))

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
            result = await perform(Desktop(), ("open","example"), 1, True, lambda: True)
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

    def test_request_focus_attaches_thread_and_detaches(self):
        from unittest.mock import Mock
        import apps
        fake_user = Mock()
        fake_user.IsIconic.return_value = False
        fake_user.GetForegroundWindow.return_value = 111
        fake_user.GetWindowThreadProcessId.return_value = 222
        fake_user.AttachThreadInput.return_value = True
        fake_kernel = Mock()
        fake_kernel.GetCurrentThreadId.return_value = 333
        with patch.object(apps.ctypes.windll, "user32", fake_user), \
             patch.object(apps.ctypes.windll, "kernel32", fake_kernel):
            apps.request_focus(999)
        fake_user.AllowSetForegroundWindow.assert_called_once_with(0xFFFFFFFF)
        fake_user.BringWindowToTop.assert_called_once()
        fake_user.AttachThreadInput.assert_any_call(333, 222, True)
        fake_user.AttachThreadInput.assert_any_call(333, 222, False)
        self.assertEqual(fake_user.SetForegroundWindow.call_count, 2)

    async def test_launch_allows_foreground_transfer(self):
        from unittest.mock import AsyncMock, Mock
        import apps
        fake_user = Mock()
        fake_user.IsIconic.return_value = False
        desktop = Mock()
        desktop.focus.return_value = 2
        desktop.accessibility.focus_window = AsyncMock()
        with patch.object(apps.ctypes.windll, "user32", fake_user), \
             patch("apps.find_window", side_effect=[None, 2]), \
             patch("apps.os.startfile") as launch, \
             patch("apps.foreground", return_value=True):
            self.assertEqual(await apps.activate(desktop, "Example", "A", lambda: True), 2)
        fake_user.AllowSetForegroundWindow.assert_called_once_with(0xFFFFFFFF)
        launch.assert_called_once_with("shell:AppsFolder\\A")
