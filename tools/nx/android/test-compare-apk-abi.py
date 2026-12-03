import importlib.util
import pathlib
import unittest

spec = importlib.util.spec_from_file_location("audit", pathlib.Path(__file__).with_name("compare-apk-abi.py"))
audit = importlib.util.module_from_spec(spec)
spec.loader.exec_module(audit)

class TestABI(unittest.TestCase):
    def test_provider_precedence_and_baseline_exclusion(self):
        def module(name, exports):
            return {"name": name, "exports": exports, "sha256": name}
        engine = {"sha256": "engine", "libraries": [module("libtier0.so", ["host", "tier0", "versioned@@V1"]), module("libclient.so", ["old"])]}
        game = {"sha256": "game", "libraries": [module("libclient.so", ["old"]), module("libserver.so", ["other"])]}
        manifest = {"revision": "test", "modules": ["libtier0.so", "libclient.so", "libserver.so"], "host_imports": ["host"]}
        names = audit.nm_names(" U host\n U tier0\n U old\n w other\n U versioned\n")
        row = audit.compare(engine, game, {"client": names}, manifest)["candidate_import_audit"]["client"]
        self.assertEqual(row["counts"], {"wrapper_host_table": 1, "external_engine_export": 1, "not_found_in_external_providers": 2, "versioned_export_review": 1})
        self.assertEqual(row["symbols"]["not_found_in_external_providers"][1]["binding"], "weak")
    def test_bad_nm(self):
        with self.assertRaises(ValueError):
            audit.nm_names(" T defined\n")

if __name__ == "__main__":
    unittest.main()
