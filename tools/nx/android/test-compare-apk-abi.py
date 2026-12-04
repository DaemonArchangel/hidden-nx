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
    def test_shared_ownership_order_and_collision(self):
        def mod(name, exports, imports=()):
            return {"name": name, "exports": exports, "imports": list(imports), "sha256": name}
        engine = {"sha256": "e", "libraries": [
            mod("libtier0.so", ["g_pMemAlloc", "CommandLine_Tier0"]),
            mod("libengine.so", ["g_pMemAlloc"], ["KeyValuesSystem"]),
        ]}
        game = {"sha256": "g", "libraries": [
            mod("libclient.so", ["KeyValuesSystem"]), mod("libserver.so", []),
        ]}
        manifest = {"revision": "test", "modules": ["libtier0.so", "libengine.so", "libclient.so", "libserver.so"],
                    "host_imports": ["CommandLine_Tier0"]}
        unresolved = {"client": {"CommandLine_Tier0": "U", "g_pThreadPool": "U"},
                      "server": {"g_pMemAlloc": "U"}}
        def rows(visible):
            return {r["symbol"]: r for r in audit.compare(engine, game, unresolved, manifest, visible)["shared_service_ownership_audit"]}
        result = rows({"client": {"g_pMemAlloc"}, "server": set()})
        allocator = result["g_pMemAlloc"]
        self.assertEqual(allocator["external_providers"], ["libtier0.so", "libengine.so"])
        self.assertEqual(allocator["provisional_lookup_for_candidate_imports"], {"server": "libtier0.so"})
        self.assertIn("possible_split_ownership", allocator["review_flags"])
        self.assertIn("multiple_external_providers", allocator["review_flags"])
        self.assertEqual(result["CommandLine_Tier0"]["provisional_lookup_for_candidate_imports"], {"client": "wrapper_host_table"})
        self.assertIn("no_exact_provider_in_inventory", result["g_pThreadPool"]["review_flags"])
        self.assertIn("original_game_provider_not_retained", result["KeyValuesSystem"]["review_flags"])
        self.assertEqual(result["KeyValuesSystem"]["external_importers"], ["libengine.so"])
        partial = rows({"client": set(), "server": None})
        self.assertIn("candidate_visibility_incomplete", partial["g_pThreadPool"]["review_flags"])
        self.assertNotIn("no_exact_provider_in_inventory", partial["g_pThreadPool"]["review_flags"])
        self.assertIn("original_game_provider_needs_review", partial["KeyValuesSystem"]["review_flags"])
        self.assertEqual(rows({"client": set(), "server": {"g_pThreadPool"}})["g_pThreadPool"]["provisional_lookup_for_candidate_imports"], {"client": "libserver.so"})

    def test_reference_rejects_duplicate_load_order_and_counts(self):
        def mod(name):
            return {"name": name, "sha256": name, "imports": [], "exports": ["CreateInterface"],
                    "relocation_types": [], "dynamic_tags": []}
        engine = {"sha256": "e", "libraries": [mod("libengine.so")]}
        game = {"sha256": "g", "libraries": [mod(n) for n in audit.SIDES.values()]}
        manifest = {"revision": "test", "modules": ["libengine.so", *audit.SIDES.values()]}
        ref = {"wrapper_revision": "test", "engine": {"sha256": "e", "arm64_modules": 1},
               "game": {"sha256": "g", "arm64_modules": 2}, "replacement_modules": {
                   n: {"sha256": n, "imports": 0, "exports": 1} for n in audit.SIDES.values()},
               "expected_loaded_modules": 3, "relocation_types": []}
        audit.verify_reference(engine, game, manifest, ref)
        manifest["modules"].append("libengine.so")
        with self.assertRaises(ValueError):
            audit.verify_reference(engine, game, manifest, ref)
        manifest["modules"].pop()
        game["libraries"][0]["imports"].append("unexpected")
        with self.assertRaises(ValueError):
            audit.verify_reference(engine, game, manifest, ref)


    def test_core_provider_symbol_shapes(self):
        spec = importlib.util.spec_from_file_location("inventory", pathlib.Path(__file__).with_name("inventory-apks.py"))
        inventory = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(inventory)
        symbols = inventory.service_symbols("""
     1: 0000000000000120 8 OBJECT GLOBAL DEFAULT 12 g_pMemAlloc
     2: 0000000000000400 32 FUNC GLOBAL DEFAULT 13 CommandLine_Tier0
     3: 0000000000000200 4 OBJECT GLOBAL DEFAULT 12 g_pThreadPool
     4: 0000000000000300 8 OBJECT GLOBAL HIDDEN 12 KeyValuesSystem
     5: 0000000000000000 0 OBJECT GLOBAL DEFAULT UND g_pMemAlloc
     6: 0000000000000500 8 OBJECT WEAK DEFAULT 12 g_pMemAlloc@@V1
""")
        installed = {"libtier0.so": {"sha256": "fixture", "shared_service_symbols": symbols}}
        def status(name):
            return audit.core_service_provider_evidence(name, ["libtier0.so"], installed)[0]["status"]
        self.assertEqual(status("g_pMemAlloc"), "shape_matches_abi_unverified")
        self.assertEqual(status("CommandLine_Tier0"), "shape_matches_abi_unverified")
        self.assertEqual(status("g_pThreadPool"), "pointer_storage_size_mismatch")
        self.assertEqual(status("KeyValuesSystem"), "nonpublic_definition_review")
        symbols["KeyValuesSystem"][0]["visibility"] = "DEFAULT"
        self.assertEqual(status("KeyValuesSystem"), "symbol_type_mismatch")
        symbols["g_pMemAlloc"].append(dict(symbols["g_pMemAlloc"][0]))
        self.assertEqual(status("g_pMemAlloc"), "missing_or_ambiguous_exact_definition")
        installed["libtier0.so"].pop("shared_service_symbols")
        self.assertEqual(status("g_pMemAlloc"), "metadata_unavailable")


    def test_real_provider_selection_fails_closed(self):
        spec = importlib.util.spec_from_file_location("prepare", pathlib.Path(__file__).with_name("prepare-core-providers.py"))
        prepare = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(prepare)
        def module(name, names):
            return {"name": name, "sha256": name, "soname": [name], "exports": names,
                    "shared_service_symbols": {n: [{"name": n, "section": "12", "binding": "GLOBAL",
                        "visibility": "DEFAULT", "kind": audit.CORE_SERVICE_TYPES[n],
                        "size": 8 if audit.CORE_SERVICE_TYPES[n] == "OBJECT" else 32}] for n in names}}
        engine = {"libraries": [module("libtier0.so", ["g_pMemAlloc", "CommandLine_Tier0"]),
                                module("libvstdlib.so", ["KeyValuesSystem", "g_pThreadPool"])]}
        game = {"libraries": [module(n, []) for n in audit.SIDES.values()]}
        manifest = {"modules": ["libtier0.so", "libvstdlib.so", *audit.SIDES.values()], "host_imports": []}
        unresolved = dict.fromkeys(audit.CORE_SERVICE_TYPES, "U")
        def select():
            return prepare.choose_providers(engine, game, manifest, unresolved, set())
        selected, order = select()
        self.assertEqual(order, ["libtier0.so", "libvstdlib.so"])
        self.assertEqual(set(selected), set(unresolved))
        for field, value in (("size", 4), ("binding", "WEAK"), ("visibility", "HIDDEN"), ("kind", "FUNC")):
            entry = engine["libraries"][0]["shared_service_symbols"]["g_pMemAlloc"][0]
            previous = entry[field]
            entry[field] = value
            with self.assertRaises(ValueError):
                select()
            entry[field] = previous
        for exports, name in ((game["libraries"][0]["exports"], "g_pMemAlloc"),
                              (engine["libraries"][1]["exports"], "g_pMemAlloc"),
                              (engine["libraries"][1]["exports"], "g_pMemAlloc@@V1"),
                              (manifest["host_imports"], "g_pMemAlloc")):
            exports.append(name)
            with self.assertRaises(ValueError):
                select()
            exports.pop()
        engine["libraries"][0]["soname"] = []
        with self.assertRaises(ValueError):
            select()
        engine["libraries"][0]["soname"] = ["libtier0.so"]
        unresolved["g_pMemAlloc"] = "w"
        with self.assertRaises(ValueError):
            select()

    def test_bad_nm(self):
        with self.assertRaises(ValueError):
            audit.nm_names(" T defined\n")

if __name__ == "__main__":
    unittest.main()
