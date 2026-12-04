#!/usr/bin/env python3
"""Remove shared writable scratch and bound the pinned resampling implementation."""
import pathlib, sys
path = pathlib.Path(sys.argv[1])
data = path.read_bytes()
def replace(old,new):
    global data
    if data.count(old)!=1:
        raise SystemExit("unexpected resampler anchor: "+repr(old))
    data=data.replace(old,new)
replace(b'#include "bitmap/imageformat.h"',b'#include "bitmap/imageformat.h"\n#include "bitmap/resample_bounds_nx.h"\n#include <memory>\n#include <stdlib.h>')
replace(b'''	static unsigned char gamma[256];
	static float lastSrcGamma = -1;
	static float lastDstGamma = -1;

	if (lastSrcGamma != srcGamma || lastDstGamma != dstGamma)
	{
		ConstructGammaTable( gamma, srcGamma, dstGamma );
		lastSrcGamma = srcGamma;
		lastDstGamma = dstGamma;
	}''',b'''	unsigned char gamma[256];
	ConstructGammaTable( gamma, srcGamma, dstGamma );''')
replace(b'''	static float gammaToLinear[256];
	static float lastSrcGamma = -1;

	if (lastSrcGamma != info.m_flSrcGamma)
	{
		ConstructFloatGammaTable( gammaToLinear, info.m_flSrcGamma, 1.0f );
		lastSrcGamma =  info.m_flSrcGamma;
	}''',b'''	float gammaToLinear[256];
	ConstructFloatGammaTable( gammaToLinear, info.m_flSrcGamma, 1.0f );''')
replace(b'''	float* pTempMemory = 0;
	float* pTempInvMemory = 0;
	static float* kernelCache[10] = { 0, 0, 0, 0, 0, 0, 0, 0, 0, 0 };
	static float* pInvKernelCache[10] = { 0, 0, 0, 0, 0, 0, 0, 0, 0, 0 };''',b'''	std::unique_ptr<float, decltype(&free)> tempMemory(nullptr, &free);
	std::unique_ptr<float, decltype(&free)> tempInvMemory(nullptr, &free);''')
start=b'\t\t// Cache the filter (2d kernels only)....'
end=b'\n\t}\n\telse\n\t{\n\t\t// Compute a kernel...'
if data.count(start)!=1:
    raise SystemExit("unexpected kernel cache")
i=data.index(start)
j=data.index(end,i)
data=data[:i]+b'''        // Per-call scratch: no persistent large cache or concurrent writers.
        if (!hidden_nx_resample::KernelSize(kernel.m_nWidth, kernel.m_nHeight, kernel.m_nDepth))
            return false;
        const size_t count = size_t(kernel.m_nWidth)*kernel.m_nHeight*kernel.m_nDepth;
        tempMemory.reset(static_cast<float *>(malloc(count*sizeof(float))));
        tempInvMemory.reset(static_cast<float *>(malloc(count*sizeof(float))));
        if (!tempMemory || !tempInvMemory)
            return false;
        GenerateNiceFilter(wratio, hratio, dratio, kernel.m_nDiameter, tempMemory.get(), tempInvMemory.get());
        kernel.m_pKernel = tempMemory.get();
        kernel.m_pInvKernel = tempInvMemory.get();'''+data[j:]
replace(b'''\t\tif (pTempMemory)
\t\t{
\t\t\tdelete[] pTempMemory;
\t\t}''',b'')
replace(b'\t\tpAlphaResult = (float*)malloc( nSize );\n\t\tmemset',b'\t\tpAlphaResult = (float*)malloc( nSize );\n\t\tif (!pAlphaResult) return false;\n\t\tmemset')
replace(b'bool ResampleRGBA8888( const ResampleInfo_t& info )\n{',b'''bool ResampleRGBA8888( const ResampleInfo_t& info )
{
    if (!info.m_pSrc || !info.m_pDest ||
        !hidden_nx_resample::ImageSize(info.m_nSrcWidth,info.m_nSrcHeight,info.m_nSrcDepth,4) ||
        !hidden_nx_resample::ImageSize(info.m_nDestWidth,info.m_nDestHeight,info.m_nDestDepth,4) ||
        !hidden_nx_resample::Gamma(info.m_flSrcGamma,info.m_flDestGamma))
        return false;''')
# Avoid overflowing kernel diameter multiplication before checking the total.
replace(b'\t\tkernel.m_nDiameter = 6;',b'\t\tkernel.m_nDiameter = 6;\n\t\tif (wratio > INT_MAX/6 || hratio > INT_MAX/6 || dratio > INT_MAX/6) return false;')
# HDR routines only implement 2D integer downsampling, not arbitrary volumes.
for name,width in [(b'ResampleRGBA16161616',8),(b'ResampleRGB323232F',12),(b'ResampleRGBA32323232F',16)]:
    old=b'bool '+name+b'( const ResampleInfo_t& info )\n{'
    new=old+b'''
    if (!info.m_pSrc || !info.m_pDest ||
        info.m_nSrcDepth != 1 || info.m_nDestDepth != 1 ||
        !hidden_nx_resample::ImageSize(info.m_nSrcWidth,info.m_nSrcHeight,1,'''+str(width).encode()+b''') ||
        !hidden_nx_resample::ImageSize(info.m_nDestWidth,info.m_nDestHeight,1,'''+str(width).encode()+b''') ||
        info.m_nSrcWidth < info.m_nDestWidth || info.m_nSrcHeight < info.m_nDestHeight ||
        info.m_nSrcWidth % info.m_nDestWidth || info.m_nSrcHeight % info.m_nDestHeight)
        return false;'''
    replace(old,new)
path.write_bytes(data)
