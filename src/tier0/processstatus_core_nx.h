// Parse the guest-visible process status, not a native Horizon debug handle.
#pragma once
#include <stddef.h>
namespace hidden_nx_process
{
enum class TraceStatus { Unknown, Untraced, Traced };
inline TraceStatus ParseTraceStatus(const char *data, size_t size)
{
    if (!data) return TraceStatus::Unknown;
    constexpr char key[] = "TracerPid:";
    size_t offset = 0;
    bool found = false;
    TraceStatus result = TraceStatus::Unknown;
    while (offset < size)
    {
        size_t end = offset;
        while (end < size && data[end] != '\n') ++end;
        // Only parse complete lines: a truncated numeric field is ambiguous.
        if (end == size) break;
        size_t n = 0;
        while (n < sizeof(key)-1 && offset+n < end && data[offset+n] == key[n]) ++n;
        if (n == sizeof(key)-1)
        {
            if (found) return TraceStatus::Unknown;
            found = true;
            size_t pos = offset+n;
            while (pos < end && (data[pos] == ' ' || data[pos] == '\t')) ++pos;
            bool digits = false, positive = false;
            while (pos < end && data[pos] >= '0' && data[pos] <= '9')
            {
                digits = true;
                positive |= data[pos++] != '0';
            }
            while (pos < end && (data[pos] == ' ' || data[pos] == '\t' || data[pos] == '\r')) ++pos;
            if (!digits || pos != end) return TraceStatus::Unknown;
            result = positive ? TraceStatus::Traced : TraceStatus::Untraced;
        }
        offset = end+1;
    }
    return result;
}
}
