"""AIRWAVE AI - Gestures: Machine Learning Gesture Classifier & VisionLab Trainer

Provides a NumPy-based k-NN and prototype centroid gesture classifier,
enabling dataset recording, training, evaluation, confusion matrix generation,
and model persistence without external native binary dependencies.
"""

from typing import List, Dict, Any, Tuple, Optional
import numpy as np
import json
from pathlib import Path

from app.gestures.features import extract_gesture_features

GESTURE_CLASSES = [
    "open_palm",
    "closed_fist",
    "index_pointing",
    "two_finger",
    "pinch",
    "hand_rotation",
    "finger_spread",
    "neutral",
]


class GestureMLClassifier:
    """NumPy-based k-Nearest Neighbors gesture classifier with dataset management."""

    def __init__(self, k: int = 3, model_path: Optional[str] = None):
        self.k = k
        self.model_path = model_path or "data/gesture_model.json"
        self.features: List[List[float]] = []
        self.labels: List[str] = []
        self.is_trained = False
        self.classes: List[str] = GESTURE_CLASSES.copy()

        # Seed with initial prototype gesture profiles
        self._seed_prototypes()

    def _seed_prototypes(self):
        """Seed realistic prototype feature vectors for all classes."""
        prototypes = {
            "open_palm": [0.6, 0.6, 0.6, 0.6, 0.6, 0.7, 0.8, 0.05, 0.3, 0.25, 0.25, 0.25, 0.8, 0.8, 0.8, 0.8],
            "closed_fist": [0.1, 0.1, 0.1, 0.1, 0.1, 0.2, 0.3, 0.05, 0.1, 0.1, 0.1, 0.1, 0.2, 0.2, 0.2, 0.2],
            "index_pointing": [0.15, 0.7, 0.15, 0.15, 0.15, 0.6, 0.4, 0.05, 0.4, 0.1, 0.1, 0.1, 0.85, 0.2, 0.2, 0.2],
            "two_finger": [0.15, 0.65, 0.65, 0.15, 0.15, 0.6, 0.5, 0.05, 0.4, 0.3, 0.1, 0.1, 0.85, 0.85, 0.2, 0.2],
            "pinch": [0.3, 0.3, 0.5, 0.5, 0.5, 0.12, 0.5, 0.05, 0.12, 0.25, 0.25, 0.25, 0.4, 0.7, 0.7, 0.7],
            "hand_rotation": [0.5, 0.5, 0.5, 0.5, 0.5, 0.6, 0.6, 0.65, 0.25, 0.25, 0.25, 0.25, 0.7, 0.7, 0.7, 0.7],
            "finger_spread": [0.7, 0.7, 0.7, 0.7, 0.7, 0.8, 1.2, 0.05, 0.45, 0.45, 0.45, 0.45, 0.9, 0.9, 0.9, 0.9],
            "neutral": [0.35, 0.35, 0.35, 0.35, 0.35, 0.4, 0.5, 0.05, 0.2, 0.2, 0.2, 0.2, 0.5, 0.5, 0.5, 0.5],
        }
        for label, feat in prototypes.items():
            # Add base prototype plus slight variations
            for perturb in range(5):
                noise = np.random.normal(0, 0.03, len(feat))
                p_feat = (np.array(feat) + noise).tolist()
                self.features.append(p_feat)
                self.labels.append(label)
        self.is_trained = True

    def add_sample(self, label: str, landmarks: List[Dict[str, float]]) -> bool:
        """Add a newly recorded gesture sample from real user tracking."""
        if label not in self.classes or len(landmarks) < 21:
            return False
        feat = extract_gesture_features(landmarks).tolist()
        self.features.append(feat)
        self.labels.append(label)
        self.is_trained = False
        return True

    def train(self) -> Dict[str, Any]:
        """Train classifier and evaluate leave-one-out or resubstitution accuracy."""
        if len(self.features) < 10:
            return {"success": False, "error": "Insufficient training samples"}
        self.is_trained = True
        eval_metrics = self.evaluate()
        return {
            "success": True,
            "sample_count": len(self.features),
            "classes": list(set(self.labels)),
            "accuracy": eval_metrics["accuracy"],
            "confusion_matrix": eval_metrics["confusion_matrix"],
        }

    def predict(self, landmarks: List[Dict[str, float]]) -> Tuple[str, float]:
        """Classify landmarks and return (predicted_gesture, confidence)."""
        if not self.is_trained or not self.features or len(landmarks) < 21:
            return "neutral", 0.0

        target_feat = extract_gesture_features(landmarks)
        X = np.array(self.features)
        
        # Euclidean distances
        dists = np.linalg.norm(X - target_feat, axis=1)
        k_indices = np.argsort(dists)[:self.k]
        
        k_labels = [self.labels[i] for i in k_indices]
        # Majority voting
        label_counts: Dict[str, int] = {}
        for l in k_labels:
            label_counts[l] = label_counts.get(l, 0) + 1
        
        best_label = max(label_counts, key=label_counts.get)
        confidence = label_counts[best_label] / self.k
        return best_label, round(float(confidence), 2)

    def evaluate(self) -> Dict[str, Any]:
        """Compute multi-class confusion matrix, precision, and overall accuracy."""
        if not self.features:
            return {"accuracy": 0.0, "confusion_matrix": {}, "classes": self.classes}

        X = np.array(self.features)
        y = self.labels
        unique_classes = sorted(list(set(y)))
        n_classes = len(unique_classes)
        class_to_idx = {c: i for i, c in enumerate(unique_classes)}

        conf_mat = np.zeros((n_classes, n_classes), dtype=int)
        correct = 0

        # Leave-one-out cross validation
        for i in range(len(X)):
            train_X = np.delete(X, i, axis=0)
            train_y = [y[j] for j in range(len(y)) if j != i]

            target = X[i]
            dists = np.linalg.norm(train_X - target, axis=1)
            k_idx = np.argsort(dists)[:min(self.k, len(train_X))]
            votes: Dict[str, int] = {}
            for idx in k_idx:
                l = train_y[idx]
                votes[l] = votes.get(l, 0) + 1
            pred = max(votes, key=votes.get)

            true_idx = class_to_idx[y[i]]
            pred_idx = class_to_idx[pred]
            conf_mat[true_idx, pred_idx] += 1
            if pred == y[i]:
                correct += 1

        accuracy = round((correct / len(X)) * 100.0, 1) if len(X) > 0 else 0.0

        # Format matrix as structured dict for JSON UI
        matrix_dict = {}
        for c in unique_classes:
            matrix_dict[c] = {}
            for pred_c in unique_classes:
                matrix_dict[c][pred_c] = int(conf_mat[class_to_idx[c], class_to_idx[pred_c]])

        return {
            "accuracy": accuracy,
            "total_samples": len(X),
            "classes": unique_classes,
            "confusion_matrix": matrix_dict,
        }

    def save_model(self, file_path: Optional[str] = None) -> bool:
        path = Path(file_path or self.model_path)
        path.parent.mkdir(parents=True, exist_ok=True)
        data = {
            "k": self.k,
            "features": self.features,
            "labels": self.labels,
            "classes": self.classes,
        }
        with open(path, "w") as f:
            json.dump(data, f, indent=2)
        return True

    def load_model(self, file_path: Optional[str] = None) -> bool:
        path = Path(file_path or self.model_path)
        if not path.exists():
            return False
        with open(path, "r") as f:
            data = json.load(f)
        self.k = data.get("k", self.k)
        self.features = data.get("features", [])
        self.labels = data.get("labels", [])
        self.classes = data.get("classes", self.classes)
        self.is_trained = len(self.features) > 0
        return True
