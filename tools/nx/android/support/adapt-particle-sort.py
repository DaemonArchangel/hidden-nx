#!/usr/bin/env python3
"""Adapt the old render-list ABI, avoiding shared SIMD scratch and end-pointer misuse."""
import pathlib, sys
sort, render = map(pathlib.Path, sys.argv[1:])
data = sort.read_bytes()
anchor = b'static ALIGN16 ParticleRenderData_t s_SortedIndexList'
if data.count(anchor) != 1:
    raise SystemExit("unexpected particle sort anchor")
# Keep the pinned source's include preamble and replace the old global scratch
# implementation with a bounded reference implementation against Hidden's ABI.
data = data[:data.index(anchor)] + b'''
#include "particles/renderlist_core_nx.h"
#include <pthread.h>
#include <stdlib.h>

namespace {
pthread_key_t CreateRenderListKey()
{
    pthread_key_t key;
    if (pthread_key_create(&key, free) != 0)
        abort();
    return key;
}
ParticleRenderData_t *RenderListStorage()
{
    // Module-resident key; use the already audited C++ static guard path.
    // Workers must terminate before unloading this module.
    static const pthread_key_t key = CreateRenderListKey();
    auto *records = static_cast<ParticleRenderData_t *>(pthread_getspecific(key));
    if (!records)
    {
        records = static_cast<ParticleRenderData_t *>(malloc(sizeof(ParticleRenderData_t) * MAX_PARTICLES_IN_A_SYSTEM));
        if (!records || pthread_setspecific(key, records) != 0)
            abort();
    }
    return records;
}
}

int CParticleCollection::GenerateSortedIndexList(ParticleRenderData_t *out, Vector camera,
    CParticleVisibilityData *visibility, bool sorted)
{
    VPROF_BUDGET("CParticleCollection::GenerateSortedIndexList", VPROF_BUDGETGROUP_PARTICLE_RENDERING);
    if (m_nActiveParticles < 0 || m_nActiveParticles > MAX_PARTICLES_IN_A_SYSTEM)
        Error("Invalid particle render count\\\\n");
    const bool useVis = visibility && visibility->m_bUseVisibility;
    const float alphaVis = useVis ? visibility->m_flAlphaVisibility : 1;
    const float radiusVis = useVis ? visibility->m_flRadiusVisibility : 1;
    const float bias = visibility ? visibility->m_flCameraBias : 0;
    for (int i = 0; i < m_nActiveParticles; ++i)
    {
        ParticleRenderData_t &record = out[i];
        record = {};
        record.m_nIndex = i;
        if (sorted)
        {
            const Vector pos = GetVectorAttributeValue(PARTICLE_ATTRIBUTE_XYZ, i);
            record.m_flSortKey = hidden_nx_renderlist::DistanceKey(camera.x-pos.x, camera.y-pos.y, camera.z-pos.z, bias);
        }
        else
        {
            const float creation = GetFloatAttributeValue(PARTICLE_ATTRIBUTE_CREATION_TIME, i);
            record.m_flSortKey = isfinite(creation) ? creation : 0;
        }
        record.m_nAlpha = hidden_nx_renderlist::Alpha(GetFloatAttributeValue(PARTICLE_ATTRIBUTE_ALPHA,i),
            GetFloatAttributeValue(PARTICLE_ATTRIBUTE_ALPHA2,i), useVis, alphaVis);
        record.m_flRadius = hidden_nx_renderlist::Radius(GetFloatAttributeValue(PARTICLE_ATTRIBUTE_RADIUS,i), useVis, radiusVis);
    }
    if (sorted)
        std::sort(out, out + m_nActiveParticles, hidden_nx_renderlist::Less<ParticleRenderData_t>{});
    return m_nActiveParticles;
}

const ParticleRenderData_t *CParticleCollection::GetRenderList(IMatRenderContext *context,
    bool sorted, int *count, CParticleVisibilityData *visibility)
{
    ParticleRenderData_t *out = RenderListStorage();
    Vector camera;
    camera.Init();
    if (context)
        context->GetWorldSpaceCameraPosition(&camera);
    *count = GenerateSortedIndexList(out, camera, visibility, sorted && m_pDef->m_bShouldSort);
    return out + *count; // legacy callers decrement from the end
}
'''
sort.write_bytes(data)
data = render.read_bytes()
# Unsorted batch callers must index the actual record, not the one-past-end
# pointer returned by GetRenderList. Keep sorted decrement callers untouched.
for old in (
    b'RenderNonSpriteCardZRotating( meshBuilder, pCtx, info, hParticle, vecCameraPos, pSortList );',
    b'RenderNonSpriteCardOriented( meshBuilder, pCtx, info, hParticle, vecCameraPos, pSortList, false );',
    b'RenderSpriteCard( meshBuilder, pCtx, info, hParticle, pSortList, &vecCamera );',
    b'RenderSpriteTrail( meshBuilder, info, hParticle, vecCameraPos, flOODt, pSortList );',
):
    # Some sorted callers have identical invocation text; match the batch loop.
    anchor = b'for( int i = 0; i < nParticleCount; i++, hParticle++ )\n\t{\n\t\t' + old
    if data.count(anchor) != 1:
        raise SystemExit("unexpected unsorted batch anchor: " + repr(old))
    replacement = old.replace(b'pSortList', b'pSortList - nParticles + hParticle')
    data = data.replace(anchor, anchor[:-len(old)] + replacement, 1)
render.write_bytes(data)
