"""
Boot FastAPI for admin/report demos when MediaPipe/TF/NumPy stacks are broken.

Stubs heavy optional ML imports, then launches uvicorn on :8000.
"""

from __future__ import annotations

import sys
from pathlib import Path
from unittest.mock import MagicMock

BACKEND_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BACKEND_ROOT))

for mod in (
    "mediapipe",
    "cv2",
    "librosa",
    "opensmile",
    "tensorflow",
    "tensorflow.python",
    "deepface",
    "torch",
    "vosk",
    "soundfile",
    "dlib",
    "scipy",
    "scipy.signal",
    "scipy.stats",
    "sklearn",
    "skimage",
):
    sys.modules.setdefault(mod, MagicMock())

# Keep numpy real if importable; otherwise stub
try:
    import numpy  # noqa: F401
except Exception:
    sys.modules["numpy"] = MagicMock()


if __name__ == "__main__":
    # Import app in-process after stubs are registered (string import can miss stubs)
    from app.main import app
    import uvicorn

    uvicorn.run(app, host="0.0.0.0", port=8000, reload=False)
