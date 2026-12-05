#include <assert.h>
#include "optional-memfd.inc"
int main(void) {
    assert(hidden_optional_memfd_null("libclient.so", "memfd_create", STB_WEAK, STT_FUNC, R_AARCH64_GLOB_DAT, 0));
    assert(hidden_optional_memfd_null("libserver.so", "memfd_create", STB_WEAK, STT_NOTYPE, R_AARCH64_GLOB_DAT, 0));
    assert(!hidden_optional_memfd_null("libengine.so", "memfd_create", STB_WEAK, STT_FUNC, R_AARCH64_GLOB_DAT, 0));
    assert(!hidden_optional_memfd_null("libclient.so", "other", STB_WEAK, STT_FUNC, R_AARCH64_GLOB_DAT, 0));
    assert(!hidden_optional_memfd_null("libclient.so", "memfd_create", STB_GLOBAL, STT_FUNC, R_AARCH64_GLOB_DAT, 0));
    assert(!hidden_optional_memfd_null("libclient.so", "memfd_create", STB_WEAK, STT_OBJECT, R_AARCH64_GLOB_DAT, 0));
    assert(!hidden_optional_memfd_null("libclient.so", "memfd_create", STB_WEAK, STT_FUNC, R_AARCH64_JUMP_SLOT, 0));
    assert(!hidden_optional_memfd_null("libclient.so", "memfd_create", STB_WEAK, STT_FUNC, R_AARCH64_GLOB_DAT, 1));
    return 0;
}
