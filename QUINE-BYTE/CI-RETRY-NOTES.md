# CI retry note

The first run exposed a working-directory error in `scripts/crosscheck.py`. The Node subprocess now executes from the repository root. This file records the corrective rerun trigger.
