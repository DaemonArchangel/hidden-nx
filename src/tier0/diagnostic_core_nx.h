// Shared bounded debug-message formatting for ARM64 and host regression.
#pragma once
#include <stddef.h>
#include <stdarg.h>
#include <stdio.h>

namespace hidden_nx_diagnostic
{
// Return false on formatting failure; preserve normal embedded newlines.
// Always terminate even when the source would exceed the buffer.
inline bool Format(char *buffer, size_t capacity, const char *format, va_list args)
{
    if (!buffer || !capacity)
        return false;
    buffer[0] = '\0';
    if (!format)
        return false;
    const int count = vsnprintf(buffer, capacity, format, args);
    buffer[capacity - 1] = '\0';
    return count >= 0;
}
}
