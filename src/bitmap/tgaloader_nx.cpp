// Bounded PC TGA reader for Hidden ARM64; Source's real conversion functions
// are used after decoding. No shared palette, RLE state or row scratch.
#include "bitmap/tgaloader.h"
#include "bitmap/tga_decode_nx.h"
#include "bitmap/resample_bounds_nx.h"
#include "tier1/utlbuffer.h"
#include "tier2/tier2.h"
#include "filesystem.h"
#include <memory>
#include <stdlib.h>

namespace TGALoader
{
namespace
{
using Bytes=std::unique_ptr<unsigned char,decltype(&free)>;
Bytes Allocate(size_t n) { return Bytes(static_cast<unsigned char*>(malloc(n)),&free); }
bool ReadFile(const char *name, bool headerOnly, Bytes &data, int &size)
{
    if (!name||!g_pFullFileSystem) return false;
    auto file=g_pFullFileSystem->Open(name,"rb");
    if (!file) return false;
    const unsigned length=g_pFullFileSystem->Size(file);
    const unsigned want=headerOnly?18u:length;
    bool ok=length>=18 && want<=hidden_nx_tga::MaxBytes;
    if (ok) {
        data=Allocate(want);
        ok=data && g_pFullFileSystem->Read(data.get(),want,file)==int(want);
    }
    g_pFullFileSystem->Close(file);
    if (ok) size=int(want);
    return ok;
}
bool Info(const unsigned char *p,size_t n,int *w,int *h,ImageFormat *fmt,float *gamma)
{
    hidden_nx_tga::Header header{};
    if (!w||!h||!fmt||!gamma||!hidden_nx_tga::Parse(p,n,header)) return false;
    *w=header.width; *h=header.height;
    *fmt=header.indexed||header.gray?IMAGE_FORMAT_I8:
        header.bits==32?IMAGE_FORMAT_ABGR8888:IMAGE_FORMAT_BGR888;
    *gamma=ARTWORK_GAMMA; return true;
}
bool ReadBuffer(CUtlBuffer &buf,Bytes &data,int &size)
{
    const int start=buf.TellGet(), end=buf.TellMaxPut();
    if (!buf.IsValid()||start<0||end<start||end-start<18||
        size_t(end-start)>hidden_nx_tga::MaxBytes) return false;
    size=end-start; data=Allocate(size);
    if (!data) return false;
    buf.Get(data.get(),size);
    return buf.IsValid();
}
bool DecodeRGBA(const unsigned char *p,size_t n,Bytes &rgba,hidden_nx_tga::Header &h,size_t &used)
{
    if (!hidden_nx_tga::Parse(p,n,h)) return false;
    const size_t count=size_t(h.width)*h.height*4;
    rgba=Allocate(count);
    return rgba && hidden_nx_tga::Decode(p,n,rgba.get(),count,used);
}
bool LoadPixels(const unsigned char *data,size_t size,CUtlMemory<unsigned char> &output,int &w,int &h,size_t &used)
{
    Bytes rgba(nullptr,&free);
    hidden_nx_tga::Header header{};
    if (!DecodeRGBA(data,size,rgba,header,used)) return false;
    const int bytes=int(size_t(header.width)*header.height*4);
    output.EnsureCapacity(bytes);
    if (!output.Base()||output.NumAllocated()<bytes) return false;
    memcpy(output.Base(),rgba.get(),bytes);
    w=header.width; h=header.height;
    return true;
}
}
int TGAHeaderSize() { return 18; }
bool GetInfo(CUtlBuffer &buf,int *w,int *h,ImageFormat *fmt,float *gamma)
{
    unsigned char header[18];
    buf.Get(header,sizeof(header));
    return buf.IsValid()&&Info(header,sizeof(header),w,h,fmt,gamma);
}
bool GetInfo(const char *name,int *w,int *h,ImageFormat *fmt,float *gamma)
{
    Bytes data(nullptr,&free); int size=0;
    return ReadFile(name,true,data,size)&&Info(data.get(),size,w,h,fmt,gamma);
}
bool LoadRGBA8888(CUtlBuffer &buf,CUtlMemory<unsigned char> &output,int &w,int &h)
{
    Bytes data(nullptr,&free); int size=0; size_t used=0;
    const int start=buf.TellGet();
    int decodedWidth=0,decodedHeight=0;
    if (!ReadBuffer(buf,data,size)||!LoadPixels(data.get(),size,output,decodedWidth,decodedHeight,used)) return false;
    buf.SeekGet(CUtlBuffer::SEEK_HEAD,start+int(used));
    if (!buf.IsValid()) return false;
    w=decodedWidth; h=decodedHeight; return true;
}
bool LoadRGBA8888(const char *name,CUtlMemory<unsigned char> &output,int &w,int &h)
{
    Bytes data(nullptr,&free); int size=0;
    if (!ReadFile(name,false,data,size)) return false;
    size_t used=0;
    return LoadPixels(data.get(),size,output,w,h,used);
}
namespace
{
bool LoadConverted(unsigned char *out,const unsigned char *data,size_t size,int w,int h,ImageFormat fmt,float gamma,bool mipmap,size_t &used)
{
    if (!out||fmt<=IMAGE_FORMAT_UNKNOWN||fmt>=NUM_IMAGE_FORMATS||
        !hidden_nx_resample::Gamma(ARTWORK_GAMMA,gamma)) return false;
    // This API provides no destination byte count; require exact dimensions.
    Bytes rgba(nullptr,&free);
    hidden_nx_tga::Header header{};
    if (!hidden_nx_tga::Parse(data,size,header)||w!=int(header.width)||h!=int(header.height)||
        !DecodeRGBA(data,size,rgba,header,used)) return false;
    const unsigned bytes=ImageLoader::SizeInBytes(fmt);
    // Only admit uncompressed positive-size destinations in this path for now.
    if (ImageLoader::IsCompressed(fmt)||!bytes||
        !hidden_nx_resample::ImageSize(w,h,1,bytes)) return false;
    if (mipmap&&((w&(w-1))||(h&(h-1)))) return false;
    Bytes scratch=Allocate(size_t(w)*h*4);
    if (!scratch) return false;
    for (int dw=w,dh=h;;dw=dw>1?dw/2:1,dh=dh>1?dh/2:1) {
        ImageLoader::ResampleInfo_t info;
        info.m_pSrc=rgba.get(); info.m_pDest=scratch.get();
        info.m_nSrcWidth=w; info.m_nSrcHeight=h;
        info.m_nDestWidth=dw; info.m_nDestHeight=dh;
        info.m_flSrcGamma=ARTWORK_GAMMA; info.m_flDestGamma=gamma;
        if (!ImageLoader::ResampleRGBA8888(info)||
            !ImageLoader::ConvertImageFormat(scratch.get(),IMAGE_FORMAT_RGBA8888,out,fmt,dw,dh))
            return false;
        if (!mipmap||(dw==1&&dh==1)) break;
        out+=size_t(dw)*dh*bytes;
    }
    return true;
}
}
bool Load(unsigned char *out,CUtlBuffer &buf,int w,int h,ImageFormat fmt,float gamma,bool mipmap)
{
    Bytes data(nullptr,&free); int size=0; size_t used=0;
    const int start=buf.TellGet();
    if (!ReadBuffer(buf,data,size)||!LoadConverted(out,data.get(),size,w,h,fmt,gamma,mipmap,used))
        return false;
    buf.SeekGet(CUtlBuffer::SEEK_HEAD,start+int(used));
    return buf.IsValid();
}
bool Load(unsigned char *out,const char *name,int w,int h,ImageFormat fmt,float gamma,bool mipmap)
{
    Bytes data(nullptr,&free); int size=0;
    if (!ReadFile(name,false,data,size)) return false;
    size_t used=0;
    return LoadConverted(out,data.get(),size,w,h,fmt,gamma,mipmap,used);
}
}
