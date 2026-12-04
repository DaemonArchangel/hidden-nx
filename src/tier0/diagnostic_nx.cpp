// Early Android ARM64 diagnostic sink; available before engine interfaces
// and memory services are initialized. This is not a full Spew dispatcher.
#if !defined(__ANDROID__) || !defined(__aarch64__)
#error Android ARM64 only
#endif
#include "tier0/platform.h"
#include "tier0/dbg.h"
#include "diagnostic_core_nx.h"
#include "spewgroups_core_nx.h"
#include "Color.h"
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


namespace
{
hidden_nx_spew::Groups &SpewGroups()
{
    static auto *groups = new hidden_nx_spew::Groups;
    return *groups;
}

void GroupEmit(const char *group, int level, int priority, const char *tag,
               const tchar *format, va_list args)
{
    // The registry lock is released before formatting or sending output.
    if (SpewGroups().Active(group, level))
        Emit(priority, tag, format, args);
}

void ConsoleColor(int level, const Color &color, const tchar *format, va_list args)
{
    if (!SpewGroups().Active("console", level))
        return;
    // Native debug output is plain text. Preserve the requested color as
    // metadata, rather than claiming the wrapper renders colored text.
    char tag[64];
    snprintf(tag, sizeof(tag), "Hidden-NX console rgba=%02x%02x%02x%02x",
             unsigned(color.r()), unsigned(color.g()), unsigned(color.b()), unsigned(color.a()));
    Emit(ANDROID_LOG_INFO, tag, format, args);
}
}

void SpewActivate(const tchar *group, int level)
{
    if (!SpewGroups().Activate(group, level))
        Warning("Unable to activate diagnostic group: %s\n", group ? group : "(null)");
}

bool IsSpewActive(const tchar *group, int level)
{
    return SpewGroups().Active(group, level);
}

// Keep the exact SDK signatures for both C-linkage level overloads and
// C++ default-level overloads. Source's default verbosity is zero.

void DevMsg(int level, const tchar *format, ...)
{
    va_list args;
    va_start(args, format);
    GroupEmit("developer", level, ANDROID_LOG_INFO, "Hidden-NX developer", format, args);
    va_end(args);
}

void DevMsg(const tchar *format, ...)
{
    va_list args;
    va_start(args, format);
    GroupEmit("developer", 1, ANDROID_LOG_INFO, "Hidden-NX developer", format, args);
    va_end(args);
}

void DevWarning(int level, const tchar *format, ...)
{
    va_list args;
    va_start(args, format);
    GroupEmit("developer", level, ANDROID_LOG_WARN, "Hidden-NX developer warning", format, args);
    va_end(args);
}

void DevWarning(const tchar *format, ...)
{
    va_list args;
    va_start(args, format);
    GroupEmit("developer", 1, ANDROID_LOG_WARN, "Hidden-NX developer warning", format, args);
    va_end(args);
}

void DevLog(int level, const tchar *format, ...)
{
    va_list args;
    va_start(args, format);
    GroupEmit("developer", level, ANDROID_LOG_INFO, "Hidden-NX developer log", format, args);
    va_end(args);
}

void DevLog(const tchar *format, ...)
{
    va_list args;
    va_start(args, format);
    GroupEmit("developer", 1, ANDROID_LOG_INFO, "Hidden-NX developer log", format, args);
    va_end(args);
}

void ConMsg(int level, const tchar *format, ...)
{
    va_list args;
    va_start(args, format);
    GroupEmit("console", level, ANDROID_LOG_INFO, "Hidden-NX console", format, args);
    va_end(args);
}

void ConMsg(const tchar *format, ...)
{
    va_list args;
    va_start(args, format);
    GroupEmit("console", 1, ANDROID_LOG_INFO, "Hidden-NX console", format, args);
    va_end(args);
}

void ConWarning(int level, const tchar *format, ...)
{
    va_list args;
    va_start(args, format);
    GroupEmit("console", level, ANDROID_LOG_WARN, "Hidden-NX console warning", format, args);
    va_end(args);
}

void ConWarning(const tchar *format, ...)
{
    va_list args;
    va_start(args, format);
    GroupEmit("console", 1, ANDROID_LOG_WARN, "Hidden-NX console warning", format, args);
    va_end(args);
}

void ConLog(int level, const tchar *format, ...)
{
    va_list args;
    va_start(args, format);
    GroupEmit("console", level, ANDROID_LOG_INFO, "Hidden-NX console log", format, args);
    va_end(args);
}

void ConLog(const tchar *format, ...)
{
    va_list args;
    va_start(args, format);
    GroupEmit("console", 1, ANDROID_LOG_INFO, "Hidden-NX console log", format, args);
    va_end(args);
}

void NetMsg(int level, const tchar *format, ...)
{
    va_list args;
    va_start(args, format);
    GroupEmit("network", level, ANDROID_LOG_INFO, "Hidden-NX network", format, args);
    va_end(args);
}

void NetWarning(int level, const tchar *format, ...)
{
    va_list args;
    va_start(args, format);
    GroupEmit("network", level, ANDROID_LOG_WARN, "Hidden-NX network warning", format, args);
    va_end(args);
}

void NetLog(int level, const tchar *format, ...)
{
    va_list args;
    va_start(args, format);
    GroupEmit("network", level, ANDROID_LOG_INFO, "Hidden-NX network log", format, args);
    va_end(args);
}

void DMsg(const tchar *group, int level, const tchar *format, ...)
{
    va_list args;
    va_start(args, format);
    GroupEmit(group, level, ANDROID_LOG_INFO, "Hidden-NX dynamic", format, args);
    va_end(args);
}

void DWarning(const tchar *group, int level, const tchar *format, ...)
{
    va_list args;
    va_start(args, format);
    GroupEmit(group, level, ANDROID_LOG_WARN, "Hidden-NX dynamic warning", format, args);
    va_end(args);
}

void DLog(const tchar *group, int level, const tchar *format, ...)
{
    va_list args;
    va_start(args, format);
    GroupEmit(group, level, ANDROID_LOG_INFO, "Hidden-NX dynamic log", format, args);
    va_end(args);
}

void ConColorMsg(int level, const Color &color, const tchar *format, ...)
{
    va_list args;
    va_start(args, format);
    ConsoleColor(level, color, format, args);
    va_end(args);
}

void ConColorMsg(const Color &color, const tchar *format, ...)
{
    va_list args;
    va_start(args, format);
    ConsoleColor(1, color, format, args);
    va_end(args);
}

void ConDColorMsg(const Color &color, const tchar *format, ...)
{
    va_list args;
    va_start(args, format);
    ConsoleColor(2, color, format, args);
    va_end(args);
}

void ConDMsg(const tchar *format, ...)
{
    va_list args;
    va_start(args, format);
    GroupEmit("console", 2, ANDROID_LOG_INFO, "Hidden-NX console", format, args);
    va_end(args);
}

void ConDWarning(const tchar *format, ...)
{
    va_list args;
    va_start(args, format);
    GroupEmit("console", 2, ANDROID_LOG_WARN, "Hidden-NX console warning", format, args);
    va_end(args);
}

void ConDLog(const tchar *format, ...)
{
    va_list args;
    va_start(args, format);
    GroupEmit("console", 2, ANDROID_LOG_INFO, "Hidden-NX console log", format, args);
    va_end(args);
}
