#!/usr/bin/env python3
"""Compile the pinned VTF implementation against Hidden's 7.4 declarations."""
import pathlib, sys
path = pathlib.Path(sys.argv[1])
data = path.read_bytes()
def replace(old, new, count=1):
    global data
    if data.count(old) != count:
        raise SystemExit("unexpected VTF adaptation anchor: " + repr(old))
    data = data.replace(old, new)

# 7.4 is already the named current version in Hidden.
replace(b'\t\tcase 4:\n\t\tcase VTF_MINOR_VERSION:', b'\t\tcase VTF_MINOR_VERSION:')
replace(b'\tcase 4:\n\tcase VTF_MINOR_VERSION:', b'\tcase VTF_MINOR_VERSION:')
# Declaration of the actual implementation from pinned bitmap/resample.cpp.
# Keep the public Hidden header unchanged.
replace(b'#include "bitmap/imageformat.h"', b'#include "bitmap/imageformat.h"\nnamespace ImageLoader { bool ResampleRGBA32323232F(const ResampleInfo_t &info); }')
# The legacy POSIX structures omit trailing on-disk padding, unlike the
# newer donor's alignas(16) variants. Respect the serialized header length
# for versions without a resource dictionary.
replace(b'\t// version fixups \n', b'''    // Legacy headers may include trailing disk padding. The buffer starts
    // at the VTF file origin, as required by the existing resource seeks.
    if (header.version[1] <= 2)
    {
        if (header.headerSize < buf.TellGet() || header.headerSize > buf.TellMaxPut())
            return false;
        buf.SeekGet(CUtlBuffer::SEEK_HEAD, header.headerSize);
        if (!buf.IsValid())
            return false;
    }
    // version fixups
''')
replace(b'\tif ( ( header.imageFormat < IMAGE_FORMAT_UNKNOWN ) || ( header.imageFormat >= NUM_IMAGE_FORMATS ) )', b'\tif ( header.numFrames == 0 || nSkipMipLevels < 0 || header.imageFormat <= IMAGE_FORMAT_UNKNOWN || header.imageFormat >= NUM_IMAGE_FORMATS )')
path.write_bytes(data)
