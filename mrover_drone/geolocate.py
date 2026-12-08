"""Pixel -> WGS84 geolocation library.

Pure Python + numpy, no ROS imports, so it can be unit-tested and run against
recorded data without a running system. geolocate_node wraps this module.

Pipeline (one stage per function, in order):
    1. undistort_pixel      lens model inversion        (OpenCV fisheye docs, mrcal)
    2. back_project         pixel -> ray in camera frame (CS231A notes 01, H&Z ch. 6)
    3. camera_ray_to_map    rigid-body transform         (REP-103, tf2)
    4. intersect_ground     ray-surface intersection     (Scratchapixel ray-plane)
    5. map_to_geodetic      ENU -> WGS84                 (GeographicLib / pymap3d)

calculate() runs the stages and turns any failure into an invalid result.
The stage functions are stubs: fill them in and add a test for each.
"""

from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np
import pymap3d as pm
from scipy.spatial.transform import Rotation

# ---------------------------------------------------------------------------
# Inputs and outputs
# ---------------------------------------------------------------------------


@dataclass
class CameraIntrinsics:
    """Calibration for one camera in one FOV mode (see camera_intrinsics.yaml)."""

    K: np.ndarray  # 3x3 camera matrix
    D: np.ndarray  # distortion coefficients, shape depends on `model`
    width: int  # raw image size the pixels are measured in
    height: int
    model: str = "equidistant"  # OpenCV fisheye / Kannala-Brandt


@dataclass
class CameraPose:
    """Pose of the camera optical frame in `map` at the snapshot's capture time.

    This is map -> camera_optical from the Snapshot message, not the drone pose.
    """

    position: np.ndarray  # (3,) metres, ENU
    orientation: np.ndarray  # (4,) quaternion, ROS order (x, y, z, w)


@dataclass
class GeoOrigin:
    """WGS84 point that map (0, 0, 0) corresponds to (/geo/origin)."""

    latitude_deg: float
    longitude_deg: float
    altitude_m: float  # TODO: record which reference (ellipsoid or AMSL) this is


@dataclass
class FlatGround:
    """Ground as a horizontal plane in `map`."""

    z_map: float  # height of the ground plane in map, metres


@dataclass
class Config:
    max_range_m: float = 1000.0  # reject hits farther than this from the camera


@dataclass
class Result:
    """One geolocated pixel. Mirrors GeolocatedPoint.msg."""

    pixel: tuple[float, float]
    valid: bool
    invalid_reason: str = ""
    position_map: np.ndarray | None = None  # (3,) ENU metres
    latitude_deg: float = float("nan")
    longitude_deg: float = float("nan")
    altitude_m: float = float("nan")
    est_error_m: float = float("nan")
    debug: dict = field(default_factory=dict)  # intermediate values, for tests


class GeolocationError(Exception):
    """Raised by a stage when a pixel cannot be geolocated.

    The message becomes Result.invalid_reason, so keep it short and readable
    by the operator, e.g. "ray above horizon".
    """


# ---------------------------------------------------------------------------
# Stages
# ---------------------------------------------------------------------------


def undistort_pixel(u: float, v: float, intrinsics: CameraIntrinsics) -> np.ndarray:
    """Stage 1: remove lens distortion from a raw pixel.

    Args:
        u, v: raw (distorted) pixel, origin top-left, full resolution.

    Returns:
        TODO: decide which coordinate space the output is in so that
        back_project() can use it. Read what cv2.fisheye.undistortPoints
        returns, and what its P argument changes.
    """

    # This gives the x offset in radians from the center (we are defining a ray)
    x = (u - intrinsics.K[0][2]) / intrinsics.K[0][0]

    # This gives the y offset in radians from the center (defining a ray)
    y = (v - intrinsics.K[1][2]) / intrinsics.K[1][1]

    # Calculate this now as one angle that the points share.
    ThetaD = np.sqrt(x**2 + y**2)
    Theta = ThetaD

    for _ in range(20):
        fTheta = (
            Theta
            + intrinsics.D[0] * Theta**3
            + intrinsics.D[1] * Theta**5
            + intrinsics.D[2] * Theta**7
            + intrinsics.D[3] * Theta**9
            - ThetaD
        )
        fPrimeTheta = (
            1
            + 3 * intrinsics.D[0] * Theta**2
            + 5 * intrinsics.D[1] * Theta**4
            + 7 * intrinsics.D[2] * Theta**6
            + 9 * intrinsics.D[3] * Theta**8
        )
        if fPrimeTheta <= 0:
            raise GeolocationError("Lens model invalid at this pixel")
        step = fTheta / fPrimeTheta
        Theta = Theta - step
        if abs(step) < 1e-12:
            break
        # This means we could still return an inaccurate value. For now, I'll ignore this since it's most likely just not as accurate as it could be.

    # Define beta, the other angle needed for our ray. (Calc3 :sob:)
    Beta = np.arctan2(y, x)
    return np.array([Theta, Beta])


def back_project(undistorted: np.ndarray, intrinsics: CameraIntrinsics) -> np.ndarray:
    """Stage 2: turn an undistorted point into a ray direction.

    Returns:
        (3,) unit vector in the camera optical frame
        (REP-103: x right, y down, z forward).
    """

    Theta, Beta = undistorted
    dx = np.sin(Theta) * np.cos(Beta)
    dy = np.sin(Theta) * np.sin(Beta)
    dz = np.cos(Theta)
    return np.array([dx, dy, dz])


