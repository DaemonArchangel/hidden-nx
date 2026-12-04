#pragma once
#include "tier0/dbg.h"

// Internal module interface shared by the early logger and assertion path.
// The assertion disposition is normalized to preserve Hidden's fatal macro.
SpewRetval_t HiddenNxDispatchSpew(SpewType_t type, const tchar *text,
                                const tchar *group, int level, const Color *color);
