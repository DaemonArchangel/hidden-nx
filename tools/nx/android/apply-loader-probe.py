#!/usr/bin/env python3
"""Diagnostic-only native loader: map real modules, never execute constructors."""
import pathlib
import sys

src = pathlib.Path(sys.argv[1])
def replace(path, old, new):
    p = src / path
    text = p.read_text()
    if text.count(old) != 1:
        raise ValueError(f"unexpected anchor {path}: {old[:80]}")
    p.write_text(text.replace(old, new, 1))

# This follows the Hidden launcher overlay, not the untouched CSS build.
replace("Makefile", "APP_TITLE\t:=\tHidden-NX (development)",
        "APP_TITLE\t:=\tHidden-NX loader probe")
# Do not require gameplay data for a non-executing loader experiment.
# Boot uses the validated loader but retains the full data gate.
if sys.argv[2:] not in ([], ["--game-data"]):
    raise SystemExit("unexpected loader probe option")
p = src / "source/main.c"
s = p.read_text()
start = s.index("static int check_required_path(")
end = s.index("static void load_modules(void) {", start)
s = s[:start] + '''static void check_data(void) {
  struct stat st;
  for (unsigned i = 0; i < NUM_MODULES; ++i) {
    char path[512];
    snprintf(path, sizeof(path), "lib/%s", module_names[i]);
    if (stat(path, &st) < 0 || !S_ISREG(st.st_mode) || st.st_size <= 0)
      fatal_error("Missing engine module\\n%s/%s", config.install_root, path);
  }
  debugPrintf("PROBE data presence PASS: %u modules\\n", (unsigned)NUM_MODULES);
}

''' + s[end:]
if not sys.argv[2:]:
    p.write_text(s)

replace("source/so_util.c", '''  if (missing)
    debugPrintf("%s: %d unresolved imports\\n", mod->name, missing);

  return 0;
}''', '''  if (missing)
    debugPrintf("%s: %d unresolved imports\\n", mod->name, missing);

  return missing;
}''')
replace("source/main.c", 'static void load_modules(void) {', 'static void load_modules(void) {\n  unsigned missing_total = 0;\n  unsigned missing_game = 0;')
replace("source/main.c", '''    const int res = so_load(&modules[i], path, base, remaining);''',
        '''    debugPrintf("PROBE load begin %s remaining=%lu\\n", module_names[i], (unsigned long)remaining);
    const int res = so_load(&modules[i], path, base, remaining);''')
replace("source/main.c", '''    remaining = heap_so_limit - ((uintptr_t)base - (uintptr_t)heap_so_base);''',
        '''    remaining = heap_so_limit - ((uintptr_t)base - (uintptr_t)heap_so_base);
    debugPrintf("PROBE load PASS %s size=%lu\\n", module_names[i], (unsigned long)modules[i].load_size);''')
replace("source/main.c", '''    so_resolve(&modules[i], dynlib_functions, dynlib_numfunctions, 1);''',
        '''    const int missing = so_resolve(&modules[i], dynlib_functions, dynlib_numfunctions, 1);
    missing_total += (unsigned)missing;
    if (!strcmp(module_names[i], "libclient.so") || !strcmp(module_names[i], "libserver.so"))
      missing_game += (unsigned)missing;
    debugPrintf("PROBE resolve %s missing=%d\\n", module_names[i], missing);''')
replace("source/main.c", '''    so_finalize(&modules[i]);
    so_flush_caches(&modules[i]);''',
        '''    debugPrintf("PROBE map begin %s\\n", module_names[i]);
    so_finalize(&modules[i]);
    so_flush_caches(&modules[i]);
    debugPrintf("PROBE map PASS %s\\n", module_names[i]);''')
replace("source/main.c", '''  for (unsigned int i = 0; i < NUM_MODULES; i++) {
    so_execute_init_array(&modules[i]);
    so_free_temp(&modules[i]);
  }''', '''  debugPrintf("PROBE COMPLETE modules=%u missing_game=%u missing_total=%u constructors=0\\n",
              (unsigned)NUM_MODULES, missing_game, missing_total);
  // No foreign code or constructors have executed. Process exit reclaims maps.
''')
replace("source/main.c", '''  check_data();
  set_screen_size();

  fake_tls_install();
  jni_init();
  proc_files_init(config.install_root);

  load_modules();

  so_module *launcher = so_find_module("liblauncher.so");
  if (!launcher)
    fatal_error("liblauncher.so did not load");

  setup_game_environment(launcher);

  int (* LauncherMainAndroid)(int argc, char **argv) =
      (void *)so_find_addr_rx(launcher, "LauncherMainAndroid");

  start_clock_thread();

  // Android donor launcher identity retained; -game selects Hidden.
  static char *fake_argv[] = { "cstrike_linux", NULL };
  const int ret = LauncherMainAndroid(1, fake_argv);
  debugPrintf("LauncherMainAndroid returned %d\\n", ret);''', '''  FILE *probe_log = fopen(LOG_NAME, "w");
  if (!probe_log)
    fatal_error("Cannot create loader probe log");
  fclose(probe_log);
  debugPrintf("Hidden-NX loader-only probe: no guest execution\\n");
  check_data();
  load_modules();
  cpu_boost(0);
  debugPrintf("PROBE EXIT\\n");''')
print("Loader probe overlay: real map/relocate only, no foreign constructors or launcher entry")