def camera_ray_to_map(ray_camera: np.ndarray, pose: CameraPose) -> tuple[np.ndarray, np.ndarray]:
    """Stage 3: express the ray in `map`.

    Returns:
        (origin, direction): ray start point and unit direction, both (3,) in map.

    Note: check the quaternion order of whatever library you use
    (scipy.spatial.transform.Rotation takes x, y, z, w; some others take w first).
    """
    rot = Rotation.from_quat(pose.orientation)
    R = rot.as_matrix()
    dmap = R @ ray_camera
    return pose.position, dmap


def intersect_ground(origin: np.ndarray, direction: np.ndarray, ground: FlatGround, config: Config) -> np.ndarray:
    """Stage 4: find where the ray meets the ground.

    Returns:
        (3,) hit point in map.

    Raises:
        GeolocationError: TODO list the cases where there is no usable hit.
    """
    _dx, _dy, dz = direction
    _ox, _oy, oz = origin
    if dz >= 0:
        raise GeolocationError("ray above horizon")
    # This is the ground height within the map frame (matters to get AGL height)
    zground = ground.z_map
    t = (zground - oz) / dz
    if t <= 0:
        raise GeolocationError("ground above camera")
    if t > config.max_range_m:
        raise GeolocationError("beyond max range")
    p = origin + t * direction
    return p


def map_to_geodetic(point_map: np.ndarray, origin: GeoOrigin) -> tuple[float, float, float]:
    """Stage 5: convert a map (ENU) point to WGS84.

    Returns:
        (latitude_deg, longitude_deg, altitude_m), altitude in the same
        reference as origin.altitude_m.
    """
    e, n, u = point_map
    origlat = origin.latitude_deg
    origlong = origin.longitude_deg
    origheight = origin.altitude_m
    lat, long, height = pm.enu2geodetic(e, n, u, origlat, origlong, origheight)
    return float(lat), float(long), float(height)


# ---------------------------------------------------------------------------
# Drone pose -> camera pose
# ---------------------------------------------------------------------------

# TODO: R_BODY_FROM_CAM, the 3x3 camera mount rotation (camera axes in body FLU).


def camera_pose_from_drone(drone_position: np.ndarray, drone_orientation: np.ndarray) -> CameraPose:
    """Turn the drone's pose (MAVROS /mavros/local_position/pose) into the camera's pose.

    Args:
        drone_position: (3,) drone position in map, metres, ENU.
        drone_orientation: (4,) drone attitude quaternion, ROS order (x, y, z, w),
            body frame FLU (x forward, y left, z up).

    Returns:
        CameraPose of the camera optical frame in map:
        R_map_from_cam = R_map_from_body @ R_BODY_FROM_CAM.
    """
    # Each column represents where each camera axis points in drone direction. X coordinate points ot the right, y points back, and z points down.
    # Drone coordinates are forward, left, up.
    RBodyToCamPose = np.array([[0.0, -1.0, 0.0], [-1.0, 0.0, 0.0], [0.0, 0.0, -1.0]])
    rot = Rotation.from_quat(drone_orientation)
    R = rot.as_matrix()
    RMapCam = R @ RBodyToCamPose
    CamOrientation = Rotation.from_matrix(RMapCam).as_quat()
    return CameraPose(position=drone_position, orientation=CamOrientation)


# ---------------------------------------------------------------------------
# Entry point
# ---------------------------------------------------------------------------


def calculate(
    pixels: list[tuple[float, float]],
    intrinsics: CameraIntrinsics,
    pose: CameraPose,
    origin: GeoOrigin,
    ground: FlatGround,
    config: Config | None = None,
) -> list[Result]:
    """Geolocate each pixel. Always returns one Result per pixel, in order.

    A pixel that fails any stage comes back with valid=False and a reason;
    it never stops the other pixels from being computed.
    """
    config = config or Config()
    results = []

    for u, v in pixels:
        result = Result(pixel=(u, v), valid=False)
        try:
            if not (0 <= u < intrinsics.width and 0 <= v < intrinsics.height):
                raise GeolocationError("pixel outside image")

            undistorted = undistort_pixel(u, v, intrinsics)
            ray_camera = back_project(undistorted, intrinsics)
            ray_origin, ray_dir = camera_ray_to_map(ray_camera, pose)
            hit = intersect_ground(ray_origin, ray_dir, ground, config)
            lat, lon, alt = map_to_geodetic(hit, origin)

            result.debug = {
                "undistorted": undistorted,
                "ray_camera": ray_camera,
                "ray_map": (ray_origin, ray_dir),
            }
            result.position_map = hit
            result.latitude_deg, result.longitude_deg, result.altitude_m = lat, lon, alt
            result.valid = True
        except GeolocationError as e:
            result.invalid_reason = str(e)

        results.append(result)

    return results


if __name__ == "__main__":
    # Smoke test with placeholder values. Replace with a real calibration.
    intrinsics = CameraIntrinsics(
        K=np.array([[285.0, 0.0, 360.0], [0.0, 285.0, 240.0], [0.0, 0.0, 1.0]]),
        D=np.zeros(4),
        width=720,
        height=480,
    )
    pose = CameraPose(position=np.array([0.0, 0.0, 50.0]), orientation=np.array([1.0, 0.0, 0.0, 0.0]))
    origin = GeoOrigin(latitude_deg=0.0, longitude_deg=0.0, altitude_m=0.0)
    ground = FlatGround(z_map=0.0)

    for r in calculate([(360.0, 240.0)], intrinsics, pose, origin, ground):
        print(r.pixel, r.valid, r.invalid_reason, r.latitude_deg, r.longitude_deg)
