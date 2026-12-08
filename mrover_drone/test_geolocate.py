import numpy as np
import pytest
from scipy.spatial.transform import Rotation

from geolocate import (
    CameraIntrinsics,
    CameraPose,
    Config,
    FlatGround,
    GeoOrigin,
    GeolocationError,
    back_project,
    calculate,
    camera_ray_to_map,
    intersect_ground,
    map_to_geodetic,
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


# ---------------------------------------------------------------------------
# Stage 4: intersect_ground
# ---------------------------------------------------------------------------

CAMERA_50M = np.array([0.0, 0.0, 50.0])
GROUND_0 = FlatGround(z_map=0.0)


def test_straight_down_hits_below_camera():
    hit = intersect_ground(CAMERA_50M, np.array([0.0, 0.0, -1.0]), GROUND_0, Config())
    assert np.allclose(hit, [0, 0, 0])


def test_30_deg_east_hits_28_87_m_east():
    hit = intersect_ground(CAMERA_50M, np.array([S30, 0.0, -C30]), GROUND_0, Config())
    assert np.allclose(hit, [50 * np.tan(np.radians(30)), 0, 0])  # 28.87 m


def test_nose_down_10_deg_hits_behind():
    # Facing north, nose pitched 10 deg down: a down camera tips toward the back (south).
    a = np.radians(10)
    hit = intersect_ground(CAMERA_50M, np.array([0.0, -np.sin(a), -np.cos(a)]), GROUND_0, Config())
    assert np.allclose(hit, [0, -50 * np.tan(a), 0])  # 8.82 m behind


def test_raised_ground_shortens_distance():
    hit = intersect_ground(CAMERA_50M, np.array([S30, 0.0, -C30]), FlatGround(z_map=10.0), Config())
    assert np.allclose(hit, [40 * np.tan(np.radians(30)), 0, 10])  # height is now 40 m


def test_level_ray_raises():
    with pytest.raises(GeolocationError):
        intersect_ground(CAMERA_50M, np.array([1.0, 0.0, 0.0]), GROUND_0, Config())


def test_upward_ray_raises():
    with pytest.raises(GeolocationError):
        intersect_ground(CAMERA_50M, np.array([0.0, 0.0, 1.0]), GROUND_0, Config())


def test_camera_below_ground_raises():
    with pytest.raises(GeolocationError):
        intersect_ground(np.array([0.0, 0.0, -5.0]), np.array([0.0, 0.0, -1.0]), GROUND_0, Config())


def test_beyond_max_range_raises():
    a = np.radians(87)  # near the image corner: hit is about 955 m away
    with pytest.raises(GeolocationError):
        intersect_ground(CAMERA_50M, np.array([np.sin(a), 0.0, -np.cos(a)]), GROUND_0,
                         Config(max_range_m=100.0))


# ---------------------------------------------------------------------------
# Stage 5: map_to_geodetic
# ---------------------------------------------------------------------------

ORIGIN = GeoOrigin(latitude_deg=42.0, longitude_deg=-83.7, altitude_m=250.0)

# Rough size of one degree at latitude 42 deg (WGS84), good to about 0.1%.
M_PER_DEG_LAT = 111_035.0
M_PER_DEG_LON = 82_850.0


def test_map_origin_is_geo_origin():
    lat, lon, alt = map_to_geodetic(np.array([0.0, 0.0, 0.0]), ORIGIN)
    assert np.isclose(lat, 42.0, atol=1e-9)
    assert np.isclose(lon, -83.7, atol=1e-9)
    assert np.isclose(alt, 250.0, atol=1e-6)


def test_100_m_north_raises_latitude_only():
    lat, lon, _ = map_to_geodetic(np.array([0.0, 100.0, 0.0]), ORIGIN)
    north_m = (lat - 42.0) * M_PER_DEG_LAT
    assert np.isclose(north_m, 100.0, rtol=0.005)
    assert np.isclose(lon, -83.7, atol=1e-9)


def test_100_m_east_raises_longitude_only():
    lat, lon, _ = map_to_geodetic(np.array([100.0, 0.0, 0.0]), ORIGIN)
    east_m = (lon - (-83.7)) * M_PER_DEG_LON
    assert np.isclose(east_m, 100.0, rtol=0.005)
    assert np.isclose(lat, 42.0, atol=1e-6)


def test_point_below_origin_has_lower_altitude():
    _, _, alt = map_to_geodetic(np.array([0.0, 0.0, -50.0]), ORIGIN)
    assert np.isclose(alt, 200.0, atol=1e-3)


# ---------------------------------------------------------------------------
# calculate(): the whole pipeline, drone 50 m above the map origin
# ---------------------------------------------------------------------------

U_30_RIGHT = CX + np.radians(30) * F  # pixel 30 deg right of centre

# Facing north, nose pitched 10 deg down. Lens tips toward the back (south).
_s10, _c10 = np.sin(np.radians(10)), np.cos(np.radians(10))
NOSE_DOWN_10 = pose_from_axes([1, 0, 0], [0, -_c10, _s10], [0, -_s10, -_c10])


def run(pixels, pose=FACING_NORTH, config=None):
    return calculate(pixels, fake_camera(), pose, ORIGIN, GROUND_0, config)


def test_1_level_centre_is_below_drone():
    (r,) = run([(CX, CY)])
    assert r.valid, r.invalid_reason
    assert np.allclose(r.position_map, [0, 0, 0])
    assert np.isclose(r.latitude_deg, 42.0, atol=1e-9)
    assert np.isclose(r.longitude_deg, -83.7, atol=1e-9)


def test_2_level_30_deg_right_is_29_m_east():
    (r,) = run([(U_30_RIGHT, CY)])
    assert r.valid, r.invalid_reason
    assert np.allclose(r.position_map, [28.87, 0, 0], atol=0.01)
    assert r.longitude_deg > -83.7  # east of the origin


def test_3_nose_down_centre_is_9_m_behind():
    (r,) = run([(CX, CY)], pose=NOSE_DOWN_10)
    assert r.valid, r.invalid_reason
    assert np.allclose(r.position_map, [0, -8.82, 0], atol=0.01)


def test_4_corner_is_very_far_or_invalid():
    (r,) = run([(0.0, 0.0)])  # top-left corner, about 87 deg off axis
    assert (not r.valid) or np.linalg.norm(r.position_map[:2]) > 500


def test_4b_corner_rejected_with_tighter_range():
    (r,) = run([(0.0, 0.0)], config=Config(max_range_m=300.0))
    assert not r.valid
    assert r.invalid_reason != ""  # the operator must see why


def test_one_bad_pixel_does_not_stop_the_others():
    results = run([(CX, CY), (-5.0, 10.0), (U_30_RIGHT, CY)])
    assert [r.valid for r in results] == [True, False, True]
    assert results[1].invalid_reason == "pixel outside image"


# ---------------------------------------------------------------------------
# camera_pose_from_drone: MAVROS drone pose -> CameraPose
#
# MAVROS /mavros/local_position/pose is ENU (map) and FLU (base_link).
# In ENU, yaw 0 means facing East, yaw 90 deg means facing North.
# Positive pitch about the left (y) axis tips the nose down.
# ---------------------------------------------------------------------------

import geolocate  # noqa: E402  (module import so a missing function fails only these tests)

DRONE_50M = np.array([0.0, 0.0, 50.0])
Q_LEVEL_FACING_EAST = np.array([0.0, 0.0, 0.0, 1.0])
Q_LEVEL_FACING_NORTH = Rotation.from_euler("z", 90, degrees=True).as_quat()
Q_NOSE_DOWN_10_FACING_NORTH = Rotation.from_euler("ZY", [90, 10], degrees=True).as_quat()

IMAGE_CENTRE = [0.0, 0.0, 1.0]  # camera-frame rays
IMAGE_UP = [0.0, -1.0, 0.0]
IMAGE_RIGHT = [1.0, 0.0, 0.0]


def ray_in_map(pose, ray_camera):
    return Rotation.from_quat(pose.orientation).apply(ray_camera)


def test_drone_position_becomes_camera_position():
    pose = geolocate.camera_pose_from_drone(np.array([3.0, 4.0, 50.0]), Q_LEVEL_FACING_EAST)
    assert isinstance(pose, CameraPose)
    assert np.allclose(pose.position, [3, 4, 50])


def test_camera_orientation_is_a_unit_quaternion():
    pose = geolocate.camera_pose_from_drone(DRONE_50M, Q_NOSE_DOWN_10_FACING_NORTH)
    assert np.isclose(np.linalg.norm(pose.orientation), 1.0)


def test_level_drone_camera_looks_straight_down():
    pose = geolocate.camera_pose_from_drone(DRONE_50M, Q_LEVEL_FACING_NORTH)
    assert np.allclose(ray_in_map(pose, IMAGE_CENTRE), [0, 0, -1])


def test_yaw_0_faces_east():
    pose = geolocate.camera_pose_from_drone(DRONE_50M, Q_LEVEL_FACING_EAST)
    assert np.allclose(ray_in_map(pose, IMAGE_UP), [1, 0, 0])  # forward = East
    assert np.allclose(ray_in_map(pose, IMAGE_RIGHT), [0, -1, 0])  # right = South


def test_yaw_90_faces_north():
    pose = geolocate.camera_pose_from_drone(DRONE_50M, Q_LEVEL_FACING_NORTH)
    assert np.allclose(ray_in_map(pose, IMAGE_UP), [0, 1, 0])  # forward = North
    assert np.allclose(ray_in_map(pose, IMAGE_RIGHT), [1, 0, 0])  # right = East


def test_nose_down_drone_end_to_end():
    pose = geolocate.camera_pose_from_drone(DRONE_50M, Q_NOSE_DOWN_10_FACING_NORTH)
    (r,) = calculate([(CX, CY)], fake_camera(), pose, ORIGIN, GROUND_0)
    assert r.valid, r.invalid_reason
    assert np.allclose(r.position_map, [0, -8.82, 0], atol=0.01)  # behind = South
