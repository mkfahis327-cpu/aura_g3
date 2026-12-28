import pytest

from backend.app.vision.pose_gesture import (
    POSE_KEYPOINTS,
    OpenCVPoseGestureDetector,
    classify_body_gestures,
)


def _points(**overrides):
    values = {
        "left_shoulder": (0.42, 0.35),
        "right_shoulder": (0.58, 0.35),
        "left_wrist": (0.34, 0.35),
        "right_wrist": (0.66, 0.35),
        "left_hip": (0.44, 0.60),
        "right_hip": (0.56, 0.60),
    }
    values.update(overrides)
    return [
        {"name": name, "x": xy[0], "y": xy[1], "visibility": 0.95}
        for name, xy in values.items()
    ]


def test_pose_keypoint_contract_has_coco_17_names():
    assert len(POSE_KEYPOINTS) == 17
    assert POSE_KEYPOINTS[9] == "left_wrist"
    assert POSE_KEYPOINTS[10] == "right_wrist"


def test_classifies_arms_raised():
    points = _points(left_wrist=(0.34, 0.12), right_wrist=(0.66, 0.12))
    assert classify_body_gestures(points) == ["arms_raised"]


def test_classifies_t_pose():
    assert classify_body_gestures(_points()) == ["t_pose"]


def test_classifies_hands_on_hips():
    points = _points(left_wrist=(0.45, 0.59), right_wrist=(0.55, 0.59))
    assert classify_body_gestures(points) == ["hands_on_hips"]


def test_low_visibility_returns_unknown():
    points = _points()
    points[0]["visibility"] = 0.1
    assert classify_body_gestures(points) == ["unknown"]


def test_model_path_is_configurable_and_cpu_status_is_truthful(tmp_path):
    detector = OpenCVPoseGestureDetector(model_path=tmp_path / "pose.onnx")
    status = detector.status()
    assert status["available"] is False
    assert status["loaded"] is False
    assert status["runtime"] == "opencv_dnn"
    assert status["execution_provider"] == "CPU"
    assert status["identity_recognition"] == "not_implemented"


def test_output_parser_accepts_transposed_yolov8_pose_shape():
    import numpy as np
    rows = OpenCVPoseGestureDetector._rows(np.zeros((1, 56, 8400), dtype=np.float32))
    assert rows.shape == (8400, 56)


def test_output_parser_rejects_unknown_shape():
    import numpy as np
    with pytest.raises(RuntimeError, match="Expected YOLOv8-pose output"):
        OpenCVPoseGestureDetector._rows(np.zeros((1, 32, 100), dtype=np.float32))


def test_pose_detection_api_requires_explicit_consent():
    import asyncio
    from fastapi import HTTPException
    from backend.app.routers.platform import vision_pose_detect

    with pytest.raises(HTTPException) as exc:
        asyncio.run(vision_pose_detect(file=None, consent=False))
    assert exc.value.status_code == 403

def test_classifies_left_arm_raised():
    points = _points(left_wrist=(0.34, 0.12))
    assert classify_body_gestures(points) == ["left_arm_raised"]


def test_classifies_right_arm_raised():
    points = _points(right_wrist=(0.66, 0.12))
    assert classify_body_gestures(points) == ["right_arm_raised"]


def test_classifies_single_left_arm_extended():
    points = _points(left_wrist=(0.20, 0.35), right_wrist=(0.58, 0.35))
    assert classify_body_gestures(points) == ["left_arm_extended"]


def test_classifies_arms_crossed():
    points = _points(left_wrist=(0.55, 0.47), right_wrist=(0.45, 0.47))
    assert classify_body_gestures(points) == ["arms_crossed"]


def test_classifies_hands_clasped():
    points = _points(left_wrist=(0.49, 0.50), right_wrist=(0.51, 0.50))
    assert classify_body_gestures(points) == ["hands_clasped"]


def test_status_exposes_expanded_gesture_catalog(tmp_path):
    detector = OpenCVPoseGestureDetector(model_path=tmp_path / "pose.onnx")
    classes = detector.status()["gesture_classes"]
    assert {"arms_raised", "left_arm_raised", "right_arm_raised", "t_pose",
            "hands_on_hips", "hands_on_head", "arms_crossed", "hands_clasped",
            "standing", "sitting", "squat", "unknown"} <= set(classes)
