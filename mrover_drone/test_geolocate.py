import numpy as np
import pytest
from scipy.spatial.transform import Rotation

from geolocate import (
    CameraIntrinsics,
    CameraPose,
    GeolocationError,
    back_project,
    camera_ray_to_map,
    undistort_pixel,
)

CX, CY, F = 360.0, 240.0, 285.0
K_FAKE = [0.05, -0.01, 0.002, -0.0005]  # made-up lens distortion


def fake_camera(k=(0.0, 0.0, 0.0, 0.0)):
    K = np.array([[F, 0.0, CX],
                  [0.0, F, CY],
                  [0.0, 0.0, 1.0]])
    return CameraIntrinsics(K=K, D=np.array(k), width=720, height=480)


def pose_from_axes(x_c, y_c, z_c, position=(0.0, 0.0, 50.0)):
    """Camera pose whose x, y, z axes point along x_c, y_c, z_c in map (ENU)."""
    R = np.column_stack([x_c, y_c, z_c])
    q = Rotation.from_matrix(R).as_quat()  # (x, y, z, w)
    return CameraPose(position=np.array(position), orientation=q)


# Level drone, camera pointing down. Image right = drone right, image down = drone back.
FACING_NORTH = pose_from_axes([1, 0, 0], [0, -1, 0], [0, 0, -1])  # right = E, back = S
FACING_EAST = pose_from_axes([0, -1, 0], [-1, 0, 0], [0, 0, -1])  # right = S, back = W

S30, C30 = 0.5, np.sqrt(3) / 2  # sin and cos of 30 deg


# ---------------------------------------------------------------------------
# Stage 1: undistort_pixel
# ---------------------------------------------------------------------------


def test_centre_is_zero():
    theta, _ = undistort_pixel(CX, CY, fake_camera())
    assert abs(theta) < 1e-12


def test_no_distortion_theta_equals_theta_d():
    u = CX + np.radians(30) * F  # 30 deg right of centre = 149.2 px
    theta, beta = undistort_pixel(u, CY, fake_camera())
    assert abs(theta - np.radians(30)) < 1e-9
    assert abs(beta) < 1e-9  # to the right means beta = 0


def test_round_trip_with_distortion():
    theta_true = 0.8  # about 46 deg
    t2 = theta_true**2
    theta_d = theta_true * (1 + K_FAKE[0]*t2 + K_FAKE[1]*t2**2
                            + K_FAKE[2]*t2**3 + K_FAKE[3]*t2**4)
    v = CY + theta_d * F  # straight down in the image
    theta, beta = undistort_pixel(CX, v, fake_camera(K_FAKE))
    assert abs(theta - theta_true) < 1e-9
    assert abs(beta - np.pi/2) < 1e-9  # downward means beta = 90 deg


def test_bad_lens_raises():
    bad_k = [-0.5, 0.0, 0.0, 0.0]  # lens formula folds back near the edge
    with pytest.raises(GeolocationError):
        undistort_pixel(719.0, 240.0, fake_camera(bad_k))


# ---------------------------------------------------------------------------
# Stage 2: back_project
# ---------------------------------------------------------------------------


def test_back_project_centre_is_optical_axis():
    d = back_project(np.array([0.0, 0.0]), fake_camera())
    assert np.allclose(d, [0, 0, 1])


def test_back_project_30_deg_right():
    d = back_project(np.array([np.radians(30), 0.0]), fake_camera())
    assert np.allclose(d, [S30, 0, C30])


def test_back_project_30_deg_down_in_image():
    d = back_project(np.array([np.radians(30), np.pi / 2]), fake_camera())
    assert np.allclose(d, [0, S30, C30])


def test_back_project_is_unit_length():
    for theta, beta in [(0.3, 0.0), (0.8, 1.0), (1.2, -2.5), (1.5, 3.0)]:
        d = back_project(np.array([theta, beta]), fake_camera())
        assert np.isclose(np.linalg.norm(d), 1.0)


# ---------------------------------------------------------------------------
# Stage 3: camera_ray_to_map
# ---------------------------------------------------------------------------


def test_origin_is_camera_position():
    pose = pose_from_axes([1, 0, 0], [0, -1, 0], [0, 0, -1], position=(3.0, 4.0, 50.0))
    origin, _ = camera_ray_to_map(np.array([0.0, 0.0, 1.0]), pose)
    assert np.allclose(origin, [3, 4, 50])


def test_centre_ray_points_straight_down():
    _, d = camera_ray_to_map(np.array([0.0, 0.0, 1.0]), FACING_NORTH)
    assert np.allclose(d, [0, 0, -1])


def test_facing_north_image_right_is_east():
    _, d = camera_ray_to_map(np.array([S30, 0.0, C30]), FACING_NORTH)
    assert np.allclose(d, [S30, 0, -C30])


def test_facing_north_image_up_is_north():
    _, d = camera_ray_to_map(np.array([0.0, -S30, C30]), FACING_NORTH)
    assert np.allclose(d, [0, S30, -C30])


def test_facing_east_image_up_is_east():
    _, d = camera_ray_to_map(np.array([0.0, -S30, C30]), FACING_EAST)
    assert np.allclose(d, [S30, 0, -C30])
