// Headless assertion diagnostics for the Android ARM64 game payload.
#if !defined(__ANDROID__) || !defined(__aarch64__)
#error Android ARM64 only
#endif
#include "tier0/platform.h"
#include "tier0/dbg.h"
#include "tier0/icommandline.h"
#include "assertcontext_core_nx.h"
#include "diagnostic_core_nx.h"
#include <stdlib.h>

namespace
{
hidden_nx_assert::CallbackSlot<AssertFailedNotifyFunc_t> g_notify;
// Keep the key alive for the process lifetime; workers must not outlive
// the game module, as with the other Android TLS support providers.
hidden_nx_assert::ContextStore &Contexts()
{
    static auto *store = new hidden_nx_assert::ContextStore;
    return *store;
}
}

void _SpewInfo(SpewType_t type, const tchar *file, int line)
{
    Contexts().Set({static_cast<int>(type), file, line});
}

SpewRetval_t _SpewMessage(const tchar *format, ...)
{
    const auto context = Contexts().Take();
    char message[4096];
    va_list args;
    va_start(args, format);
    const bool ok = hidden_nx_diagnostic::Format(message, sizeof(message), format, args);
    va_end(args);
    const char *text = ok ? message : "Unable to format diagnostic message";
    if (context.type == SPEW_ASSERT)
    {
        Warning("[assert] %s:%d: %s\n",
                context.file ? context.file : "(unknown)", context.line, text);
        // Hidden's _AssertMsg macro performs fatal termination only inside
        // this disposition. The headless dialog below declines a debug
        // break but must not skip that fatal branch.
        return SPEW_DEBUGGER;
    }
    if (context.type == SPEW_ERROR)
    {
        Error("%s", text);
    }
    if (context.type == SPEW_WARNING)
        Warning("%s", text);
    else if (context.type == SPEW_LOG)
        Log("%s", text);
    else
        Msg("%s", text);
    return SPEW_CONTINUE;
}

void SetAssertFailedNotifyFunc(AssertFailedNotifyFunc_t callback)
{
    g_notify.Set(callback);
}

void CallAssertFailedNotifyFunc(const char *file, int line, const char *message)
{
    // Snapshot without holding a lock across arbitrary application code.
    if (const auto callback = g_notify.Get())
        callback(file, line, message);
}

bool HushAsserts()
{
    ICommandLine *commandLine = CommandLine_Tier0();
    return commandLine && commandLine->CheckParm("-hushasserts");
}

// The SDK macro checks these in sequence. Use an explicit headless
// dialog policy: the assertion was already logged; decline a debug break.
bool ShouldUseNewAssertDialog() { return true; }
bool DoNewAssertDialog(const tchar *, int, const tchar *) { return false; }

void _ExitOnFatalAssert(const tchar *file, int line)
{
    Error("Fatal assert failed: %s:%d\n", file ? file : "(unknown)", line);
}
