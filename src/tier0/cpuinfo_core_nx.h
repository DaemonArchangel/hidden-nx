// Parse the CPU topology advertised by the guest /proc bridge.
// No x86 feature emulation or physical frequency inference.
#pragma once
#include <stddef.h>
#include <stdint.h>
namespace hidden_nx_cpuinfo
{
struct CPU
{
    unsigned cores;
    char model[96];
    bool armImplementer;
};
inline bool Space(char c) { return c==' '||c=='\t'||c=='\r'; }
inline bool Equal(const char *p,size_t n,const char *key)
{
    size_t i=0;
    while(i<n&&key[i]&&p[i]==key[i]) ++i;
    return i==n&&key[i]==0;
}
inline bool Parse(const char *data,size_t size,CPU &out)
{
    if (!data) return false;
    CPU result{};
    bool ids[256]={};
    bool haveModel=false, haveImplementer=false;
    for(size_t offset=0;offset<size;) {
        size_t end=offset;
        while(end<size&&data[end]!='\n') ++end;
        if(end==size) return false;
        size_t colon=offset;
        while(colon<end&&data[colon]!=':') ++colon;
        if(colon<end) {
            size_t keyEnd=colon, value=colon+1, valueEnd=end;
            while(keyEnd>offset&&Space(data[keyEnd-1])) --keyEnd;
            while(value<end&&Space(data[value])) ++value;
            while(valueEnd>value&&Space(data[valueEnd-1])) --valueEnd;
            if(Equal(data+offset,keyEnd-offset,"processor")) {
                if(value==valueEnd) return false;
                unsigned id=0;
                for(size_t i=value;i<valueEnd;++i) {
                    if(data[i]<'0'||data[i]>'9') return false;
                    unsigned digit=unsigned(data[i]-'0');
                    if(id>(255-digit)/10) return false;
                    id=id*10+digit;
                }
                if(ids[id]||result.cores==255) return false;
                ids[id]=true; ++result.cores;
            } else if(Equal(data+offset,keyEnd-offset,"model name")) {
                const size_t count=valueEnd-value;
                if(!count||count>=sizeof(result.model)) return false;
                for(size_t i=0;i<count;++i) {
                    char c=data[value+i];
                    if(c<32||c>126) return false;
                    if(haveModel&&result.model[i]!=c) return false;
                    result.model[i]=c;
                }
                if(haveModel&&result.model[count]!=0) return false;
                result.model[count]=0; haveModel=true;
            } else if(Equal(data+offset,keyEnd-offset,"CPU implementer")) {
                const bool arm=Equal(data+value,valueEnd-value,"0x41");
                if(haveImplementer&&result.armImplementer!=arm) return false;
                result.armImplementer=arm; haveImplementer=true;
            }
        }
        offset=end+1;
    }
    if(!result.cores||!haveModel) return false;
    out=result;
    return true;
}
}
