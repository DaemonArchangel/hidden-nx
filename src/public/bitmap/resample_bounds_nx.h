#pragma once
#include <stdint.h>
#include <limits.h>
#include <math.h>
namespace hidden_nx_resample
{
constexpr uint64_t MaxBytes = 64ULL*1024*1024;
inline bool ImageSize(int w,int h,int d,unsigned bytes)
{
    return w>0 && h>0 && d>0 && bytes>0 &&
        uint64_t(w)<=MaxBytes/bytes/unsigned(h)/unsigned(d);
}
inline bool KernelSize(int w,int h,int d)
{
    return ImageSize(w,h,d,2*sizeof(float));
}
inline bool Gamma(float src,float dst)
{
    return isfinite(src) && isfinite(dst) && src>0 && dst>0;
}
}
