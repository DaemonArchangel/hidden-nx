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
path.write_bytes(data)
