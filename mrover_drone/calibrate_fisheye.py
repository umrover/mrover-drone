"""Calibrate the fisheye camera from saved checkerboard photos.

Usage (run from this folder, with conda deactivated):

    python3 calibrate_fisheye.py frames/ --cols 9 --rows 6 --square-mm 25 --out camera.yaml

--cols and --rows count INNER corners (where four squares meet), not squares.
A board with 10 x 7 squares has 9 x 6 inner corners.

Pipeline:
    1. board_object_points  where each corner is on the real, flat board (metres)
    2. find_corners         where each corner appears in one photo (pixels)
    3. calibrate            the camera numbers that best explain all photos
    4. save_intrinsics      write them to YAML (intrinsics_io.py)

See the "Handoff: Camera calibration tool" doc for the full task.
"""

from __future__ import annotations

import argparse
import glob
import os

import cv2
import numpy as np

from geolocate import CameraIntrinsics
from intrinsics_io import save_intrinsics


def board_object_points(cols: int, rows: int, square_m: float) -> np.ndarray:
    """3D positions of the board's inner corners, in the board's own frame.

    The board is flat, so every z is 0. Order must match OpenCV's corner order:
    x changes fastest, i.e. (0,0), (1,0), (2,0), ... then the next row.

    Returns:
        (cols * rows, 1, 3) float64 array, in metres.
        Example for square_m = 0.025: [[0, 0, 0]], [[0.025, 0, 0]], ...
    """
    raise NotImplementedError


def find_corners(image_bgr: np.ndarray, cols: int, rows: int) -> np.ndarray | None:
    """Find the board's inner corners in one photo, to sub-pixel accuracy.

    Returns:
        (cols * rows, 1, 2) float64 array of pixel positions,
        or None if the whole board was not found.

    Hints:
        - Convert to grayscale first (cv2.cvtColor).
        - cv2.findChessboardCorners finds rough corners.
        - cv2.cornerSubPix refines them; it needs a termination criteria tuple.
    """
    raise NotImplementedError


def calibrate(
    object_points: list[np.ndarray],
    image_points: list[np.ndarray],
    image_size: tuple[int, int],
) -> tuple[np.ndarray, np.ndarray, float]:
    """Run OpenCV's fisheye calibration.

    Args:
        object_points: one board_object_points() array per photo.
        image_points: one find_corners() array per photo, same order.
        image_size: (width, height) in pixels.

    Returns:
        (K, D, rms): 3x3 camera matrix, (4,) distortion k1..k4, RMS error in pixels.

    Hints:
        - cv2.fisheye.calibrate, with flags
          cv2.fisheye.CALIB_RECOMPUTE_EXTRINSIC | cv2.fisheye.CALIB_CHECK_COND
          | cv2.fisheye.CALIB_FIX_SKEW
        - It returns D with shape (4, 1); reshape it to (4,).
        - If it raises an error about CALIB_CHECK_COND, one photo is bad
          (blurry or board too tilted): find it and leave it out.
    """
    raise NotImplementedError


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("frames_dir", help="folder of checkerboard photos (.png or .jpg)")
    parser.add_argument("--cols", type=int, default=9, help="inner corners across")
    parser.add_argument("--rows", type=int, default=6, help="inner corners down")
    parser.add_argument("--square-mm", type=float, default=25.0, help="size of one square, mm")
    parser.add_argument("--out", default="camera.yaml", help="calibration file to write")
    args = parser.parse_args()

    paths = sorted(glob.glob(os.path.join(args.frames_dir, "*.png")) + glob.glob(os.path.join(args.frames_dir, "*.jpg")))
    if not paths:
        raise SystemExit(f"no .png or .jpg files in {args.frames_dir}")

    board = board_object_points(args.cols, args.rows, args.square_mm / 1000.0)
    object_points, image_points = [], []
    image_size = None

    for path in paths:
        image = cv2.imread(path)
        size = (image.shape[1], image.shape[0])
        if image_size is None:
            image_size = size
        elif size != image_size:
            raise SystemExit(f"{path} is {size}, others are {image_size}: all photos must be the same size")

        corners = find_corners(image, args.cols, args.rows)
        print(f"{os.path.basename(path)}: {'ok' if corners is not None else 'board not found, skipped'}")
        if corners is not None:
            object_points.append(board)
            image_points.append(corners)

    print(f"using {len(image_points)} of {len(paths)} photos")
    if len(image_points) < 10:
        raise SystemExit("need at least 10 good photos (40-60 recommended)")

    K, D, rms = calibrate(object_points, image_points, image_size)
    print(f"RMS reprojection error: {rms:.3f} px  (under 1 px is acceptable, under 0.5 px is good)")
    print("K =\n", K)
    print("D =", D)

    intrinsics = CameraIntrinsics(K=K, D=D, width=image_size[0], height=image_size[1])
    save_intrinsics(args.out, intrinsics, rms)
    print(f"saved {args.out}")


if __name__ == "__main__":
    main()
