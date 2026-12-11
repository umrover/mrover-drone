"""Save checkerboard photos from the capture card for calibration.

Usage (run from this folder, with conda deactivated):

    python3 capture_frames.py --device 4 --out frames/

Keys in the preview window:
    SPACE  save the current frame
    q      quit

Tips: 40-60 sharp photos; hold the board still for each one; cover the
corners and edges of the image; tilt the board at many angles.

Use the same device and resolution as scripts/app.py (device 4, MJPG,
1280x720), so the calibration matches what the operator app sees.
"""

from __future__ import annotations

import argparse
import os

import cv2


def open_capture(device: int, width: int, height: int) -> cv2.VideoCapture:
    """Open the capture card the same way scripts/app.py does.

    Returns:
        an opened cv2.VideoCapture.

    Raises:
        SystemExit: if the device cannot be opened, or delivers a different
            size than asked for (print both sizes so the user can tell).

    Hints:
        - cv2.VideoCapture(device), then .set() the FOURCC to MJPG and the
          frame width and height (see main() in scripts/app.py).
        - Read one frame and check its .shape against width and height.
    """
    raise NotImplementedError


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--device", type=int, default=4, help="video device number (/dev/videoN)")
    parser.add_argument("--width", type=int, default=1280)
    parser.add_argument("--height", type=int, default=720)
    parser.add_argument("--out", default="frames", help="folder to save photos into")
    args = parser.parse_args()

    os.makedirs(args.out, exist_ok=True)
    cap = open_capture(args.device, args.width, args.height)
    saved = len(os.listdir(args.out))

    while True:
        ok, frame = cap.read()
        if not ok:
            print("lost the video signal")
            break

        cv2.imshow("capture (SPACE = save, q = quit)", frame)
        key = cv2.waitKey(1) & 0xFF
        if key == ord(" "):
            path = os.path.join(args.out, f"frame_{saved:03d}.png")
            cv2.imwrite(path, frame)  # PNG: lossless, so corners stay sharp
            saved += 1
            print(f"saved {path} ({saved} total)")
        elif key == ord("q"):
            break

    cap.release()
    cv2.destroyAllWindows()


if __name__ == "__main__":
    main()
