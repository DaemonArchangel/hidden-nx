#pragma once
#include <stddef.h>
#include <stdint.h>

namespace hidden_nx_tga
{
constexpr size_t MaxBytes = 64u*1024u*1024u;
struct Header {
    unsigned width,height,type,bits,flags,id,first,colors,paletteBytes;
    bool indexed,rle,gray;
};
inline unsigned LE16(const uint8_t *p) { return unsigned(p[0]) | unsigned(p[1])<<8; }
inline bool Parse(const uint8_t *p,size_t n,Header &h)
{
    if (!p || n<18) return false;
    Header v{};
    v.id=p[0]; v.type=p[2]; v.first=LE16(p+3); v.colors=LE16(p+5);
    v.width=LE16(p+12); v.height=LE16(p+14); v.bits=p[16]; v.flags=p[17];
    v.indexed=v.type==1||v.type==9;
    v.gray=v.type==3||v.type==11;
    v.rle=v.type==9||v.type==10||v.type==11;
    if (!v.indexed&&!v.gray&&v.type!=2&&v.type!=10) return false;
    if (!v.width||!v.height||size_t(v.width)>MaxBytes/4/v.height||(v.flags&0xc0)) return false;
    if (v.indexed) {
        if (p[1]!=1||v.bits!=8||!v.colors||v.first+v.colors>256||
            (p[7]!=8&&p[7]!=24&&p[7]!=32)) return false;
        v.paletteBytes=p[7]/8;
    } else if (p[1]!=0||v.colors||(v.gray?v.bits!=8:(v.bits!=24&&v.bits!=32))) return false;
    h=v; return true;
}
inline bool Decode(const uint8_t *p,size_t n,uint8_t *out,size_t cap,size_t &used)
{
    Header h{};
    if (!Parse(p,n,h)||!out) return false;
    const size_t count=size_t(h.width)*h.height;
    if (cap<count*4) return false;
    size_t pos=18;
    if (h.id>n-pos) return false;
    pos+=h.id;
    const size_t palSize=size_t(h.colors)*h.paletteBytes;
    if (palSize>n-pos) return false;
    const uint8_t *palette=p+pos; pos+=palSize;
    const size_t pixelBytes=h.bits/8;
    auto pixel=[&](uint8_t rgba[4])->bool {
        if (pixelBytes>n-pos) return false;
        const uint8_t *s=p+pos; pos+=pixelBytes;
        unsigned bytes=unsigned(pixelBytes);
        if (h.indexed) {
            if (*s<h.first||unsigned(*s)-h.first>=h.colors) return false;
            s=palette+(unsigned(*s)-h.first)*h.paletteBytes; bytes=h.paletteBytes;
        }
        rgba[0]=bytes==1?s[0]:s[2];
        rgba[1]=bytes==1?s[0]:s[1];
        rgba[2]=s[0]; rgba[3]=bytes==4?s[3]:255;
        return true;
    };
    size_t i=0;
    while (i<count) {
        unsigned run=1; bool repeat=false;
        if (h.rle) {
            if (pos==n) return false;
            const unsigned packet=p[pos++];
            run=(packet&127)+1; repeat=(packet&128)!=0;
            if (run>count-i) return false;
        }
        uint8_t rgba[4];
        if (repeat&&!pixel(rgba)) return false;
        for (unsigned k=0;k<run;++k,++i) {
            if (!repeat&&!pixel(rgba)) return false;
            size_t x=i%h.width,y=i/h.width;
            if (h.flags&16) x=h.width-1-x;
            if (!(h.flags&32)) y=h.height-1-y;
            uint8_t *dst=out+4*(y*h.width+x);
            for (unsigned c=0;c<4;++c) dst[c]=rgba[c];
        }
    }
    used=pos; return true;
}
}
