import importlib.util
import pathlib
import unittest

spec = importlib.util.spec_from_file_location("blockers", pathlib.Path(__file__).with_name("classify-link-blockers.py"))
mod = importlib.util.module_from_spec(spec)
spec.loader.exec_module(mod)

class TestBlockers(unittest.TestCase):
    baseline = {"known_undefined": ["Known", "Other"], "max_raw_undefined": 2}
    driver = "\nclang++: error: linker command failed with exit code 1 (use -v to see invocation)\n"
    def check(self, log, raw="x\n", driver=True):
        return mod.classify(log + (self.driver if driver else ""), raw, self.baseline)[0]
    def test_known(self):
        self.assertEqual(self.check(mod.PREFIX + "Known"), [])
    def test_new(self):
        self.assertTrue(self.check(mod.PREFIX + "New"))
    def test_new_error(self):
        self.assertTrue(self.check(mod.PREFIX + "Known\nld.lld: error: duplicate symbol: Other"))
    def test_raw_increase(self):
        self.assertTrue(self.check(mod.PREFIX + "Known", "x\ny\nz\n"))
    def test_exact_raw_inventory(self):
        baseline = dict(self.baseline, reviewed_raw_undefined=["x", "pthread_key_create"])
        log = mod.PREFIX + "Known" + self.driver
        self.assertEqual(mod.classify(log, "x\npthread_key_create\n", baseline)[0], [])
        self.assertEqual(mod.classify(log, "x\n", baseline)[0], [])
        self.assertIn("new raw undefined names: y", mod.classify(log, "y\n", baseline)[0])
        self.assertTrue(mod.classify(mod.PREFIX + "New" + self.driver, "x\n", baseline)[0])
    def test_unknown_failure(self):
        self.assertTrue(self.check("compiler stopped"))
        self.assertTrue(self.check(mod.PREFIX + "Known", driver=False))

if __name__ == "__main__":
    unittest.main()
