// Early Android ARM64 diagnostic sink; available before engine interfaces
// and memory services are initialized. Callback registration is module-local.
#if !defined(__ANDROID__) || !defined(__aarch64__)
#error Android ARM64 only
#endif
#include "tier0/platform.h"
#include "tier0/dbg.h"
#include "diagnostic_core_nx.h"
#include "spewgroups_core_nx.h"
#include "spewcallback_core_nx.h"
#include "assertcontext_core_nx.h"
#include "diagnostic_dispatch_nx.h"
#include "Color.h"
#include <android/log.h>
#include <stdlib.h>

namespace
{
struct Metadata
{
    const tchar *group;
    int level;
    const Color *color;
};

hidden_nx_assert::CallbackSlot<SpewOutputFunc_t> g_callback;

hidden_nx_spew::CallbackContext<Metadata> &CallbackMetadata()
{
    // Avoid allocating a key at all for the early/default diagnostic path.
    static auto *context = new hidden_nx_spew::CallbackContext<Metadata>;
    return *context;
}

void WriteText(SpewType_t type, const char *tag, const char *text)
{
    int priority = ANDROID_LOG_INFO;
    if (type == SPEW_WARNING || type == SPEW_ASSERT)
        priority = ANDROID_LOG_WARN;
    else if (type == SPEW_ERROR)
        priority = ANDROID_LOG_FATAL;
    __android_log_write(priority, tag, text ? text : "(null)");
}

SpewRetval_t DefaultDisposition(SpewType_t type)
{
    return type == SPEW_ERROR ? SPEW_ABORT :
           type == SPEW_ASSERT ? SPEW_DEBUGGER : SPEW_CONTINUE;
}

const char *DefaultTag(SpewType_t type)
{
    switch (type)
    {
    case SPEW_WARNING: return "Hidden-NX warning";
    case SPEW_ASSERT: return "Hidden-NX assert";
    case SPEW_ERROR: return "Hidden-NX fatal";
    case SPEW_LOG: return "Hidden-NX log";
    default: return "Hidden-NX";
    }
}

SpewRetval_t Dispatch(SpewType_t type, const char *tag, const char *text,
                     const tchar *group, int level, const Color *color)
{
    // Always keep the native startup trace, even when the game installs
    // a custom console sink. Never hold a registry lock across callbacks.
    WriteText(type, tag, text);
    SpewRetval_t result = DefaultDisposition(type);
    const auto callback = g_callback.Get();
    if (callback == DefaultSpewFuncAbortOnAsserts)
    {
        if (type == SPEW_ASSERT)
            result = SPEW_ABORT;
    }
    else if (callback && callback != DefaultSpewFunc)
    {
        const Color white(255, 255, 255, 255);
        const Metadata metadata{group, level, color ? color : &white};
        auto &context = CallbackMetadata();
        hidden_nx_spew::CallbackContext<Metadata>::Scope scope(context, metadata);
        if (scope.Entered())
            result = callback(type, text);
        // Recursive messages still reach the native sink, but cannot call
        // the same callback recursively or overwrite its outer metadata.
    }
    if (type == SPEW_ERROR || result == SPEW_ABORT)
        abort();
    if (type == SPEW_ASSERT)
        return SPEW_DEBUGGER; // Hidden's fatal macro must still execute.
    if (result == SPEW_DEBUGGER)
        __builtin_trap(); // explicit callback-requested break; wrapper raise is a stub.
    return SPEW_CONTINUE;
}

SpewRetval_t Emit(SpewType_t type, const char *tag, const char *format, va_list args,
                  const tchar *group = nullptr, int level = 0, const Color *color = nullptr)
{
    char text[4096];
    if (!hidden_nx_diagnostic::Format(text, sizeof(text), format, args))
        return Dispatch(type, tag, "Unable to format diagnostic message", group, level, color);
    return Dispatch(type, tag, text, group, level, color);
}
}

