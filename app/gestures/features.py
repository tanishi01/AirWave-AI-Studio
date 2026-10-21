"""AIRWAVE AI - Gestures: Feature Extraction

Extracts normalized geometric features from 21 hand landmarks for
rule-based and machine-learning gesture classification.
"""

from typing import List, Dict, Any, Tuple
import numpy as np
import math

from app.vision.landmarks import (
    WRIST,
    THUMB_TIP, THUMB_MCP,
    INDEX_TIP, INDEX_PIP, INDEX_MCP,
    MIDDLE_TIP, MIDDLE_PIP, MIDDLE_MCP,
    RING_TIP, RING_PIP, RING_MCP,
    PINKY_TIP, PINKY_PIP, PINKY_MCP,
    euclidean_distance_2d,
    get_hand_scale,
    get_palm_center,
    calculate_angle,
)


def extract_gesture_features(landmarks: List[Dict[str, float]]) -> np.ndarray:
    """
    Extract a normalized 16-dimensional feature vector from 21 hand landmarks:
    [0..4]: Finger extension ratios (thumb, index, middle, ring, pinky)
    [5]: Pinch distance (thumb tip to index tip) / scale
    [6]: Finger spread / scale
    [7]: Hand rotation angle normalized (-1.0 to 1.0)
    [8..11]: Distances between adjacent fingertips / scale
    [12..15]: Angles at MCP joints
    """
    if len(landmarks) < 21:
        return np.zeros(16, dtype=np.float32)

    scale = get_hand_scale(landmarks)
    wrist = (landmarks[WRIST]["x"], landmarks[WRIST]["y"])

    # 1. Finger extension distances from wrist / scale
    tips = [THUMB_TIP, INDEX_TIP, MIDDLE_TIP, RING_TIP, PINKY_TIP]
    pips = [THUMB_MCP, INDEX_PIP, MIDDLE_PIP, RING_PIP, PINKY_PIP]

    ext_ratios = []
    for tip_idx, pip_idx in zip(tips, pips):
        tip_pt = (landmarks[tip_idx]["x"], landmarks[tip_idx]["y"])
        pip_pt = (landmarks[pip_idx]["x"], landmarks[pip_idx]["y"])
        d_tip = euclidean_distance_2d(tip_pt, wrist) / scale
        d_pip = euclidean_distance_2d(pip_pt, wrist) / scale
        ext_ratios.append(d_tip - d_pip)

    # 2. Pinch distance (thumb tip to index tip)
    thumb_tip = (landmarks[THUMB_TIP]["x"], landmarks[THUMB_TIP]["y"])
    index_tip = (landmarks[INDEX_TIP]["x"], landmarks[INDEX_TIP]["y"])
    pinch_dist = euclidean_distance_2d(thumb_tip, index_tip) / scale

    # 3. Spread sum
    tip_pts = [(landmarks[t]["x"], landmarks[t]["y"]) for t in tips]
    spread_sum = sum(euclidean_distance_2d(tip_pts[i], tip_pts[i+1]) for i in range(4)) / (scale * 4.0)

    # 4. Hand rotation angle (wrist to middle MCP vector relative to vertical)
    middle_mcp = (landmarks[MIDDLE_MCP]["x"], landmarks[MIDDLE_MCP]["y"])
    dx = middle_mcp[0] - wrist[0]
    dy = middle_mcp[1] - wrist[1]
    rot_angle_rad = math.atan2(dx, -dy)  # 0 is vertical pointing up
    norm_rotation = rot_angle_rad / math.pi  # -1.0 to 1.0

    # 5. Adjacent fingertip distances / scale
    adj_dists = [euclidean_distance_2d(tip_pts[i], tip_pts[i+1]) / scale for i in range(4)]

    # 6. Joint angles (Wrist - MCP - PIP)
    angles = [
        calculate_angle(wrist, (landmarks[INDEX_MCP]["x"], landmarks[INDEX_MCP]["y"]), (landmarks[INDEX_PIP]["x"], landmarks[INDEX_PIP]["y"])) / 180.0,
        calculate_angle(wrist, (landmarks[MIDDLE_MCP]["x"], landmarks[MIDDLE_MCP]["y"]), (landmarks[MIDDLE_PIP]["x"], landmarks[MIDDLE_PIP]["y"])) / 180.0,
        calculate_angle(wrist, (landmarks[RING_MCP]["x"], landmarks[RING_MCP]["y"]), (landmarks[RING_PIP]["x"], landmarks[RING_PIP]["y"])) / 180.0,
        calculate_angle(wrist, (landmarks[PINKY_MCP]["x"], landmarks[PINKY_MCP]["y"]), (landmarks[PINKY_PIP]["x"], landmarks[PINKY_PIP]["y"])) / 180.0,
    ]

    features = np.array(
        ext_ratios + [pinch_dist, spread_sum, norm_rotation] + adj_dists + angles,
        dtype=np.float32,
    )
    return np.nan_to_num(features)
