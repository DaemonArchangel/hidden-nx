#!/usr/bin/env python3
"""Bound the pinned writer's buffer path; emit standard grayscale type 3."""
import pathlib,sys
p=pathlib.Path(sys.argv[1]); data=p.read_bytes()
def replace(old,new):
    global data
    if data.count(old)!=1: raise SystemExit("unexpected TGA writer anchor: "+repr(old))
    data=data.replace(old,new)
replace(b'#include "bitmap/imageformat.h"',b'#include "bitmap/imageformat.h"\n#include "bitmap/resample_bounds_nx.h"')
replace(b'\tTGAHeader_t header;\n\n\t// Fix the dstFormat',b'\tTGAHeader_t header;\n\tif (!pImageData || width>65535 || height>65535 || srcFormat<=IMAGE_FORMAT_UNKNOWN || srcFormat>=NUM_IMAGE_FORMATS || !hidden_nx_resample::ImageSize(width,height,1,4)) return false;\n\n\t// Fix the dstFormat')
replace(b'\t\theader.image_type = 1; // 8 bit uncompressed TGA',b'\t\theader.image_type = 3; // grayscale, no palette')
replace(b'\theader.attributes = 0x20;',b'\theader.attributes = 0x20 | (header.pixel_size==32?8:0);')
replace(b'\tbuffer.EnsureCapacity( buffer.TellPut() + nSizeInBytes );',b'\tif (!buffer.IsValid() || buffer.TellPut()<0 || nSizeInBytes>INT_MAX-buffer.TellPut()-1) return false;\n\tbuffer.EnsureCapacity( buffer.TellPut() + nSizeInBytes + 1 );\n\tif (!buffer.IsValid()) return false;')
replace(b'\tbuffer.SeekPut( CUtlBuffer::SEEK_CURRENT, nSizeInBytes );\n\treturn true;',b'\tbuffer.SeekPut( CUtlBuffer::SEEK_CURRENT, nSizeInBytes );\n\treturn buffer.IsValid();')
p.write_bytes(data)
