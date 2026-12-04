#!/usr/bin/env python3
"""Pinned donor RNG: preserve normal Source sequences, avoid signed overflow."""
import pathlib
import sys

path = pathlib.Path(sys.argv[1])
text = path.read_text()
for old, new in [
    ("m_idum = ( ( iSeed < 0 ) ? iSeed : -iSeed );",
     "m_idum = ( iSeed == (-2147483647 - 1) ) ? -1 : ( ( iSeed < 0 ) ? iSeed : -iSeed );"),
    ("unsigned int x = iHigh-iLow+1;",
     "unsigned int x = static_cast<unsigned int>(static_cast<int64>(iHigh) - iLow + 1);"),
    ("return iLow + (n % x);",
     "return static_cast<int>(static_cast<int64>(iLow) + (n % x));"),
]:
    if text.count(old) != 1:
        raise SystemExit("Unexpected pinned RNG source anchor: " + old)
    text = text.replace(old, new)
path.write_text(text)
