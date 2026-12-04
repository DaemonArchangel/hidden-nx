#!/usr/bin/env python3
"""Adapt the pinned model utility implementation to Hidden's CMDL layout."""
import pathlib
import sys

path = pathlib.Path(sys.argv[1])
text = path.read_bytes().decode("latin-1")
def edit(old, new):
    global text
    if text.count(old) != 1:
        raise SystemExit(f"unexpected MDL donor anchor: {old!r}")
    text = text.replace(old, new)

edit('#include "bone_setup.h"', '#include "bone_setup.h"\n#include "jigglebones.h"\n\n// Model previews retain Hidden-specific secondary bone state.\nstatic void ApplyPreviewJiggle(CJiggleBones *&state, int index, const mstudiobone_t *bone, matrix3x4_t &matrix)\n{\n    if (bone->proctype != STUDIO_PROC_JIGGLE || !bone->pProcedure())\n        return;\n    if (!state)\n        state = new CJiggleBones;\n    matrix3x4_t goal = matrix;\n    state->BuildJiggleTransformations(index, float(Plat_FloatTime()), static_cast<const mstudiojigglebone_t *>(bone->pProcedure()), goal, matrix, false);\n}')
edit("\tm_pProxyData = NULL;", "\tm_pProxyData = NULL;\n\tm_pJiggleBones = NULL;")
edit("void CMDL::UnreferenceMDL()\n{", "void CMDL::UnreferenceMDL()\n{\n\tdelete m_pJiggleBones;\n\tm_pJiggleBones = NULL;")
edit("\t\t\tConcatTransforms( pBoneToWorld[ studioHdr.pBone(i)->parent ], boneMatrix, pBoneToWorld[i] );\n\t\t}\n\t}", "\t\t\tConcatTransforms( pBoneToWorld[ studioHdr.pBone(i)->parent ], boneMatrix, pBoneToWorld[i] );\n\t\t}\n\t\tApplyPreviewJiggle(m_pJiggleBones, i, studioHdr.pBone(i), pBoneToWorld[i]);\n\t}")
edit("\t\t\t\tConcatTransforms( pMergeBoneToWorld[pMergeBones[iMergeBone].parent], matBone, pMergeBoneToWorld[iMergeBone] );\n\t\t\t}\n\t\t}", "\t\t\t\tConcatTransforms( pMergeBoneToWorld[pMergeBones[iMergeBone].parent], matBone, pMergeBoneToWorld[iMergeBone] );\n\t\t\t}\n\t\t\tApplyPreviewJiggle(m_pJiggleBones, iMergeBone, &pMergeBones[iMergeBone], pMergeBoneToWorld[iMergeBone]);\n\t\t}")
path.write_bytes(text.encode("latin-1"))
