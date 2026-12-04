// Guest Linux memory information. These are NOT native Horizon heap counters.
#pragma once
#include <stddef.h>
#include <stdint.h>
#include <limits.h>
namespace hidden_nx_meminfo
{
struct Memory { unsigned totalMb, availableMb; };
inline bool Parse(const char *data,size_t length,Memory &out)
{
    if (!data) return false;
    uint64_t values[3]={};
    bool present[3]={};
    const char *const keys[]={"MemTotal:","MemAvailable:","MemFree:"};
    for (size_t offset=0;offset<length;) {
        size_t end=offset;
        while (end<length&&data[end]!='\n') ++end;
        if (end==length) return false; // refuse truncated input
        for (unsigned k=0;k<3;++k) {
            size_t i=offset,j=0;
            while (i<end&&keys[k][j]&&data[i]==keys[k][j]) { ++i; ++j; }
            if (keys[k][j]) continue;
            if (present[k]) return false;
            while (i<end&&(data[i]==' '||data[i]=='\t')) ++i;
            uint64_t value=0;
            bool digits=false;
            while (i<end&&data[i]>='0'&&data[i]<='9') {
                unsigned digit=unsigned(data[i++]-'0');
                if (value>(UINT64_MAX-digit)/10) return false;
                value=value*10+digit; digits=true;
            }
            while (i<end&&(data[i]==' '||data[i]=='\t')) ++i;
            if (!digits||end-i<2||data[i]!='k'||data[i+1]!='B') return false;
            i+=2;
            while (i<end&&(data[i]==' '||data[i]=='\t'||data[i]=='\r')) ++i;
            if (i!=end) return false;
            values[k]=value; present[k]=true;
        }
        offset=end+1;
    }
    if (!present[0]||(!present[1]&&!present[2])||values[0]<1024) return false;
    const uint64_t available=present[1]?values[1]:values[2];
    if (available>values[0]||values[0]/1024>UINT_MAX) return false;
    out={unsigned(values[0]/1024),unsigned(available/1024)};
    return true;
}
}
