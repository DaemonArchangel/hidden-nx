#include <elf.h>
#include <stdint.h>
#include <string.h>

/* Only the audited NDK optional capability probe. Never mask a missing strong
 * import, a direct call relocation, an unexpected module or a nonzero addend. */
static inline int hidden_optional_memfd_null(const char *module, const char *name,
    unsigned binding, unsigned kind, unsigned relocation, int64_t addend) {
    return binding == STB_WEAK && (kind == STT_FUNC || kind == STT_NOTYPE) &&
        relocation == R_AARCH64_GLOB_DAT && addend == 0 &&
        strcmp(name, "memfd_create") == 0 &&
        (strcmp(module, "libclient.so") == 0 || strcmp(module, "libserver.so") == 0);
}
