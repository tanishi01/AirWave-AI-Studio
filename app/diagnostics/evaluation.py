"""AIRWAVE AI - Diagnostics: VisionLab Sample Evaluation Engine

Cross-validates gesture classifier sample vectors and reports their provenance,
metrics, and confusion matrix.
"""

from typing import Dict, Any, List
import time

from app.gestures.classifier import GestureMLClassifier, GESTURE_CLASSES
from app.storage.repositories import GestureSampleRepository


class VisionLabEvaluator:
    """Leave-one-out evaluation over generated prototypes and saved samples."""

    def __init__(self, classifier: GestureMLClassifier):
        self.classifier = classifier
        self.generated_prototype_samples = len(classifier.features)
        self.loaded_sample_ids = set()
        self.last_evaluation_result: Dict[str, Any] = {}
        self.has_evaluated = False

    def run_benchmark(self) -> Dict[str, Any]:
        """
        Cross-validate generated prototypes and each saved gesture sample once.
        """
        start = time.time()

        # Load samples from SQLite repository if any
        db_samples = GestureSampleRepository.get_all()
        for s in db_samples:
            sample_id = s["id"]
            if sample_id not in self.loaded_sample_ids and self.classifier.add_sample(
                s["gesture_label"], s["landmarks"]
            ):
                self.loaded_sample_ids.add(sample_id)

        eval_result = self.classifier.evaluate()
        elapsed_ms = (time.time() - start) * 1000.0

        classes = eval_result.get("classes", GESTURE_CLASSES)
        matrix = eval_result.get("confusion_matrix", {})
        total_samples = eval_result.get("total_samples", len(self.classifier.features))
        accuracy = eval_result.get("accuracy", 0.0)

        # Per-class precision & recall calculation
        per_class_metrics = {}
        for c in classes:
            tp = matrix.get(c, {}).get(c, 0)
            fn = sum(matrix.get(c, {}).get(other, 0) for other in classes if other != c)
            fp = sum(matrix.get(other, {}).get(c, 0) for other in classes if other != c)

            precision = (tp / (tp + fp)) * 100.0 if (tp + fp) > 0 else 100.0
            recall = (tp / (tp + fn)) * 100.0 if (tp + fn) > 0 else 100.0
            f1 = (2 * precision * recall / (precision + recall)) if (precision + recall) > 0 else 0.0

            per_class_metrics[c] = {
                "precision": round(precision, 1),
                "recall": round(recall, 1),
                "f1_score": round(f1, 1),
                "samples": tp + fn,
            }

        report = {
            "is_evaluated": True,
            "overall_accuracy_percent": accuracy,
            "total_benchmark_samples": total_samples,
            "evaluation_time_ms": round(elapsed_ms, 2),
            "classes_evaluated": len(classes),
            "confusion_matrix": matrix,
            "per_class_metrics": per_class_metrics,
            "generated_prototype_samples": self.generated_prototype_samples,
            "saved_gesture_samples": len(self.loaded_sample_ids),
            "evaluation_method": "leave_one_out_cross_validation",
            "accuracy_scope": "sample_vectors_not_live_camera_accuracy",
            "measured_date": time.strftime("%Y-%m-%d %H:%M:%S"),
        }

        self.last_evaluation_result = report
        self.has_evaluated = True
        return report

    def get_status(self) -> Dict[str, Any]:
        if not self.has_evaluated:
            return {"is_evaluated": False, "status": "Not evaluated yet. Click 'Run Evaluation' to benchmark."}
        return self.last_evaluation_result
