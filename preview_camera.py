"""Standalone local preview window to help physically position the webcam.

Opens the exact camera `webcam_recorder.py` would use (same resolution
logic: CUBETTO_CAMERA_INDEX / CUBETTO_CAMERA_NAME, see that module's
docstring) in a plain OpenCV window on your own screen, so you can aim the
camera while watching the live feed. Nothing is saved or sent anywhere.

Usage:
    python3 preview_camera.py
Press 'q' or Esc to close the window.
"""
import sys

import cv2

from webcam_recorder import _resolve_camera_index

WINDOW_NAME = "Camera preview (q to quit)"


def main():
    index = _resolve_camera_index()
    print(f"Opening camera index {index} ...")
    cap = cv2.VideoCapture(index)
    if not cap.isOpened():
        print(f"Could not open camera index {index}", file=sys.stderr)
        sys.exit(1)

    try:
        while True:
            ok, frame = cap.read()
            if not ok:
                continue
            cv2.imshow(WINDOW_NAME, frame)
            key = cv2.waitKey(1) & 0xFF
            if key in (ord("q"), 27):  # 'q' or Esc
                break
    finally:
        cap.release()
        cv2.destroyAllWindows()


if __name__ == "__main__":
    main()
