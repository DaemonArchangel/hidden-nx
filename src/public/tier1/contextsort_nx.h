// Context-local bounded heapsort for Source's byte-relocatable Utl vectors.
#pragma once
#include <stddef.h>

namespace hidden_nx_sort
{
template <typename T>
inline void Swap(T &a, T &b)
{
    // Preserve the legacy qsort byte-relocation contract; do not introduce
    // copy constructors, assignment operators or allocator dependencies.
    auto *left = reinterpret_cast<unsigned char *>(&a);
    auto *right = reinterpret_cast<unsigned char *>(&b);
    for (size_t i = 0; i < sizeof(T); ++i)
    {
        const unsigned char byte = left[i];
        left[i] = right[i];
        right[i] = byte;
    }
}
template <typename T, typename Less>
void Sift(T *values, size_t root, size_t count, Less &less, void *context)
{
    // root < count/2 ensures the left-child calculation cannot overflow.
    while (root < count / 2)
    {
        size_t child = root * 2 + 1;
        if (child + 1 < count && less.Less(values[child], values[child + 1], context))
            ++child;
        if (!less.Less(values[root], values[child], context))
            return;
        Swap(values[root], values[child]);
        root = child;
    }
}
template <typename T, typename Less>
void Sort(T *values, size_t count, Less &less, void *context)
{
    if (count < 2)
        return;
    for (size_t i = count / 2; i != 0; --i)
        Sift(values, i - 1, count, less, context);
    for (size_t i = count - 1; i != 0; --i)
    {
        Swap(values[0], values[i]);
        Sift(values, 0, i, less, context);
    }
}
}