SpewRetval_t HiddenNxDispatchSpew(SpewType_t type, const tchar *text,
                                const tchar *group, int level, const Color *color)
{
    return Dispatch(type, DefaultTag(type), text, group, level, color);
}

void SpewOutputFunc(SpewOutputFunc_t callback)
{
    g_callback.Set(callback);
}
SpewOutputFunc_t GetSpewOutputFunc()
{
    const auto callback = g_callback.Get();
    return callback ? callback : DefaultSpewFunc;
}
SpewRetval_t DefaultSpewFunc(SpewType_t type, const tchar *text)
{
    WriteText(type, DefaultTag(type), text);
    return DefaultDisposition(type);
}
SpewRetval_t DefaultSpewFuncAbortOnAsserts(SpewType_t type, const tchar *text)
{
    const auto result = DefaultSpewFunc(type, text);
    return type == SPEW_ASSERT ? SPEW_ABORT : result;
}
const tchar *GetSpewOutputGroup()
{
    const auto *metadata = CallbackMetadata().Get();
    return metadata ? metadata->group : nullptr;
}
int GetSpewOutputLevel()
{
    const auto *metadata = CallbackMetadata().Get();
    return metadata ? metadata->level : 0;
}
const Color *GetSpewOutputColor()
{
    const auto *metadata = CallbackMetadata().Get();
    return metadata ? metadata->color : nullptr;
}

