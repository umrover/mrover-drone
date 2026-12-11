"""Tests for the calibration tool. Run with: python3 -m pytest test_calibration.py -v

These fail until the stubs in calibrate_fisheye.py and intrinsics_io.py are
written. Each test name says what it checks.
"""

import cv2
import numpy as np
import pytest

from calibrate_fisheye import board_object_points, calibrate, find_corners
from geolocate import CameraIntrinsics, CameraPose, FlatGround, GeoOrigin, calculate
from intrinsics_io import load_intrinsics, save_intrinsics

COLS, ROWS, SQUARE_M = 9, 6, 0.025

# A made-up "true" camera. calibrate() should recover it from synthetic corners.
TRUE_K = np.array([[400.0, 0.0, 640.0], [0.0, 400.0, 360.0], [0.0, 0.0, 1.0]])
TRUE_D = np.array([0.05, -0.01, 0.002, 0.0])
IMAGE_SIZE = (1280, 720)


def synthetic_board_image(cols=COLS, rows=ROWS, square_px=40, margin_px=60):
    """A perfect, flat checkerboard picture with cols x rows inner corners."""
    h = (rows + 1) * square_px + 2 * margin_px
    w = (cols + 1) * square_px + 2 * margin_px
    image = np.full((h, w), 255, np.uint8)
    for r in range(rows + 1):
        for c in range(cols + 1):
            if (r + c) % 2 == 0:
                y, x = margin_px + r * square_px, margin_px + c * square_px
                image[y:y + square_px, x:x + square_px] = 0
    return cv2.cvtColor(image, cv2.COLOR_GRAY2BGR)


def synthetic_views(n_views=20, noise_px=0.1, seed=0):
    """Corner positions the TRUE camera would see for random board poses."""
    rng = np.random.default_rng(seed)
    board = np.zeros((COLS * ROWS, 1, 3))
    board[:, 0, :2] = np.mgrid[0:COLS, 0:ROWS].T.reshape(-1, 2) * SQUARE_M
    object_points, image_points = [], []
    while len(object_points) < n_views:
        rvec = rng.uniform(-0.5, 0.5, 3).reshape(3, 1)
        tvec = np.array([[rng.uniform(-0.35, 0.15)], [rng.uniform(-0.25, 0.1)], [rng.uniform(0.25, 0.45)]])
        pixels, _ = cv2.fisheye.projectPoints(board, rvec, tvec, TRUE_K, TRUE_D)
        pixels = pixels.reshape(-1, 1, 2)
        inside = (pixels[..., 0] >= 0).all() and (pixels[..., 0] < IMAGE_SIZE[0]).all() \
            and (pixels[..., 1] >= 0).all() and (pixels[..., 1] < IMAGE_SIZE[1]).all()
        if inside:
            object_points.append(board)
            image_points.append(pixels + rng.normal(0, noise_px, pixels.shape))
    return object_points, image_points


# ---------------------------------------------------------------------------
# board_object_points
# ---------------------------------------------------------------------------


def test_board_points_shape():
    points = board_object_points(COLS, ROWS, SQUARE_M)
    assert points.shape == (COLS * ROWS, 1, 3)
    assert points.dtype == np.float64


def test_board_points_are_flat_and_spaced_by_square_size():
    points = board_object_points(COLS, ROWS, SQUARE_M)
    assert np.allclose(points[:, 0, 2], 0)  # flat board: z = 0
    assert np.allclose(points[0, 0], [0, 0, 0])
    assert np.allclose(points[1, 0], [SQUARE_M, 0, 0])  # x changes fastest
    assert np.allclose(points[COLS, 0], [0, SQUARE_M, 0])  # then the next row


# ---------------------------------------------------------------------------
# find_corners
# ---------------------------------------------------------------------------


def test_finds_all_corners_on_a_clean_board():
    corners = find_corners(synthetic_board_image(), COLS, ROWS)
    assert corners is not None
    assert corners.shape == (COLS * ROWS, 1, 2)


def test_returns_none_when_there_is_no_board():
    blank = np.full((400, 600, 3), 255, np.uint8)
    assert find_corners(blank, COLS, ROWS) is None


# ---------------------------------------------------------------------------
# calibrate
# ---------------------------------------------------------------------------


def test_calibrate_recovers_a_known_camera():
    object_points, image_points = synthetic_views()
    K, D, rms = calibrate(object_points, image_points, IMAGE_SIZE)
    assert K.shape == (3, 3)
    assert D.shape == (4,)
    assert np.isclose(K[0, 0], TRUE_K[0, 0], rtol=0.01)  # fx within 1%
    assert np.isclose(K[1, 1], TRUE_K[1, 1], rtol=0.01)  # fy within 1%
    assert abs(K[0, 2] - TRUE_K[0, 2]) < 2.0  # cx within 2 px
    assert abs(K[1, 2] - TRUE_K[1, 2]) < 2.0  # cy within 2 px
    assert rms < 0.5


# ---------------------------------------------------------------------------
# save_intrinsics / load_intrinsics
# ---------------------------------------------------------------------------


def make_intrinsics():
    return CameraIntrinsics(K=TRUE_K.copy(), D=TRUE_D.copy(), width=1280, height=720)


def test_save_then_load_gives_the_same_camera(tmp_path):
    path = str(tmp_path / "camera.yaml")
    save_intrinsics(path, make_intrinsics(), rms_px=0.42)
    loaded = load_intrinsics(path)
    assert isinstance(loaded, CameraIntrinsics)
    assert np.allclose(loaded.K, TRUE_K)
    assert np.allclose(loaded.D, TRUE_D)
    assert (loaded.width, loaded.height) == (1280, 720)
    assert loaded.model == "equidistant"


def test_saved_file_records_rms_and_date(tmp_path):
    import yaml

    path = tmp_path / "camera.yaml"
    save_intrinsics(str(path), make_intrinsics(), rms_px=0.42)
    data = yaml.safe_load(path.read_text())
    assert np.isclose(data["rms_px"], 0.42)
    assert "date" in data


def test_load_rejects_pinhole_distortion(tmp_path):
    path = tmp_path / "pinhole.yaml"
    path.write_text(
        "model: plumb_bob\nwidth: 1280\nheight: 720\n"
        "K: [[400, 0, 640], [0, 400, 360], [0, 0, 1]]\n"
        "D: [0.1, -0.2, 0.0, 0.0, 0.05]\n"
    )
    with pytest.raises(ValueError):
        load_intrinsics(str(path))


def test_loaded_camera_works_with_geolocation(tmp_path):
    path = str(tmp_path / "camera.yaml")
    save_intrinsics(path, make_intrinsics(), rms_px=0.42)
    camera = load_intrinsics(path)

    # Level drone 50 m up, camera straight down: the image centre is directly below.
    pose = CameraPose(position=np.array([0.0, 0.0, 50.0]), orientation=np.array([1.0, 0.0, 0.0, 0.0]))
    (result,) = calculate([(640.0, 360.0)], camera, pose, GeoOrigin(42.0, -83.7, 250.0), FlatGround(0.0))
    assert result.valid, result.invalid_reason
    assert np.allclose(result.position_map, [0, 0, 0], atol=1e-6)
