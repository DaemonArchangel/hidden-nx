// Scalar reference path for ARM64 particle render-list generation.
#pragma once
#include <math.h>
namespace hidden_nx_renderlist
{
inline float DistanceKey(float dx, float dy, float dz, float bias)
{
    float distance = dx*dx + dy*dy + dz*dz;
    if (!isfinite(distance))
        return 0;
    if (bias != 0 && distance > 0 && isfinite(bias))
    {
        const float shifted = sqrtf(distance) + bias;
        distance = shifted * shifted;
    }
    return isfinite(distance) ? distance : 0;
}
inline unsigned Alpha(float alpha, float alternate, bool visible, float visibility)
{
    float value = alpha * alternate;
    if (visible) value *= visibility;
    if (!isfinite(value) || value <= 0) return 0;
    if (value >= 1) return 255;
    return static_cast<unsigned>(value * 255.0f + 0.5f);
}
inline float Radius(float radius, bool visible, float visibility)
{
    if (visible) radius *= visibility;
    return isfinite(radius) && radius > 0 ? radius : 0;
}
template<class Record>
struct Less
{
    bool LessThan(const Record &a, const Record &b) const
    {
        return a.m_flSortKey < b.m_flSortKey ||
              (a.m_flSortKey == b.m_flSortKey && a.m_nIndex < b.m_nIndex);
    }
    bool operator()(const Record &a, const Record &b) const { return LessThan(a,b); }
};
}
