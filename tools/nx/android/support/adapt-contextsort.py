#!/usr/bin/env python3
"""Patch the Android-only sort branch without transcoding legacy header bytes."""
import pathlib
import sys

path = pathlib.Path(sys.argv[1])
data = path.read_bytes()
def replace(old, new):
    global data
    if data.count(old) != 1:
        raise SystemExit("unexpected UtlSortVector anchor")
    data = data.replace(old, new, 1)

replace(b'#include "utlvector.h"', b'#include "utlvector.h"\n#if defined(__ANDROID__) && defined(__aarch64__)\n#include "tier1/contextsort_nx.h"\n#endif')
replace(
    b'\t\tqsort_s( Base(), Count(), sizeof(T), (QSortCompareFunc_t)&CUtlSortVector<T, LessFunc>::CompareHelper, &ctx );\n\t}\n#else',
    b'\t\tqsort_s( Base(), Count(), sizeof(T), (QSortCompareFunc_t)&CUtlSortVector<T, LessFunc>::CompareHelper, &ctx );\n\t}\n#elif defined(__ANDROID__) && defined(__aarch64__)\n\tif ( this->Count() > 1 )\n\t\thidden_nx_sort::Sort(this->Base(), static_cast<size_t>(this->Count()), less, m_pLessContext);\n#else'
)
path.write_bytes(data)
