#!/usr/bin/env python3
"""Hidden-specific startup probe overlay; keep the pinned CSS donor intact."""
import pathlib
import sys

src = pathlib.Path(sys.argv[1])
def replace(path, old, new):
    p = src / path
    text = p.read_text()
    if text.count(old) != 1:
        raise ValueError(f"unexpected anchor {path}: {old[:80]}")
    p.write_text(text.replace(old, new, 1))

replace("source/config.h", '#define DEFAULT_INSTALL_ROOT "/switch/css_nx"',
        '#define DEFAULT_INSTALL_ROOT "/switch/hidden_nx"')
replace("source/config.c",
        'strlcpy_(config.gamedir, "cstrike", sizeof(config.gamedir)); // fixed: cstrike-only port',
        'strlcpy_(config.gamedir, "hidden2013", sizeof(config.gamedir)); // fixed Hidden game directory')
replace("source/config.h", "#define DEBUG_LOG 0", "#define DEBUG_LOG 1")
replace("source/main.c", '"cstrike/gameinfo.txt"', '"hidden2013/gameinfo.txt"')
replace("source/main.c", '"cstrike/steam.inf"', '"hidden2013/steam.inf"')
replace("source/main.c", '    if (stat(files[i], &st) < 0)',
        '    if (stat(files[i], &st) < 0 || !S_ISREG(st.st_mode) || st.st_size <= 0)')
replace("source/main.c", '''  }
}

static void load_modules(void) {''', '''  }
  const char *dirs[] = {
    "hidden2013/legacy/maps", "hidden2013/legacy/models",
    "hidden2013/legacy/materials", "hidden2013/legacy/sound", "hl2", "hl2mp"
  };
  for (unsigned i = 0; i < sizeof(dirs) / sizeof(*dirs); ++i) {
    if (stat(dirs[i], &st) < 0 || !S_ISDIR(st.st_mode))
      fatal_error("Missing directory\\n%s/%s\\nSee Hidden-NX installation instructions.", config.install_root, dirs[i]);
  }
  for (unsigned i = 0; i < NUM_MODULES; ++i) {
    char path[512];
    snprintf(path, sizeof(path), "lib/%s", module_names[i]);
    if (stat(path, &st) < 0 || !S_ISREG(st.st_mode) || st.st_size <= 0)
      fatal_error("Missing engine module\\n%s/%s", config.install_root, path);
  }
  debugPrintf("Hidden-NX startup data presence checks passed\\n");
}

static void load_modules(void) {''')
replace("source/main.c", '  return !strcmp(arg, "+joystick") ||',
        '  return !strcmp(arg, "-game") || !strcmp(arg, "+joystick") ||')
replace("source/main.c", '''  chdir(config.install_root);

  check_data();''', '''  if (chdir(config.install_root) != 0)
    fatal_error("Cannot open Hidden-NX install root\\n%s", config.install_root);

  check_data();''')
# Retain donor launcher argv[0] as a compatibility token until its behavior is
# established; real game selection is -game hidden2013 via setArgs.
replace("source/main.c", '  static char *fake_argv[] = { "cstrike_linux", NULL };',
        '  // Android donor launcher identity retained; -game selects Hidden.\n  static char *fake_argv[] = { "cstrike_linux", NULL };')
replace("Makefile", "APP_TITLE\t:=\tCounter-Strike: Source", "APP_TITLE\t:=\tHidden-NX (development)")
print("Hidden-NX startup overlay: fixed hidden2013, separate SD root, all-module checks, verbose logging")
