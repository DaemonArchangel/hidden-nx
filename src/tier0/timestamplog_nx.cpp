// Android ARM64 Source timestamped diagnostics. The engine owns command-line
// state and the log sink; this module never creates an independent singleton.
#if !defined(__ANDROID__) || !defined(__aarch64__)
#error Android ARM64 only
#endif
#include "tier0/platform.h"
#include "tier0/dbg.h"
#include "tier0/icommandline.h"
#include "platformclock_core_nx.h"
#include "timestamplog_core_nx.h"

namespace
{
hidden_nx_timestamplog::Timeline g_timeline;
uint64_t ElapsedMicroseconds()
{
    // Separate from Plat_FloatTime's synthetic 66 Hz benchmark clock.
    static const uint64_t epoch = hidden_nx_clock::MonotonicNanoseconds();
    const uint64_t now = hidden_nx_clock::MonotonicNanoseconds();
    return now >= epoch ? (now - epoch) / 1000 : 0;
}
}

void COM_TimestampedLog(const char *format, ...)
{
    // Only CheckParm, whose slot is unchanged in the pinned donor prefix.
    // No caching: engine startup can establish arguments after construction.
    ICommandLine *commandLine = CommandLine_Tier0();
    if (!commandLine || !commandLine->CheckParm("-profile") || !format)
        return;

    char message[1024];
    va_list args;
    va_start(args, format);
    const bool ok = hidden_nx_timestamplog::FormatMessage(message, sizeof(message), format, args);
    va_end(args);
    if (!ok)
    {
        Msg("[Hidden-NX profile] invalid timestamp log format\n");
        return;
    }

    const auto stamp = g_timeline.Record(ElapsedMicroseconds());
    // Forward to the engine sink in a single call. No Linux file path,
    // ETW integration or additional wrapper import is required.
    Msg("[Hidden-NX profile] %llu.%06llu / %llu.%06llu: %s\n",
        static_cast<unsigned long long>(stamp.elapsedUs / 1000000),
        static_cast<unsigned long long>(stamp.elapsedUs % 1000000),
        static_cast<unsigned long long>(stamp.deltaUs / 1000000),
        static_cast<unsigned long long>(stamp.deltaUs % 1000000), message);
}
