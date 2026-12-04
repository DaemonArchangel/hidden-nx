#!/usr/bin/env python3
"""Initial ARM64 particle core adaptation against Hidden's newer header."""
import pathlib, sys

path = pathlib.Path(sys.argv[1])
data = path.read_bytes()
def replace(old, new):
    global data
    if data.count(old) != 1:
        raise SystemExit("unexpected particle core adaptation anchor")
    data = data.replace(old, new, 1)

# Hidden adds velocity/radius/density/duration and active control point.
# Do not erase the default density of 1 with the older raw memset.
replace(
    b'\tmemset( m_ControlPoints, 0, sizeof(m_ControlPoints) );',
    b'\tm_nTargetCP = 0;\n\tfor ( int i = 0; i < MAX_PARTICLE_CONTROL_POINTS; ++i )\n\t\tm_ControlPoints[i] = CParticleControlPoint{};'
)
# A rejected sheet must never be returned to rendering code.
replace(
    b'\t\tpNewSheet = new CSheet( bufLoad );',
    b'\t\tpNewSheet = new CSheet( bufLoad );\n\t\tif ( !pNewSheet->m_pSamples[0] )\n\t\t{\n\t\t\tdelete pNewSheet;\n\t\t\tpNewSheet = NULL;\n\t\t}'
)
# The donor's name and ID maps own disjoint definitions. Release both.
replace(
    b'class CParticleSystemDictionary\n{',
    b'#include "particles/dictionary_lifecycle_nx.h"\n\nclass CParticleSystemDictionary\n{'
)
replace(
    b'\tint nCount = m_ParticleIdMap.Count();\n\tfor ( int i = 0; i < nCount; ++i )\n\t{\n\t\tdelete m_ParticleIdMap[i];\n\t}',
    b'\thidden_nx_particle_dictionary::Destroy(Count(), [this](int i) { return GetParticleSystem(i); });\n\thidden_nx_particle_dictionary::Destroy(NameCount(), [this](int i) { return FindParticleSystem(static_cast<ParticleSystemHandle_t>(i)); });'
)
# Null name slots are possible during definition replacement.
replace(
    b'\t\tm_pParticleSystemDictionary->FindParticleSystem( h )->Uncache();',
    b'\t\tif ( CParticleSystemDefinition *pDef = m_pParticleSystemDictionary->FindParticleSystem( h ) )\n\t\t\tpDef->Uncache();'
)
# LevelShutdown calls UncacheAllParticleSystems then RecreateDictionary.
# Never delete a definition with live external collection ownership.
replace(
    b'void CParticleSystemMgr::UncacheAllParticleSystems()\n{',
    b'''void CParticleSystemMgr::RecreateDictionary()
{
    if (!m_pParticleSystemDictionary)
        return; // Init owns initial dictionary creation.
    using hidden_nx_particle_dictionary::HasLive;
    auto *old = m_pParticleSystemDictionary;
    if (HasLive(old->Count(), [old](int i) { return old->GetParticleSystem(i); }) ||
        HasLive(old->NameCount(), [old](int i) { return old->FindParticleSystem(static_cast<ParticleSystemHandle_t>(i)); }))
    {
        Warning("Particle dictionary reset deferred: live collections remain\\n");
        return;
    }
    // Preserve registered operators and engine query ownership across maps.
    auto *replacement = new CParticleSystemDictionary;
    UncacheAllParticleSystems();
    m_RenderCache.Purge();
    m_pParticleSystemDictionary = replacement;
    delete old;
}

void CParticleSystemMgr::UncacheAllParticleSystems()
{'''
)
# SWDS still parses particle definitions, but must not assume a renderer or
# a hardware configuration service exists in the server's factory list.
replace(
    b'\tm_bShouldLoadSheets = true;',
    b'#ifdef SWDS\n\tm_bShouldLoadSheets = false;\n#else\n\tm_bShouldLoadSheets = true;\n#endif'
)
replace(
    b'\tif ( !g_pMaterialSystem->QueryInterface( MATERIAL_SYSTEM_INTERFACE_VERSION ) )',
    b'#ifndef SWDS\n\tif ( !g_pMaterialSystem || !g_pMaterialSystemHardwareConfig || !g_pMaterialSystem->QueryInterface( MATERIAL_SYSTEM_INTERFACE_VERSION ) )'
)
replace(
    b'\tif ( m_bUsingDefaultQuery && pQuery )',
    b'#endif\n\tif ( !g_pFullFileSystem )\n\t{\n\t\tWarning("Particle initialization requires the filesystem interface\\n");\n\t\treturn false;\n\t}\n\tif ( m_bUsingDefaultQuery && pQuery )'
)
replace(
    b'\t\tif( g_pMaterialSystemHardwareConfig->GetDXSupportLevel() >= 90 )',
    b'#ifndef SWDS\n\t\tif( g_pMaterialSystemHardwareConfig->GetDXSupportLevel() >= 90 )'
)
replace(
    b'\t\tSeedRandSIMD( 12345678 );',
    b'#endif\n\t\tSeedRandSIMD( 12345678 );'
)
replace(
    b'\t// Names starting with a \'!\' are always precached.',
    b'\tif (!pFileName || !*pFileName || !g_pFullFileSystem)\n\t\treturn false;\n\t// Names starting with a \'!\' are always precached.'
)
replace(
    b'\tif ( IsPC() )\n\t{\n\t\t// Look for fallback particle systems',
    b'\tif ( IsPC() && g_pMaterialSystemHardwareConfig )\n\t{\n\t\t// Look for fallback particle systems'
)
replace(
    b'\tm_bShouldLoadSheets = bLoadSheets;',
    b'#ifdef SWDS\n\t(void)bLoadSheets;\n\tm_bShouldLoadSheets = false;\n#else\n\tm_bShouldLoadSheets = bLoadSheets;\n#endif'
)
path.write_bytes(data)
