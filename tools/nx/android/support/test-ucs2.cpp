#include "ucs2-iconv.h"
#include <assert.h>
#include <stdio.h>

using namespace hidden_nx_unicode;
static void check(const char* from, const char* to, const char* bytes, size_t n,
                  const char* expected, size_t expected_len) {
    char out[32] = {};
    char* i = const_cast<char*>(bytes);
    char* o = out;
    size_t left = sizeof(out);
    const auto cd = open(to, from);
    assert(cd != -1);
    assert(convert(cd, &i, &n, &o, &left) == 0);
    assert(n == 0 && sizeof(out) - left == expected_len);
    assert(!memcmp(out, expected, expected_len));
    assert(close(cd) == 0);
}
static void reject(const char* from, const char* to, const char* bytes, size_t n,
                   size_t space, int error) {
    char out[8] = {};
    char* i = const_cast<char*>(bytes);
    char* o = out;
    const size_t original_n = n, original_space = space;
    assert(convert(open(to, from), &i, &n, &o, &space) == size_t(-1));
    assert(errno == error && n == original_n && space == original_space && o == out);
}
int main() {
    const char utf8[] = "A\xc3\xa9\xe4\xb8\xad";
    const char ucs2[] = "A\0\xe9\0\x2d\x4e";
    const char utf32[] = "A\0\0\0\xe9\0\0\0\x2d\x4e\0\0";
    check("UTF-8", "UCS-2LE", utf8, 6, ucs2, 6);
    check("UCS-2LE", "UTF-8", ucs2, 6, utf8, 6);
    check("UCS-2LE", "UCS-4LE", ucs2, 6, utf32, 12);
    check("UTF-32LE", "UCS-2LE", utf32, 12, ucs2, 6);
    check("UTF-8", "UCS-2LE", "\0", 1, "\0\0", 2);
    reject("UTF-8", "UCS-2LE", "\xf0\x9f\x98\x80", 4, 8, EILSEQ);
    reject("UTF-8", "UCS-2LE", "\xc0\x80", 2, 8, EILSEQ);
    reject("UTF-8", "UCS-2LE", "\xe4\xb8", 2, 8, EINVAL);
    reject("UTF-8", "UCS-2LE", "A", 1, 1, E2BIG);
    reject("UCS-2LE", "UTF-8", "\0\xd8", 2, 8, EILSEQ);
    reject("UTF-32LE", "UCS-2LE", "\0\0\x01\0", 4, 8, EILSEQ);
    assert(open("unknown", "UTF-8") == -1 && errno == EINVAL);
    puts("UCS-2 conversion regression PASS");
}
