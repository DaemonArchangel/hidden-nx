// Calendar conversion shared by Android ARM64 and the host regression.
#pragma once
#include <stddef.h>
#include <stdint.h>
#include <time.h>
#include <limits.h>
#include <errno.h>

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

// Gregorian civil-date arithmetic. Split into 400-year eras so negative
// years and pre-epoch timestamps follow the same normalization rules.
// Inputs originate in int-sized struct tm fields; all intermediates fit
// signed 64 bits, including the seconds product.
inline int64_t FloorDiv(int64_t n, int64_t d)
{
    const int64_t q = n / d;
    return q - (n % d < 0);
}
inline int64_t DaysFromCivil(int64_t year, int64_t month, int64_t day)
{
    year -= month <= 2;
    const int64_t era = FloorDiv(year, 400);
    const int64_t yoe = year - era * 400;
    const int64_t doy = (153 * (month + (month > 2 ? -3 : 9)) + 2) / 5 + day - 1;
    const int64_t doe = yoe * 365 + yoe / 4 - yoe / 100 + doy;
    return era * 146097 + doe - 719468;
}

// Equivalent to POSIX timegm for a signed 64-bit time_t. The pinned
// wrapper's timegm_fake assumes an already normalized date and leaves
// tm unchanged, so do not delegate this contract to it.
inline time_t UTCToEpoch(struct tm *value)
{
    static_assert(sizeof(time_t) == 8 && time_t(-1) < time_t(0),
                  "UTC normalization requires signed 64-bit time_t");
    static_assert(sizeof(int) == 4, "calendar intermediate bounds");
    if (!value)
    {
        errno = EINVAL;
        return time_t(-1);
    }

    const int64_t monthCarry = FloorDiv(value->tm_mon, 12);
    const int64_t year = int64_t(value->tm_year) + 1900 + monthCarry;
    const int64_t month = int64_t(value->tm_mon) - monthCarry * 12 + 1;
    const int64_t seconds = int64_t(value->tm_hour) * 3600 +
                            int64_t(value->tm_min) * 60 + value->tm_sec;
    const int64_t dayCarry = FloorDiv(seconds, 86400);
    const int64_t secondsOfDay = seconds - dayCarry * 86400;
    const int64_t days = DaysFromCivil(year, month, 1) +
                         int64_t(value->tm_mday) - 1 + dayCarry;

    // Invert the civil-date mapping using complete 400-year eras.
    const int64_t shifted = days + 719468;
    const int64_t era = FloorDiv(shifted, 146097);
    const int64_t doe = shifted - era * 146097;
    const int64_t yoe = (doe - doe / 1460 + doe / 36524 - doe / 146096) / 365;
    int64_t normalizedYear = yoe + era * 400;
    const int64_t doy = doe - (365 * yoe + yoe / 4 - yoe / 100);
    const int64_t mp = (5 * doy + 2) / 153;
    const int64_t normalizedDay = doy - (153 * mp + 2) / 5 + 1;
    const int64_t normalizedMonth = mp + (mp < 10 ? 3 : -9);
    normalizedYear += normalizedMonth <= 2;
    const int64_t yearField = normalizedYear - 1900;
    if (yearField < INT_MIN || yearField > INT_MAX)
    {
        errno = EOVERFLOW;
        return time_t(-1);
    }

    struct tm result = {};
    result.tm_year = int(yearField);
    result.tm_mon = int(normalizedMonth - 1);
    result.tm_mday = int(normalizedDay);
    result.tm_hour = int(secondsOfDay / 3600);
    result.tm_min = int(secondsOfDay / 60 % 60);
    result.tm_sec = int(secondsOfDay % 60);
    result.tm_wday = int((days + 4) - FloorDiv(days + 4, 7) * 7);
    result.tm_yday = int(days - DaysFromCivil(normalizedYear, 1, 1));
    result.tm_isdst = 0;
#if defined(__ANDROID__) || defined(__GLIBC__)
    result.tm_gmtoff = 0;
    result.tm_zone = "UTC";
#endif
    *value = result;
    return time_t(days * 86400 + secondsOfDay);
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
