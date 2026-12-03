#pragma once
// Narrow, allocation-free replacement for the four legacy UCS-2 iconv
// conversions in Tier1. Android API 24 has no public iconv functions.
// This is not a general iconv implementation and must not be exported.
#include <stddef.h>
#include <stdint.h>
#include <string.h>
#include <errno.h>

namespace hidden_nx_unicode {
enum Encoding { UCS2 = 1, UTF32 = 2, UTF8 = 3 };
using Descriptor = int;
inline int encoding(const char* name) {
    if (!strcmp(name, "UCS-2LE")) return UCS2;
    if (!strcmp(name, "UCS-4LE") || !strcmp(name, "UTF-32LE")) return UTF32;
    if (!strcmp(name, "UTF-8")) return UTF8;
    return 0;
}
inline Descriptor open(const char* to, const char* from) {
    const int a = encoding(from), b = encoding(to);
    if ((a == UCS2 && (b == UTF32 || b == UTF8)) ||
        (b == UCS2 && (a == UTF32 || a == UTF8))) return a * 4 + b;
    errno = EINVAL;
    return -1;
}
inline int close(Descriptor) { return 0; }
inline size_t convert(Descriptor cd, char** input, size_t* inleft,
                      char** output, size_t* outleft) {
    const int from = cd / 4, to = cd % 4;
    if (!input || !*input) return 0; // stateless encodings
    while (*inleft) {
        const auto* in = reinterpret_cast<const unsigned char*>(*input);
        uint32_t cp = 0;
        size_t n = 0;
        if (from == UTF8) {
            const unsigned char lead = in[0];
            if (lead < 0x80) { n = 1; cp = lead; }
            else if (lead >= 0xc2 && lead <= 0xdf) { n = 2; cp = lead & 31; }
            else if (lead >= 0xe0 && lead <= 0xef) { n = 3; cp = lead & 15; }
            else if (lead >= 0xf0 && lead <= 0xf4) { n = 4; cp = lead & 7; }
            else { errno = EILSEQ; return size_t(-1); }
            if (*inleft < n) { errno = EINVAL; return size_t(-1); }
            for (size_t i = 1; i < n; ++i) {
                if ((in[i] & 0xc0) != 0x80) { errno = EILSEQ; return size_t(-1); }
                cp = (cp << 6) | (in[i] & 63);
            }
            if ((n == 2 && cp < 0x80) || (n == 3 && cp < 0x800) ||
                (n == 4 && cp < 0x10000)) { errno = EILSEQ; return size_t(-1); }
        } else {
            n = from == UCS2 ? 2 : 4;
            if (*inleft < n) { errno = EINVAL; return size_t(-1); }
            for (size_t i = 0; i < n; ++i) cp |= uint32_t(in[i]) << (8*i);
        }
        // UCS-2 is BMP-only, not UTF-16: never accept a surrogate or silently
        // substitute a character that the destination cannot represent.
        if (cp > 0xffff || (cp >= 0xd800 && cp <= 0xdfff)) {
            errno = EILSEQ; return size_t(-1);
        }
        const size_t m = to == UCS2 ? 2 : to == UTF32 ? 4 :
                         cp < 0x80 ? 1 : cp < 0x800 ? 2 : 3;
        if (*outleft < m) { errno = E2BIG; return size_t(-1); }
        auto* out = reinterpret_cast<unsigned char*>(*output);
        if (to == UTF8) {
            if (m == 1) out[0] = static_cast<unsigned char>(cp);
            if (m == 2) { out[0] = 0xc0 | (cp >> 6); out[1] = 0x80 | (cp & 63); }
            if (m == 3) {
                out[0] = 0xe0 | (cp >> 12); out[1] = 0x80 | ((cp >> 6) & 63);
                out[2] = 0x80 | (cp & 63);
            }
        } else {
            for (size_t i = 0; i < m; ++i) out[i] = static_cast<unsigned char>(cp >> (8*i));
        }
        *input += n; *inleft -= n;
        *output += m; *outleft -= m;
    }
    return 0;
}
}
