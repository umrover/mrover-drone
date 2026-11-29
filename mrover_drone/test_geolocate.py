import numpy as np
import pytest

from geolocate import CameraIntrinsics, GeolocationError, undistort_pixel

CX, CY, F = 360.0, 240.0, 285.0
K_FAKE = [0.05, -0.01, 0.002, -0.0005]  # made-up lens distortion


def fake_camera(k=(0.0, 0.0, 0.0, 0.0)):
    K = np.array([[F, 0.0, CX],
                  [0.0, F, CY],
                  [0.0, 0.0, 1.0]])
    return CameraIntrinsics(K=K, D=np.array(k), width=720, height=480)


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
