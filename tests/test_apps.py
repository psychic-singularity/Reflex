import unittest
from unittest.mock import patch

from apps import arithmetic, perform, resolve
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
