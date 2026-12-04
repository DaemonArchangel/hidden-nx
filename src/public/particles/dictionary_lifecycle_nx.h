// The dictionary owns separate ID-only and name-only definition groups.
#pragma once
namespace hidden_nx_particle_dictionary
{
template<class Getter>
bool HasLive(int count, Getter get)
{
    for (int i = 0; i < count; ++i)
    {
        auto *definition = get(i);
        if (definition && definition->FirstCollection())
            return true;
    }
    return false;
}
template<class Getter>
void Destroy(int count, Getter get)
{
    for (int i = 0; i < count; ++i)
        delete get(i);
}
}
