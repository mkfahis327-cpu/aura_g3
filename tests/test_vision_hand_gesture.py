from backend.app.vision.hand_gesture import classify_hand_landmarks, GESTURE_CLASSES


def _hand(extended):
    # Synthetic hand coordinates arranged in a flat, front-facing palm.
    points = [{"x": 0.5, "y": 0.8, "z": 0.0} for _ in range(21)]
    points[0] = {"x": 0.5, "y": 0.9, "z": 0.0}
    bases = [(0.38, 0.76), (0.43, 0.58), (0.50, 0.54), (0.57, 0.58), (0.64, 0.64)]
    for finger, (x, y) in enumerate(bases):
        base = 1 + finger * 4
        points[base] = {"x": x, "y": y, "z": 0.0}
        points[base + 1] = {"x": x, "y": y - (0.05 if finger in extended else -0.04), "z": 0.0}
        points[base + 2] = {"x": x, "y": y - (0.10 if finger in extended else -0.02), "z": 0.0}
        points[base + 3] = {"x": x, "y": y - (0.16 if finger in extended else -0.01), "z": 0.0}
    # Explicitly set the wrist and thumb chain with plausible relative positions.
    points[1] = {"x": 0.40, "y": 0.78, "z": 0.0}
    points[2] = {"x": 0.35, "y": 0.75, "z": 0.0}
    points[3] = {"x": 0.30, "y": 0.72, "z": 0.0}
    points[4] = {"x": 0.25 if 0 in extended else 0.38, "y": 0.68 if 0 in extended else 0.80, "z": 0.0}
    return points


def test_hand_classifier_returns_complete_contract():
    result = classify_hand_landmarks(_hand({1, 2, 3, 4}))
    assert set(result["finger_states"]) == {"thumb", "index", "middle", "ring", "pinky"}
    assert result["gesture"] in GESTURE_CLASSES
    assert result["palm_orientation"] in {"front", "back", "side"}


def test_hand_classifier_rejects_wrong_landmark_count():
    import pytest
    with pytest.raises(ValueError):
        classify_hand_landmarks([])


def test_geometry_fallback_is_rotation_invariant():
    from backend.app.vision.hand_gesture import classify_hand_landmarks

    points = _hand({1, 2, 3, 4})
    baseline = classify_hand_landmarks(points)["gesture"]

    # Rotate all landmarks around the image plane; joint angles must not change.
    import math
    angle = math.radians(73)
    cosine, sine = math.cos(angle), math.sin(angle)
    rotated = []
    for point in points:
        x, y = point["x"] - 0.5, point["y"] - 0.5
        rotated.append({
            "x": 0.5 + x * cosine - y * sine,
            "y": 0.5 + x * sine + y * cosine,
            "z": point.get("z", 0.0),
        })

    assert classify_hand_landmarks(rotated)["gesture"] == baseline


def test_pretrained_gesture_categories_are_mapped():
    from backend.app.vision.hand_gesture import MODEL_GESTURES

    assert MODEL_GESTURES["Open_Palm"] == "open_palm"
    assert MODEL_GESTURES["Closed_Fist"] == "fist"
    assert MODEL_GESTURES["Thumb_Up"] == "thumbs_up"
    assert MODEL_GESTURES["Pointing_Up"] == "pointing"
    assert MODEL_GESTURES["Victory"] == "victory"
    assert MODEL_GESTURES["ILoveYou"] == "i_love_you"