void MsgV(const tchar *format, va_list args)
{
    Emit(SPEW_MESSAGE, "Hidden-NX", format, args);
}
void WarningV(const tchar *format, va_list args)
{
    Emit(SPEW_WARNING, "Hidden-NX warning", format, args);
}
void LogV(const tchar *format, va_list args)
{
    Emit(SPEW_LOG, "Hidden-NX log", format, args);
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
    Emit(SPEW_ERROR, "Hidden-NX fatal", format, args);
    abort();
}
void Error(const tchar *format, ...)
{
    va_list args;
    va_start(args, format);
    Emit(SPEW_ERROR, "Hidden-NX fatal", format, args);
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

void GroupEmit(const char *group, int level, SpewType_t type, const char *tag,
               const tchar *format, va_list args)
{
    // The registry lock is released before formatting or sending output.
    if (SpewGroups().Active(group, level))
        Emit(type, tag, format, args, group, level);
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
    Emit(SPEW_MESSAGE, tag, format, args, "console", level, &color);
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
    GroupEmit("developer", level, SPEW_MESSAGE, "Hidden-NX developer", format, args);
    va_end(args);
}

void DevMsg(const tchar *format, ...)
{
    va_list args;
    va_start(args, format);
    GroupEmit("developer", 1, SPEW_MESSAGE, "Hidden-NX developer", format, args);
    va_end(args);
}

void DevWarning(int level, const tchar *format, ...)
{
    va_list args;
    va_start(args, format);
    GroupEmit("developer", level, SPEW_WARNING, "Hidden-NX developer warning", format, args);
    va_end(args);
}

void DevWarning(const tchar *format, ...)
{
    va_list args;
    va_start(args, format);
    GroupEmit("developer", 1, SPEW_WARNING, "Hidden-NX developer warning", format, args);
    va_end(args);
}

void DevLog(int level, const tchar *format, ...)
{
    va_list args;
    va_start(args, format);
    GroupEmit("developer", level, SPEW_LOG, "Hidden-NX developer log", format, args);
    va_end(args);
}

void DevLog(const tchar *format, ...)
{
    va_list args;
    va_start(args, format);
    GroupEmit("developer", 1, SPEW_LOG, "Hidden-NX developer log", format, args);
    va_end(args);
}

void ConMsg(int level, const tchar *format, ...)
{
    va_list args;
    va_start(args, format);
    GroupEmit("console", level, SPEW_MESSAGE, "Hidden-NX console", format, args);
    va_end(args);
}

void ConMsg(const tchar *format, ...)
{
    va_list args;
    va_start(args, format);
    GroupEmit("console", 1, SPEW_MESSAGE, "Hidden-NX console", format, args);
    va_end(args);
}

void ConWarning(int level, const tchar *format, ...)
{
    va_list args;
    va_start(args, format);
    GroupEmit("console", level, SPEW_WARNING, "Hidden-NX console warning", format, args);
    va_end(args);
}

void ConWarning(const tchar *format, ...)
{
    va_list args;
    va_start(args, format);
    GroupEmit("console", 1, SPEW_WARNING, "Hidden-NX console warning", format, args);
    va_end(args);
}

void ConLog(int level, const tchar *format, ...)
{
    va_list args;
    va_start(args, format);
    GroupEmit("console", level, SPEW_LOG, "Hidden-NX console log", format, args);
    va_end(args);
}

void ConLog(const tchar *format, ...)
{
    va_list args;
    va_start(args, format);
    GroupEmit("console", 1, SPEW_LOG, "Hidden-NX console log", format, args);
    va_end(args);
}

void NetMsg(int level, const tchar *format, ...)
{
    va_list args;
    va_start(args, format);
    GroupEmit("network", level, SPEW_MESSAGE, "Hidden-NX network", format, args);
    va_end(args);
}

void NetWarning(int level, const tchar *format, ...)
{
    va_list args;
    va_start(args, format);
    GroupEmit("network", level, SPEW_WARNING, "Hidden-NX network warning", format, args);
    va_end(args);
}

void NetLog(int level, const tchar *format, ...)
{
    va_list args;
    va_start(args, format);
    GroupEmit("network", level, SPEW_LOG, "Hidden-NX network log", format, args);
    va_end(args);
}

void DMsg(const tchar *group, int level, const tchar *format, ...)
{
    va_list args;
    va_start(args, format);
    GroupEmit(group, level, SPEW_MESSAGE, "Hidden-NX dynamic", format, args);
    va_end(args);
}

void DWarning(const tchar *group, int level, const tchar *format, ...)
{
    va_list args;
    va_start(args, format);
    GroupEmit(group, level, SPEW_WARNING, "Hidden-NX dynamic warning", format, args);
    va_end(args);
}

void DLog(const tchar *group, int level, const tchar *format, ...)
{
    va_list args;
    va_start(args, format);
    GroupEmit(group, level, SPEW_LOG, "Hidden-NX dynamic log", format, args);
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
    GroupEmit("console", 2, SPEW_MESSAGE, "Hidden-NX console", format, args);
    va_end(args);
}

void ConDWarning(const tchar *format, ...)
{
    va_list args;
    va_start(args, format);
    GroupEmit("console", 2, SPEW_WARNING, "Hidden-NX console warning", format, args);
    va_end(args);
}

void ConDLog(const tchar *format, ...)
{
    va_list args;
    va_start(args, format);
    GroupEmit("console", 2, SPEW_LOG, "Hidden-NX console log", format, args);
    va_end(args);
}

SpewRetval_t _DSpewMessage(const tchar *group, int level, const tchar *format, ...)
{
    if (!IsSpewActive(group, level))
        return SPEW_CONTINUE;
    va_list args;
    va_start(args, format);
    const auto result = Emit(SPEW_MESSAGE, "Hidden-NX dynamic", format, args, group, level);
    va_end(args);
    return result;
}
SpewRetval_t ColorSpewMessage(SpewType_t type, const Color *color, const tchar *format, ...)
{
    va_list args;
    va_start(args, format);
    const auto result = Emit(type, DefaultTag(type), format, args, nullptr, 0, color);
    va_end(args);
    return result;
}
SpewRetval_t ColorSpewMessage2(SpewType_t type, const Color &color, const tchar *format, ...)
{
    va_list args;
    va_start(args, format);
    const auto result = Emit(type, DefaultTag(type), format, args, nullptr, 0, &color);
    va_end(args);
    return result;
}
