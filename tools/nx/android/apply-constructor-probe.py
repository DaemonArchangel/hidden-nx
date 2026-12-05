#!/usr/bin/env python3
"""Second hardware probe: execute init arrays, never enter the game launcher."""
import pathlib
import sys

src = pathlib.Path(sys.argv[1])
def replace(path, old, new):
    p = src / path
    text = p.read_text()
    if text.count(old) != 1:
        raise ValueError(f"unexpected anchor {path}: {old[:80]}")
    p.write_text(text.replace(old, new, 1))

replace("Makefile", "APP_TITLE\t:=\tHidden-NX loader probe",
        "APP_TITLE\t:=\tHidden-NX constructor probe")
replace("source/main.c", 'debugPrintf("Hidden-NX loader-only probe: no guest execution\\n");',
        'debugPrintf("Hidden-NX constructor probe: no launcher entry\\n");')
replace("source/main.c", '''  check_data();
  load_modules();
  cpu_boost(0);''', '''  check_data();
  set_screen_size();
  debugPrintf("INIT PROBE fake TLS begin\\n");
  fake_tls_install();
  debugPrintf("INIT PROBE fake TLS PASS\\n");
  jni_init();
  debugPrintf("INIT PROBE JNI PASS\\n");
  proc_files_init(config.install_root);
  debugPrintf("INIT PROBE proc files PASS\\n");
  load_modules();
  cpu_boost(0);''')
replace("source/main.c", '''  // pass 3: map as code, then run initializers in dependency order''',
        '''  if (missing_total != 0) {
    cpu_boost(0);
    fatal_error("Constructor probe refused: %u unresolved imports", missing_total);
  }
  // pass 3: map as code, then run initializers in dependency order''')
replace("source/main.c", '''  debugPrintf("PROBE COMPLETE modules=%u missing_game=%u missing_total=%u constructors=0\\n",
              (unsigned)NUM_MODULES, missing_game, missing_total);
  // No foreign code or constructors have executed. Process exit reclaims maps.''',
        '''  debugPrintf("INIT PROBE loader PASS modules=%u missing_game=%u missing_total=%u\\n",
              (unsigned)NUM_MODULES, missing_game, missing_total);
  unsigned initialized = 0;
  for (unsigned i = 0; i < NUM_MODULES; ++i) {
    debugPrintf("INIT PROBE module begin %s\\n", module_names[i]);
    so_execute_init_array(&modules[i]);
    debugPrintf("INIT PROBE module PASS %s\\n", module_names[i]);
    so_free_temp(&modules[i]);
    ++initialized;
  }
  debugPrintf("INIT PROBE COMPLETE modules=%u launcher_entered=0\\n", initialized);
  // Keep all executable mappings until process exit, as in donor startup.''')
replace("source/so_util.c", '''    if (mod->init_array[i])
      mod->init_array[i]();''', '''    if (mod->init_array[i]) {
      debugPrintf("INIT PROBE ctor begin %s index=%d/%d address=%p relative=0x%lx\\n",
                  mod->name, i, mod->num_init, (void *)mod->init_array[i],
                  (unsigned long)((uintptr_t)mod->init_array[i] - (uintptr_t)mod->load_virtbase));
      mod->init_array[i]();
      debugPrintf("INIT PROBE ctor PASS %s index=%d\\n", mod->name, i);
    }''')
print("Constructor probe overlay: TLS/JNI/proc initialization, strict unresolved gate, checkpoint each init-array call; no LauncherMainAndroid entry")
