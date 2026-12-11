"""Save and load camera calibrations as YAML.

A calibration file holds everything geolocate.CameraIntrinsics needs, plus how
good the calibration was. Example file:

    model: equidistant
    width: 1280
    height: 720
    K:            # 3x3 camera matrix, pixels: [[fx, 0, cx], [0, fy, cy], [0, 0, 1]]
      - [400.0, 0.0, 640.0]
      - [0.0, 400.0, 360.0]
      - [0.0, 0.0, 1.0]
    D: [0.05, -0.01, 0.002, 0.0]   # k1..k4 (OpenCV fisheye)
    rms_px: 0.42                    # RMS reprojection error from calibration
    date: '2026-12-11'

See the "Handoff: Camera calibration tool" doc for the full task.
"""

from __future__ import annotations

import numpy as np
import yaml

from geolocate import CameraIntrinsics


def save_intrinsics(path: str, intrinsics: CameraIntrinsics, rms_px: float) -> None:
    """Write a calibration to a YAML file in the format shown above.

    Args:
        path: file to write, e.g. "camera.yaml".
        intrinsics: the calibrated camera (K, D, width, height, model).
        rms_px: RMS reprojection error reported by the calibration, in pixels.

    Hints:
        - yaml.safe_dump only understands plain Python types, so convert numpy
          arrays with .tolist() and numpy numbers with float() / int().
        - Today's date as text: datetime.date.today().isoformat()
    """
    raise NotImplementedError


def load_intrinsics(path: str) -> CameraIntrinsics:
    """Read a calibration YAML file and return a CameraIntrinsics.

    Raises:
        ValueError: if K is not 3x3, or D does not have exactly 4 values
            (a 5-value D means the file is from the pinhole model, not fisheye).

    Hints:
        - Open the file and use yaml.safe_load.
        - Turn K and D back into float numpy arrays with np.array(..., dtype=float).
    """
    raise NotImplementedError
