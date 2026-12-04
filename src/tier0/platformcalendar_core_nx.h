// Calendar conversion shared by Android ARM64 and the host regression.
#pragma once
#include <stddef.h>
#include <stdint.h>
#include <time.h>

namespace hidden_nx_calendar
{
// Use caller-owned storage, and do not modify it on conversion failure.
// Clear extension fields before invoking the platform provider: some
// POSIX libc implementations only populate the standard calendar fields.
inline struct tm *Convert(const time_t *value, struct tm *result, bool utc)
{
    if (!value || !result)
        return nullptr;
    struct tm converted = {};
    if (!(utc ? gmtime_r(value, &converted) : localtime_r(value, &converted)))
        return nullptr;
    *result = converted;
    return result;
}

// Traditional ctime formatting without an unbounded libc write. The
// caller must supply at least 26 bytes, including the terminating NUL.
inline char *Format(const struct tm &date, char *buffer, size_t capacity)
{
    const int64_t year = int64_t(date.tm_year) + 1900;
    if (!buffer || capacity < 26 || year < 0 || year > 9999 ||
        date.tm_wday < 0 || date.tm_wday > 6 ||
        date.tm_mon < 0 || date.tm_mon > 11 ||
        date.tm_mday < 1 || date.tm_mday > 31 ||
        date.tm_hour < 0 || date.tm_hour > 23 ||
        date.tm_min < 0 || date.tm_min > 59 ||
        date.tm_sec < 0 || date.tm_sec > 60)
        return nullptr;

    constexpr char weekdays[] = "SunMonTueWedThuFriSat";
    constexpr char months[] = "JanFebMarAprMayJunJulAugSepOctNovDec";
    // Fixed-width ASCII output avoids locale and variadic format imports.
    for (unsigned i = 0; i < 3; ++i)
    {
        buffer[i] = weekdays[3 * date.tm_wday + i];
        buffer[4 + i] = months[3 * date.tm_mon + i];
    }
    buffer[3] = buffer[7] = buffer[10] = buffer[19] = ' ';
    buffer[8] = date.tm_mday < 10 ? ' ' : char('0' + date.tm_mday / 10);
    buffer[9] = char('0' + date.tm_mday % 10);
    const auto two = [buffer](unsigned index, int value) {
        buffer[index] = char('0' + value / 10);
        buffer[index + 1] = char('0' + value % 10);
    };
    two(11, date.tm_hour);
    buffer[13] = ':';
    two(14, date.tm_min);
    buffer[16] = ':';
    two(17, date.tm_sec);
    buffer[20] = char('0' + year / 1000);
    buffer[21] = char('0' + year / 100 % 10);
    buffer[22] = char('0' + year / 10 % 10);
    buffer[23] = char('0' + year % 10);
    buffer[24] = '\n';
    buffer[25] = '\0';
    return buffer;
}

inline char *LocalTimeString(const time_t *value, char *buffer, size_t capacity)
{
    if (!buffer || capacity < 26)
        return nullptr;
    struct tm date = {};
    return Convert(value, &date, false) ? Format(date, buffer, capacity) : nullptr;
}
}
