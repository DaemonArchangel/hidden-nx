#!/usr/bin/env python3
"""Constructor-probe-only shutdown diagnostics; keep guest mappings live."""
import pathlib
import sys

src = pathlib.Path(sys.argv[1])
def replace(path, old, new):
    p = src / path
    text = p.read_text()
    if text.count(old) != 1:
        raise ValueError(f"unexpected anchor {path}: {old[:80]}")
    p.write_text(text.replace(old, new, 1))

replace("Makefile", "APP_TITLE\t:=\tHidden-NX constructor probe",
        "APP_TITLE\t:=\tHidden-NX exit probe")
replace("source/main.c", 'debugPrintf("Hidden-NX constructor probe: no launcher entry\\n");',
        'debugPrintf("Hidden-NX exit probe: constructor validation and native shutdown\\n");')
replace("source/main.c", '''  debugPrintf("INIT PROBE fake TLS begin\\n");
  fake_tls_install();''', '''  void *native_tls = armGetTlsRw();
  debugPrintf("INIT PROBE fake TLS begin\\n");
  fake_tls_install();''')
replace("source/main.c", '''  cpu_boost(0);
  debugPrintf("PROBE EXIT\\n");''', '''  cpu_boost(0);
  debugPrintf("EXIT PROBE clock restored\\n");
  debugPrintf("EXIT PROBE saltynx stop begin\\n");
  saltynx_stop();
  debugPrintf("EXIT PROBE saltynx stop PASS\\n");
  debugPrintf("EXIT PROBE socket cleanup begin rc=0x%x\\n", (unsigned)socket_rc);
  if (R_SUCCEEDED(socket_rc))
    socketExit();
  debugPrintf("EXIT PROBE socket cleanup PASS\\n");
  // No more guest calls on the main thread. Restore exactly its original TPIDR_EL0.
  // Keep fake TLS storage and all guest maps alive: worker lifetimes are not proven.
  armSetTlsRw(native_tls);
  debugPrintf("EXIT PROBE native TLS restored\\n");
  debugPrintf("PROBE EXIT\\n");''')
replace("source/saltynx_exit.c", '#include "saltynx.h"', '#include "saltynx.h"\n#include "util.h"')
replace("source/saltynx_exit.c", '''    saltynx_stop();
    __real___libnx_exit(rc);''', '''    debugPrintf("EXIT PROBE libnx wrapper begin rc=%d\\n", rc);
    saltynx_stop();
    debugPrintf("EXIT PROBE libnx real entry\\n");
    __real___libnx_exit(rc);''')
replace("source/util.c", '''void userAppExit(void) {
  deinitNxLink();
}''', '''void userAppExit(void) {
  debugPrintf("EXIT PROBE userAppExit begin\\n");
  deinitNxLink();
  // nxlink may have closed stdout: use only the still-mounted SD log here.
  FILE *f = fopen(LOG_NAME, "a");
  if (f) {
    fputs("EXIT PROBE userAppExit PASS\\n", f);
    fclose(f);
  }
}''')
replace("source/imports.c", '''  if (thread)
    *thread = (uint64_t)t;''', '''  debugPrintf("EXIT PROBE guest pthread created entry=%p\\n", (void *)entry);
  if (thread)
    *thread = (uint64_t)t;''')
print("Exit probe: explicit SaltyNX/socket cleanup, restore original TLS, trace native exit and guest thread creation; no guest unmap")
