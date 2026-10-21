"""AIRWAVE AI - Vision: Landmark Definitions and Geometric Utilities

Standard MediaPipe 21 Hand Landmarks:
0: WRIST
1: THUMB_CMC, 2: THUMB_MCP, 3: THUMB_IP, 4: THUMB_TIP
5: INDEX_FINGER_MCP, 6: INDEX_FINGER_PIP, 7: INDEX_FINGER_DIP, 8: INDEX_FINGER_TIP
9: MIDDLE_FINGER_MCP, 10: MIDDLE_FINGER_PIP, 11: MIDDLE_FINGER_DIP, 12: MIDDLE_FINGER_TIP
13: RING_FINGER_MCP, 14: RING_FINGER_PIP, 15: RING_FINGER_DIP, 16: RING_FINGER_TIP
17: PINKY_MCP, 18: PINKY_PIP, 19: PINKY_DIP, 20: PINKY_TIP
"""

from typing import List, Tuple, Dict, Any
import math
import numpy as np

# Landmark Indices
WRIST = 0
THUMB_CMC = 1
THUMB_MCP = 2
THUMB_IP = 3
THUMB_TIP = 4

INDEX_MCP = 5
INDEX_PIP = 6
INDEX_DIP = 7
INDEX_TIP = 8

MIDDLE_MCP = 9
MIDDLE_PIP = 10
MIDDLE_DIP = 11
MIDDLE_TIP = 12

RING_MCP = 13
RING_PIP = 14
RING_DIP = 15
RING_TIP = 16

PINKY_MCP = 17
PINKY_PIP = 18
PINKY_DIP = 19
PINKY_TIP = 20

FINGERTIP_INDICES = [THUMB_TIP, INDEX_TIP, MIDDLE_TIP, RING_TIP, PINKY_TIP]
MCP_INDICES = [THUMB_MCP, INDEX_MCP, MIDDLE_MCP, RING_MCP, PINKY_MCP]

# Hand skeleton connections
HAND_CONNECTIONS = [
    # Thumb
    (0, 1), (1, 2), (2, 3), (3, 4),
    # Index
    (0, 5), (5, 6), (6, 7), (7, 8),
    # Middle
    (5, 9), (9, 10), (10, 11), (11, 12),
    # Ring
    (9, 13), (13, 14), (14, 15), (15, 16),
    # Pinky
    (13, 17), (0, 17), (17, 18), (18, 19), (19, 20),
]


def euclidean_distance_2d(p1: Tuple[float, float], p2: Tuple[float, float]) -> float:
    """Calculate 2D Euclidean distance between two points."""
    return math.hypot(p2[0] - p1[0], p2[1] - p1[1])


def calculate_angle(p1: Tuple[float, float], p2: Tuple[float, float], p3: Tuple[float, float]) -> float:
    """Calculate angle at p2 between line p1-p2 and line p3-p2 in degrees."""
    v1 = (p1[0] - p2[0], p1[1] - p2[1])
    v2 = (p3[0] - p2[0], p3[1] - p2[1])
    dot = v1[0] * v2[0] + v1[1] * v2[1]
    mag1 = math.hypot(v1[0], v1[1])
    mag2 = math.hypot(v2[0], v2[1])
    if mag1 * mag2 == 0:
        return 0.0
    cosine = max(-1.0, min(1.0, dot / (mag1 * mag2)))
    return math.degrees(math.acos(cosine))


def get_palm_center(landmarks: List[Dict[str, float]]) -> Tuple[float, float]:
    """Calculate approximate palm center from wrist and MCP landmarks."""
    indices = [WRIST, INDEX_MCP, MIDDLE_MCP, RING_MCP, PINKY_MCP]
    x_sum = sum(landmarks[i]["x"] for i in indices)
    y_sum = sum(landmarks[i]["y"] for i in indices)
    return (x_sum / len(indices), y_sum / len(indices))


def get_hand_scale(landmarks: List[Dict[str, float]]) -> float:
    """Calculate scale factor of hand based on distance between wrist and middle MCP."""
    wrist = (landmarks[WRIST]["x"], landmarks[WRIST]["y"])
    middle_mcp = (landmarks[MIDDLE_MCP]["x"], landmarks[MIDDLE_MCP]["y"])
    scale = euclidean_distance_2d(wrist, middle_mcp)
    return max(0.001, scale)


def is_finger_extended(landmarks: List[Dict[str, float]], finger_tip_idx: int, finger_pip_idx: int) -> bool:
    """
    Check if a finger is extended relative to the palm center and wrist.
    For index, middle, ring, pinky: fingertip distance from wrist > PIP distance from wrist.
    """
    wrist = (landmarks[WRIST]["x"], landmarks[WRIST]["y"])
    tip = (landmarks[finger_tip_idx]["x"], landmarks[finger_tip_idx]["y"])
    pip = (landmarks[finger_pip_idx]["x"], landmarks[finger_pip_idx]["y"])
    return euclidean_distance_2d(tip, wrist) > euclidean_distance_2d(pip, wrist)


def get_finger_spread(landmarks: List[Dict[str, float]]) -> float:
    """
    Calculate normalized spread between adjacent extended fingertips.
    Useful for continuous expression / modulation control.
    """
    scale = get_hand_scale(landmarks)
    tips = [
        (landmarks[THUMB_TIP]["x"], landmarks[THUMB_TIP]["y"]),
        (landmarks[INDEX_TIP]["x"], landmarks[INDEX_TIP]["y"]),
        (landmarks[MIDDLE_TIP]["x"], landmarks[MIDDLE_TIP]["y"]),
        (landmarks[RING_TIP]["x"], landmarks[RING_TIP]["y"]),
        (landmarks[PINKY_TIP]["x"], landmarks[PINKY_TIP]["y"]),
    ]
    spread_sum = 0.0
    for i in range(len(tips) - 1):
        spread_sum += euclidean_distance_2d(tips[i], tips[i + 1])
    # Normalize by hand scale
    return spread_sum / (scale * 4.0)
