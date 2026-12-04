// Checked bounds for the PC VTF 7.x decoder on memory-constrained ARM64.
#pragma once
#include <stdint.h>
#include <limits.h>
namespace hidden_nx_vtf
{
// The donor reuse heuristic multiplies the requested size by 16 in int.
// Cap each texture allocation below that overflow boundary.
constexpr uint64_t MaxAllocation = INT_MAX / 16;
inline bool Range(uint64_t offset, uint64_t length, uint64_t end)
{
    return offset <= end && length <= end - offset;
}
inline bool ValidResource(int length, int remaining)
{
    return length >= 0 && remaining >= 0 && uint64_t(length) <= MaxAllocation &&
        Range(0, uint64_t(length), uint64_t(remaining));
}
inline bool ValidOffset(uint64_t offset, int headerSize, int end, bool headerOnly)
{
    return headerSize >= 0 && offset >= uint64_t(headerSize) &&
        offset <= INT_MAX && (headerOnly || (end >= 0 && offset <= uint64_t(end)));
}
inline unsigned MipCount(unsigned w, unsigned h, unsigned d)
{
    if (!w || !h || !d) return 0;
    unsigned count = 1;
    while (w > 1 || h > 1 || d > 1) {
        w = w > 1 ? w/2 : 1; h = h > 1 ? h/2 : 1; d = d > 1 ? d/2 : 1;
        ++count;
    }
    return count;
}
inline bool TextureBytes(unsigned w, unsigned h, unsigned d, unsigned frames,
                         unsigned faces, unsigned bytes, bool compressed,
                         unsigned storedMips, int skip, uint64_t &result)
{
    const unsigned mips = MipCount(w,h,d);
    if (!mips || w > 65535 || h > 65535 || d > 65535 ||
        !frames || frames > 65535 || (faces != 1 && faces != 6) ||
        !storedMips || storedMips > mips || skip < 0 ||
        unsigned(skip) >= storedMips || !bytes || bytes > 16)
        return false;
    uint64_t total = 0;
    for (unsigned i=0; i<mips; ++i) {
        uint64_t level;
        if (compressed) {
            // Match the donor block sizing rules; reject misaligned blocks.
            if ((w>4 && w%4) || (h>4 && h%4) || (d>4 && d%4) ||
                (bytes != 8 && bytes != 16)) return false;
            level = uint64_t(w<4?1:w/4) * (h<4?1:h/4) * (d>1&&d<4?4:d) * bytes;
        } else {
            level = uint64_t(w)*h*d*bytes;
        }
        if (level > MaxAllocation || level > (MaxAllocation-total)/frames/faces)
            return false;
        total += level*frames*faces;
        w = w>1?w/2:1; h = h>1?h/2:1; d = d>1?d/2:1;
    }
    result = total;
    return true;
}
}
