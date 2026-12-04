#!/usr/bin/env python3
"""Correct the pinned VProf summary's percentage units without changing its ABI."""
import pathlib
import sys

path = pathlib.Path(sys.argv[1])
source = path.read_text()
before = "double timeAccountedFor = 100.0 - ( m_Root.GetTotalTimeLessChildren() / m_Root.GetTotalTime() );"
after = "double timeAccountedFor = 100.0 * ( 1.0 - m_Root.GetTotalTimeLessChildren() / m_Root.GetTotalTime() );"
if source.count(before) != 1:
    raise SystemExit("unexpected VProf percentage anchor")
source = source.replace(before, after)
before = "min( 100.0, timeAccountedFor )"
after = "max( 0.0, min( 100.0, timeAccountedFor ) )"
if source.count(before) != 1:
    raise SystemExit("unexpected VProf percentage output anchor")
path.write_text(source.replace(before, after))
