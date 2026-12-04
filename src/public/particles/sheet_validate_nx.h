// Validate a Source sprite sheet before allocating or indexing frame storage.
#pragma once
#include <math.h>

namespace hidden_nx_sheet
{
template <class Reader>
bool Validate(Reader &reader, int maxSequences, int maxFrames, int diskImages)
{
    const int version = reader.GetInt();
    const int sequences = reader.GetInt();
    if (!reader.IsValid() || (version != 0 && version != 1) ||
        sequences <= 0 || sequences > maxSequences || maxSequences > 64)
        return false;
    unsigned long long seen = 0;
    const int images = version ? diskImages : 1;
    for (int seq = 0; seq < sequences; ++seq)
    {
        const int index = reader.GetInt();
        reader.GetInt(); // clamp flag: legacy nonzero means true
        const int frames = reader.GetInt();
        const float total = reader.GetFloat();
        if (!reader.IsValid() || index < 0 || index >= maxSequences ||
            frames <= 0 || frames > maxFrames || !isfinite(total) || total <= 0)
            return false;
        const auto bit = 1ULL << index;
        if (seen & bit)
            return false;
        seen |= bit;
        float elapsed = 0;
        float previous = -1;
        for (int frame = 0; frame < frames; ++frame)
        {
            const float duration = reader.GetFloat();
            const float knot = maxFrames * (elapsed / total);
            if (!reader.IsValid() || !isfinite(duration) || duration <= 0 ||
                !isfinite(knot) || knot <= previous || knot >= maxFrames)
                return false;
            previous = knot;
            elapsed += duration;
            if (!isfinite(elapsed))
                return false;
            for (int image = 0; image < images; ++image)
                for (int coord = 0; coord < 4; ++coord)
                {
                    const float value = reader.GetFloat();
                    if (!reader.IsValid() || !isfinite(value))
                        return false;
                }
        }
    }
    return reader.IsValid();
}
}
