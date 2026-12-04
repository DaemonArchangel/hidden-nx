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
# Check the actual packed layout rather than silently inheriting donor 7.5.
replace(b'#include "cvtf.h"', b'#include "cvtf.h"\n#include "vtf/vtf_bounds_nx.h"\nstatic_assert(sizeof(VTFFileBaseHeader_t)==16 && sizeof(VTFFileHeaderV7_1_t)==63 && sizeof(VTFFileHeaderV7_2_t)==65 && sizeof(VTFFileHeader_t)==80 && sizeof(ResourceEntryInfo)==8, "VTF disk layout mismatch");')
# Check lengths before allocating resource data.
replace(b'\tbyteSwap.SwapBufferToTargetEndian( &iDataSize );\n\n\t// Read the actual data', b'\tbyteSwap.SwapBufferToTargetEndian( &iDataSize );\n\tif (!buf.IsValid() || !hidden_nx_vtf::ValidResource(iDataSize, buf.TellMaxPut()-buf.TellGet()))\n\t\treturn false;\n\n\t// Read the actual data')
# Verify full chain storage, including faces/frames and compressed block sizes.
replace(b'\t// If the header says we should be doing a texture allocation of more than 32M,', b'''    unsigned bytes = ImageLoader::SizeInBytes(header.imageFormat);
    const bool compressed = ImageLoader::IsCompressed(header.imageFormat);
    if (compressed)
    {
        switch (header.imageFormat)
        {
        case IMAGE_FORMAT_DXT1: case IMAGE_FORMAT_DXT1_ONEBITALPHA:
        case IMAGE_FORMAT_DXT1_RUNTIME: case IMAGE_FORMAT_ATI1N: bytes=8; break;
        case IMAGE_FORMAT_DXT3: case IMAGE_FORMAT_DXT5:
        case IMAGE_FORMAT_DXT5_RUNTIME: case IMAGE_FORMAT_ATI2N: bytes=16; break;
        default: return false;
        }
    }
    uint64_t allocationBytes = 0;
    if (!hidden_nx_vtf::TextureBytes(header.width, header.height, header.depth,
        header.numFrames, (header.flags & TEXTUREFLAGS_ENVMAP) ? CUBEMAP_FACE_COUNT : 1,
        bytes, compressed, header.numMipLevels, nSkipMipLevels, allocationBytes))
        return false;

    // If the header says we should be doing a texture allocation of more than 32M,''')
# A resource dictionary must fit the declared header; ensure header-only
# callers can still inspect resource offsets beyond their partial buffer.
replace(b'\t// Read the dictionary of resources info\n', b'''    if (header.headerSize < buf.TellGet() ||
        header.headerSize > buf.TellMaxPut() ||
        !hidden_nx_vtf::Range(buf.TellGet(), uint64_t(header.numResources)*sizeof(ResourceEntryInfo), header.headerSize))
        return false;
    // Read the dictionary of resources info
''')
replace(b'\t// Caller wants the header component only, avoids reading large image data sets', b'''    uint32 previousType = 0;
    for (int i=0; i<m_arrResourcesInfo.Count(); ++i)
    {
        const ResourceEntryInfo &entry = m_arrResourcesInfo[i];
        const uint32 type = entry.eType & ~RSRCF_MASK;
        if (i && type <= previousType)
            return false;
        previousType = type;
        if (!(entry.eType & RSRCF_HAS_NO_DATA_CHUNK) &&
            !hidden_nx_vtf::ValidOffset(entry.resData, header.headerSize, buf.TellMaxPut(), bHeaderOnly))
            return false;
    }
    // Caller wants the header component only, avoids reading large image data sets''')
# For no-dictionary files, skip any remaining declared header padding.
replace(b'\t\t// Low-res image data\n\t\tint nLowResImageSize =', b'\t\tbuf.SeekGet(CUtlBuffer::SEEK_HEAD, header.headerSize);\n\t\tif (!buf.IsValid()) return false;\n\t\t// Low-res image data\n\t\tint nLowResImageSize =')
# No low-res data should be allocated for unknown nonempty formats.
replace(b'\tif ( ( m_LowResImageFormat < IMAGE_FORMAT_UNKNOWN ) || ( m_LowResImageFormat >= NUM_IMAGE_FORMATS ) )', b'\tif ( ( m_LowResImageFormat < IMAGE_FORMAT_UNKNOWN ) || ( m_LowResImageFormat >= NUM_IMAGE_FORMATS ) || (m_nLowResImageWidth && m_nLowResImageHeight && m_LowResImageFormat == IMAGE_FORMAT_UNKNOWN) )')
# Guard signed addition of legacy low-res offset.
replace(b'\t\trei.resData = buf.TellGet() + nLowResImageSize;', b'\t\tif (nLowResImageSize < 0 || nLowResImageSize > INT_MAX-buf.TellGet()) return false;\n\t\trei.resData = buf.TellGet() + nLowResImageSize;')
path.write_bytes(data)
