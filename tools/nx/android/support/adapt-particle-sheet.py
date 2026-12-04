#!/usr/bin/env python3
"""Preserve donor sheet interpolation while bounding all asset-derived indices."""
import pathlib, sys
path = pathlib.Path(sys.argv[1])
data = path.read_bytes()
def replace(old, new):
    global data
    if data.count(old) != 1:
        raise SystemExit("unexpected particle sheet adaptation anchor")
    data = data.replace(old, new, 1)

replace(b'#include "psheet.h"', b'#include "psheet.h"\n#include "particles/sheet_validate_nx.h"')
replace(b'\tmemset( m_bClamp, 0, sizeof( m_bClamp ) );\n}', b'\tmemset( m_bClamp, 0, sizeof( m_bClamp ) );\n\tmemset( m_bSequenceIsCopyOfAnotherSequence, 0, sizeof( m_bSequenceIsCopyOfAnotherSequence ) );\n\tmemset( m_nNumFrames, 0, sizeof( m_nNumFrames ) );\n\tmemset( m_flFrameSpan, 0, sizeof( m_flFrameSpan ) );\n}')
replace(b'\t// lets read a sheet\n\tbuf.ActivateByteSwappingIfBigEndian();', b'\tmemset( m_nNumFrames, 0, sizeof( m_nNumFrames ) );\n\tmemset( m_flFrameSpan, 0, sizeof( m_flFrameSpan ) );\n\t// Validate the complete immutable input before allocating any samples.\n\tbuf.ActivateByteSwappingIfBigEndian();\n\tconst int start = buf.TellGet();\n\tif ( !hidden_nx_sheet::Validate(buf, MAX_SEQUENCES, SEQUENCE_SAMPLE_COUNT, MAX_IMAGES_PER_FRAME_ON_DISK) )\n\t{\n\t\tWarning("Invalid particle sheet rejected\\n");\n\t\treturn;\n\t}\n\tbuf.SeekGet(CUtlBuffer::SEEK_HEAD, start);')
replace(b'\t\tint fTotalSequenceTime = buf.GetFloat();', b'\t\tfloat fTotalSequenceTime = buf.GetFloat();')
replace(b'\t\t\t\tSequenceSampleTextureCoords_t &s=seq.m_TextureCoordData[nImage];', b'\t\t\t\t// Consume every on-disk rectangle; retain only the supported two.\n\t\t\t\tSequenceSampleTextureCoords_t discarded = {};\n\t\t\t\tSequenceSampleTextureCoords_t &s = nImage < MAX_IMAGES_PER_FRAME_IN_MEMORY ? seq.m_TextureCoordData[nImage] : discarded;')
replace(b'\t\t\tSheetSequenceSample_t &seq = Samples[ nFrm ];', b'\t\t\tSheetSequenceSample_t &seq = Samples[ nFrm ];\n\t\t\tmemset(&seq, 0, sizeof(seq));')
replace(b'\t\t\t\tm_nNumFrames[i] = m_nNumFrames[nFirstSequence];', b'\t\t\t\tm_nNumFrames[i] = m_nNumFrames[nFirstSequence];\n\t\t\t\tm_flFrameSpan[i] = m_flFrameSpan[nFirstSequence];')
path.write_bytes(data)
