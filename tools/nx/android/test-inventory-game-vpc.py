#!/usr/bin/env python3
"""Regression for VPC continued source lists, including removal and errors."""
import importlib.util
import pathlib
import unittest

script = pathlib.Path(__file__).with_name("inventory-game-vpc.py")
spec = importlib.util.spec_from_file_location("inventory", script)
inventory = importlib.util.module_from_spec(spec)
spec.loader.exec_module(inventory)

class FileLists(unittest.TestCase):
    def test_continuation(self):
        source = '$File "a.cpp" \\\n "b.cpp" \\\n "c.cpp"\n{\n}\n'
        self.assertEqual(list(inventory.file_lines(source, "test")), [
            (1, '$File "a.cpp"'), (2, '$File "b.cpp"'), (3, '$File "c.cpp"'),
            (4, "{"), (5, "}")])
    def test_removal(self):
        self.assertEqual(list(inventory.file_lines('-$File "a.cpp" \\\n "b.cpp"', "test")),
                         [(1, '-$File "a.cpp"'), (2, '-$File "b.cpp"')])
    def test_unsupported(self):
        for source in ['$File "a.cpp" \\', '$File "a.cpp" \\\n "b.cpp" [$WIN32]',
                       '"orphan.cpp"', '$File "a.cpp" [$WIN32] \\']:
            with self.subTest(source=source), self.assertRaises(ValueError):
                list(inventory.file_lines(source, "test"))
    def test_single(self):
        line = '$File "a.cpp" [$POSIX]'
        self.assertEqual(list(inventory.file_lines(line, "test")), [(1, line)])

if __name__ == "__main__":
    unittest.main()
