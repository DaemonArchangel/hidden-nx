// Early Android ARM64 diagnostic sink; available before engine interfaces
// and memory services are initialized. This is not a full Spew dispatcher.
#if !defined(__ANDROID__) || !defined(__aarch64__)
#error Android ARM64 only
#endif
#include "tier0/platform.h"
#include "tier0/dbg.h"
#include "diagnostic_core_nx.h"
#include <android/log.h>
#include <stdlib.h>

namespace
{
void Emit(int priority, const char *tag, const char *format, va_list args)
{
    // Match the pinned wrapper's __android_log_write mapping directly.
    // No allocation, callback, command-line lookup or engine log recursion.
    char text[4096];
    if (!hidden_nx_diagnostic::Format(text, sizeof(text), format, args))
    {
        __android_log_write(ANDROID_LOG_ERROR, "Hidden-NX diagnostic",
                            "Unable to format diagnostic message");
        return;
    }
    __android_log_write(priority, tag, text);
}
}

void MsgV(const tchar *format, va_list args)
{
    Emit(ANDROID_LOG_INFO, "Hidden-NX", format, args);
}
void WarningV(const tchar *format, va_list args)
{
    Emit(ANDROID_LOG_WARN, "Hidden-NX warning", format, args);
}
void LogV(const tchar *format, va_list args)
{
    Emit(ANDROID_LOG_INFO, "Hidden-NX log", format, args);
}
void Msg(const tchar *format, ...)
{
    va_list args;
    va_start(args, format);
    MsgV(format, args);
    va_end(args);
}
void Warning(const tchar *format, ...)
{
    va_list args;
    va_start(args, format);
    WarningV(format, args);
    va_end(args);
}
void Log(const tchar *format, ...)
{
    va_list args;
    va_start(args, format);
    LogV(format, args);
    va_end(args);
}
void ErrorV(const tchar *format, va_list args)
{
    Emit(ANDROID_LOG_FATAL, "Hidden-NX fatal", format, args);
    abort();
}
void Error(const tchar *format, ...)
{
    va_list args;
    va_start(args, format);
    Emit(ANDROID_LOG_FATAL, "Hidden-NX fatal", format, args);
    va_end(args);
    abort();
}
