// ARM64 DMX object IDs, using the little-endian Windows GUID byte layout
// that Source's existing binary serialization writes directly.
#pragma once
#include <stddef.h>
#include <stdint.h>
#include <stdlib.h>
#include <string.h>

namespace hidden_nx_id
{
inline bool Space(char c)
{
    return c == ' ' || c == '\t' || c == '\r' || c == '\n' || c == '\v' || c == '\f';
}
inline int Hex(char c)
{
    if (c >= '0' && c <= '9') return c - '0';
    if (c >= 'a' && c <= 'f') return c - 'a' + 10;
    if (c >= 'A' && c <= 'F') return c - 'A' + 10;
    return -1;
}
// Text byte order of GUID Data1/Data2/Data3 differs from its memory order.
inline unsigned StorageIndex(unsigned i)
{
    if (i < 4) return 3 - i;
    if (i < 6) return 9 - i;
    if (i < 8) return 13 - i;
    return i;
}
inline bool Parse(unsigned char *out, const char *text, size_t limit)
{
    if (!out)
        return false;
    memset(out, 0, 16);
    if (!text)
        return false;
    size_t n = 0;
    while (n < limit && text[n])
        ++n;
    while (n && Space(text[n - 1]))
        --n;
    size_t begin = 0;
    while (begin < n && Space(text[begin]))
        ++begin;
    if (n - begin != 36)
        return false;
    unsigned char result[16] = {};
    unsigned cursor = 0;
    for (unsigned i = 0; i < 16; ++i)
    {
        if (i == 4 || i == 6 || i == 8 || i == 10)
            if (text[begin + cursor++] != '-')
                return false;
        const int hi = Hex(text[begin + cursor++]);
        const int lo = Hex(text[begin + cursor++]);
        if (hi < 0 || lo < 0)
            return false;
        result[StorageIndex(i)] = static_cast<unsigned char>(hi * 16 + lo);
    }
    memcpy(out, result, 16);
    return true;
}
inline bool Format(const unsigned char *id, char *out, size_t capacity)
{
    if (!out || !capacity)
        return false;
    out[0] = '\0';
    if (!id || capacity < 37)
        return false;
    constexpr char hex[] = "0123456789abcdef";
    unsigned cursor = 0;
    for (unsigned i = 0; i < 16; ++i)
    {
        if (i == 4 || i == 6 || i == 8 || i == 10)
            out[cursor++] = '-';
        const unsigned b = id[StorageIndex(i)];
        out[cursor++] = hex[b >> 4];
        out[cursor++] = hex[b & 15];
    }
    out[cursor] = '\0';
    return true;
}
inline uint64_t Mix(uint64_t x)
{
    x ^= x >> 30;
    x *= UINT64_C(0xbf58476d1ce4e5b9);
    x ^= x >> 27;
    x *= UINT64_C(0x94d049bb133111eb);
    return x ^ (x >> 31);
}

// Custom UUIDv8-style layout: 60 namespace bits and a 62-bit counter.
// Unique within a generator, not a cryptographic or globally guaranteed UUID.
class Generator
{
public:
    explicit Generator(uint64_t namespaceBits) : namespace_(namespaceBits & ((UINT64_C(1) << 60) - 1)) {}
    void Next(unsigned char *out)
    {
        if (!out)
            abort();
        const uint64_t seq = __atomic_add_fetch(&sequence_, UINT64_C(1), __ATOMIC_RELAXED);
        if (seq >= (UINT64_C(1) << 62))
            abort();
        unsigned char canonical[16];
        for (unsigned i = 0; i < 6; ++i)
            canonical[i] = static_cast<unsigned char>(namespace_ >> (52 - 8 * i));
        canonical[6] = static_cast<unsigned char>(0x80 | ((namespace_ >> 8) & 15));
        canonical[7] = static_cast<unsigned char>(namespace_);
        canonical[8] = static_cast<unsigned char>(0x80 | (seq >> 56));
        for (unsigned i = 9; i < 16; ++i)
            canonical[i] = static_cast<unsigned char>(seq >> (8 * (15 - i)));
        for (unsigned i = 0; i < 16; ++i)
            out[StorageIndex(i)] = canonical[i];
    }
private:
    const uint64_t namespace_;
    uint64_t sequence_ = 0;
};
}
