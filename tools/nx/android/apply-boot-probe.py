#!/usr/bin/env python3
"""Enter the real Android launcher after the hardware-validated init sequence."""
import os
import pathlib
import re
import sys

src = pathlib.Path(sys.argv[1])
revision = os.environ.get("GITHUB_SHA", "development")
if not re.fullmatch(r"[0-9a-f]{40}|development", revision):
    raise SystemExit("invalid build revision")

def replace(path, old, new):
    p = src / path
    text = p.read_text()
    if text.count(old) != 1:
        raise ValueError(f"unexpected anchor {path}: {old[:80]}")
    p.write_text(text.replace(old, new, 1))

replace("Makefile", "APP_TITLE\t:=\tHidden-NX constructor probe",
        "APP_TITLE\t:=\tHidden-NX boot probe")
replace("source/main.c", 'debugPrintf("Hidden-NX constructor probe: no launcher entry\\n");',
        'debugPrintf("Hidden-NX boot probe ' + revision + '\\n");')
replace("source/main.c", 'fatal_error("Constructor probe refused: %u unresolved imports", missing_total);',
        'fatal_error("Boot probe refused: %u unresolved imports", missing_total);')
replace("source/main.c", '''  debugPrintf("INIT PROBE fake TLS begin\\n");
  fake_tls_install();''', '''  void *native_tls = armGetTlsRw();
  debugPrintf("INIT PROBE fake TLS begin\\n");
  fake_tls_install();''')
replace("source/main.c", '''  load_modules();
  cpu_boost(0);
  debugPrintf("PROBE EXIT\\n");''', '''  load_modules();
  so_module *launcher = so_find_module("liblauncher.so");
  if (!launcher)
    fatal_error("liblauncher.so did not load");
  debugPrintf("BOOT PROBE setArgs begin\\n");
  setup_game_environment(launcher);
  debugPrintf("BOOT PROBE setArgs PASS\\n");
  int (* LauncherMainAndroid)(int argc, char **argv) =
      (void *)so_find_addr_rx(launcher, "LauncherMainAndroid");
  start_clock_thread();
  // Preserve the donor launcher identity; -game hidden2013 selects the mod.
  static char *fake_argv[] = { "cstrike_linux", NULL };
  debugPrintf("BOOT PROBE LauncherMainAndroid begin address=%p\\n", (void *)LauncherMainAndroid);
  const int ret = LauncherMainAndroid(1, fake_argv);
  debugPrintf("BOOT PROBE LauncherMainAndroid returned %d\\n", ret);

  // Normal launcher return only. Guest exit()/fatal paths still use donor behavior.
  stop_clock_thread();
  cpu_boost(0);
  saltynx_stop();
  if (R_SUCCEEDED(socket_rc))
    socketExit();
  armSetTlsRw(native_tls);
  debugPrintf("BOOT PROBE native exit begin\\n");''')
# Explicitly label this diagnostic; -insecure alone is not a network isolation boundary.
replace("source/main.c", '  append_arg(cmdline, sizeof(cmdline), config.gamedir);',
        '''  append_arg(cmdline, sizeof(cmdline), config.gamedir);
  append_arg(cmdline, sizeof(cmdline), "-hiddennx-offline-probe");
  append_arg(cmdline, sizeof(cmdline), "-insecure");''')
replace("source/main.c", 'static void *clock_thread(void *arg) {', '''static pthread_t boot_clock_thread;
static int boot_clock_started;
static int boot_clock_stop;

static void *clock_thread(void *arg) {''')
replace("source/main.c", '''  int boosted = 1;

  for (;;) {
    svcSleepThread(250000000ll);''', '''  int boosted = 1;

  while (!__atomic_load_n(&boot_clock_stop, __ATOMIC_ACQUIRE)) {
    svcSleepThread(250000000ll);
    if (__atomic_load_n(&boot_clock_stop, __ATOMIC_ACQUIRE))
      break;''')
replace("source/main.c", '''static void start_clock_thread(void) {
  pthread_t t;
  pthread_attr_t at;
  pthread_attr_init(&at);
  pthread_attr_setstacksize(&at, 128 * 1024);
  pthread_create(&t, &at, clock_thread, NULL);
  pthread_attr_destroy(&at);
}''', '''static void start_clock_thread(void) {
  pthread_attr_t at;
  pthread_attr_init(&at);
  pthread_attr_setstacksize(&at, 128 * 1024);
  const int rc = pthread_create(&boot_clock_thread, &at, clock_thread, NULL);
  pthread_attr_destroy(&at);
  boot_clock_started = rc == 0;
  debugPrintf("BOOT PROBE clock worker rc=%d\\n", rc);
  if (rc)
    cpu_boost(0);
}

static void stop_clock_thread(void) {
  if (!boot_clock_started)
    return;
  __atomic_store_n(&boot_clock_stop, 1, __ATOMIC_RELEASE);
  const int rc = pthread_join(boot_clock_thread, NULL);
  debugPrintf("BOOT PROBE clock worker join rc=%d\\n", rc);
  boot_clock_started = 0;
}''')
replace("source/imports.c", '''  fake_tls_install();
  return start.func(start.arg);
}''', '''  fake_tls_install();
  debugPrintf("BOOT PROBE guest worker begin entry=%p\\n", (void *)start.func);
  void *result = start.func(start.arg);
  debugPrintf("BOOT PROBE guest worker returned entry=%p\\n", (void *)start.func);
  return result;
}''')
replace("source/imports.c", '''  if (thread)
    *thread = (uint64_t)t;''', '''  debugPrintf("BOOT PROBE guest pthread created entry=%p\\n", (void *)entry);
  if (thread)
    *thread = (uint64_t)t;''')
replace("source/imports.c", '''  ++sdl_swap_count;
  apply_display_pass(window);
  gyro_frame();
  SDL_GL_SwapWindow(window);''', '''  ++sdl_swap_count;
  apply_display_pass(window);
  gyro_frame();
  SDL_GL_SwapWindow(window);
  if (sdl_swap_count == 1)
    debugPrintf("BOOT PROBE first SDL GL swap returned\\n");''')
print("Boot probe: full data gate, strict relocation and constructor checkpoints, setArgs and launcher entry, worker lifecycle, first SDL swap")
