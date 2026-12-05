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
# Replace the complete donor data check, retaining all mandatory dependencies.
# Report every known absent prerequisite in a single launch.
p = src / "source/main.c"
text = p.read_text()
start = text.index("static void check_data(void) {")
end = text.index("static void load_modules(void) {", start)
text = text[:start] + '''static int check_required_path(const char *path, int directory) {
  struct stat st;
  if (stat(path, &st) == 0 &&
      (directory ? S_ISDIR(st.st_mode) : S_ISREG(st.st_mode) && st.st_size > 0))
    return 0;
  debugPrintf("DATA MISSING %s/%s (%s required)\\n", config.install_root, path,
              directory ? "directory" : "nonempty file");
  return 1;
}

static void check_data(void) {
  const char *files[] = {
    "assets/extras_dir.vpk", "files/dejavusans.ttf",
    "hidden2013/gameinfo.txt", "hidden2013/steam.inf",
    "platform/platform_misc_dir.vpk", "platform/platform_misc_000.vpk",
    "hl2/hl2_misc_dir.vpk", "hl2/hl2_textures_dir.vpk",
    "hl2/hl2_sound_misc_dir.vpk", "hl2/hl2_sound_vo_english_dir.vpk",
    "hl2mp/hl2mp_pak_dir.vpk"
  };
  const char *dirs[] = {
    "hidden2013/legacy/maps", "hidden2013/legacy/models",
    "hidden2013/legacy/materials", "hidden2013/legacy/sound", "hl2", "hl2mp", "platform"
  };
  unsigned missing = 0;
  for (unsigned i = 0; i < sizeof(files) / sizeof(*files); ++i)
    missing += check_required_path(files[i], 0);
  for (unsigned i = 0; i < sizeof(dirs) / sizeof(*dirs); ++i)
    missing += check_required_path(dirs[i], 1);
  for (unsigned i = 0; i < NUM_MODULES; ++i) {
    char path[512];
    snprintf(path, sizeof(path), "lib/%s", module_names[i]);
    missing += check_required_path(path, 0);
  }
  debugPrintf("DATA CHECK missing=%u\\n", missing);
  if (missing)
    fatal_error("Missing %u required files or folders.\\nSee debug.log for the complete list.", missing);
  debugPrintf("Hidden-NX startup data presence checks passed\\n");
}

''' + text[end:]
p.write_text(text)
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
