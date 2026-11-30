#!/usr/bin/env python3
"""Stage dispatcher — reads pipeline/MODE.txt and runs that stage.

Modes: probe | voice
Keeping one entry point means the workflow file never changes between runs.
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

mode = (open("pipeline/MODE.txt", encoding="utf-8").read().strip()
        if os.path.exists("pipeline/MODE.txt") else "voice")
print("MODE:", mode, flush=True)

if mode == "probe":
    import probe
    raise SystemExit(probe.main())

import voice
raise SystemExit(voice.main())
