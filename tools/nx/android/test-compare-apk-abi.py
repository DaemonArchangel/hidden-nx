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
    def test_reverse_imports(self):
        engine = {"sha256": "engine", "libraries": [
            {"name": "libengine.so", "exports": ["already"], "imports": ["required", "missing", "already", "host"]},
        ]}
        game = {"sha256": "game", "libraries": [
            {"name": "libclient.so", "exports": ["required", "missing", "already", "host"], "sha256": "c"},
            {"name": "libserver.so", "exports": [], "sha256": "s"},
        ]}
        manifest = {"revision": "test", "modules": ["libengine.so", "libclient.so", "libserver.so"], "host_imports": ["host"]}
        result = audit.compare(engine, game, {}, manifest, {"client": {"required"}, "server": set()})
        reverse = result["reverse_import_audit"]
        self.assertEqual(reverse["counts"], {"candidate_definition_missing": 1, "candidate_definition_present": 1})
        self.assertEqual(reverse["symbols"][0]["symbol"], "missing")
        self.assertEqual(reverse["symbols"][1]["candidate_providers"], ["client"])
        result = audit.compare(engine, game, {}, manifest)
        self.assertEqual(result["reverse_import_audit"]["counts"], {"candidate_visibility_unavailable": 2})
    def test_reference_verification(self):
        def module(name):
            return {"name": name, "sha256": name, "exports": ["CreateInterface"], "relocation_types": ["R_AARCH64_RELATIVE"], "dynamic_tags": ["RELA"]}
        engine = {"sha256": "engine", "libraries": [module("libengine.so")]}
        game = {"sha256": "game", "libraries": [module("libclient.so"), module("libserver.so")]}
        manifest = {"revision": "test", "modules": ["libengine.so", "libclient.so", "libserver.so"]}
        ref = {"wrapper_revision": "test", "engine": {"sha256": "engine", "arm64_modules": 1}, "game": {"sha256": "game", "arm64_modules": 2}, "replacement_modules": {n: {"sha256": n} for n in audit.SIDES.values()}, "expected_loaded_modules": 3, "relocation_types": ["R_AARCH64_RELATIVE"]}
        self.assertEqual(audit.verify_reference(engine, game, manifest, ref)["loaded_modules"], 3)
        engine["libraries"][0]["dynamic_tags"].append("ANDROID_RELA")
        with self.assertRaises(ValueError):
            audit.verify_reference(engine, game, manifest, ref)
        engine["libraries"][0]["dynamic_tags"].pop()
        game["sha256"] = "wrong"
        with self.assertRaises(ValueError):
            audit.verify_reference(engine, game, manifest, ref)
    def test_bad_nm(self):
        with self.assertRaises(ValueError):
            audit.nm_names(" T defined\n")

if __name__ == "__main__":
    unittest.main()
