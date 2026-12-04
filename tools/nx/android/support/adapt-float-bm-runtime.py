#!/usr/bin/env python3
"""Retain only the pinned bitmap ownership functions needed by runtime HDR conversion.

The rest of float_bm.cpp consists of offline image manipulation and file
utilities, including a constructor that calls exit() on malformed input.
Do not pull those unrelated functions into the game module.
"""
import pathlib, sys
p = pathlib.Path(sys.argv[1])
data = p.read_bytes()
functions = [
    b"""FloatBitMap_t::FloatBitMap_t(int width, int height)
{
	RGBAData=0;
	AllocateRGB(width,height);
}""",
    b"""FloatBitMap_t::FloatBitMap_t(FloatBitMap_t const *orig)
{
	RGBAData=0;
	AllocateRGB(orig->Width,orig->Height);
	memcpy(RGBAData,orig->RGBAData,Width*Height*sizeof(float)*4);
}""",
    b"""FloatBitMap_t::~FloatBitMap_t(void)
{
	if (RGBAData)
		delete[] RGBAData;
}""",
]
for definition in functions:
    if data.count(definition) != 1:
        raise SystemExit("unexpected pinned float bitmap ownership definition")
# Keep the upstream copyright/purpose banner.
prefix = data[:data.index(b'#include <tier0/platform.h>')]
p.write_bytes(prefix + b'#include "bitmap/float_bm.h"\n#include <string.h>\n\n'
              + b'\n\n'.join(functions) + b'\n')
