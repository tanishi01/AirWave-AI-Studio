"""AIRWAVE AI - VisionLab Evaluation CLI

Runs cross-validation benchmarks on hand gesture recognition,
displays precision/recall metrics, and outputs the confusion matrix.
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from app.gestures.classifier import GestureMLClassifier
from app.diagnostics.evaluation import VisionLabEvaluator


def main():
    print("=" * 65)
    print("VISIONLAB — QUANTITATIVE GESTURE BENCHMARK EVALUATION")
    print("=" * 65)

    classifier = GestureMLClassifier(k=3)
    evaluator = VisionLabEvaluator(classifier)
    report = evaluator.run_benchmark()

    print(f"\nLeave-one-out Accuracy: {report['overall_accuracy_percent']}%")
    print(f"Generated Prototype Samples: {report['generated_prototype_samples']}")
    print(f"Saved Gesture Samples: {report['saved_gesture_samples']}")
    print(f"Total Samples Evaluated: {report['total_benchmark_samples']}")
    print(f"Evaluation Latency: {report['evaluation_time_ms']} ms")
    print("Accuracy scope: sample-vector cross-validation; not live camera accuracy")

    print("\nPer-Class Precision & Recall Metrics:")
    print("-" * 55)
    print(f"{'Gesture Class':<18} | {'Precision':<10} | {'Recall':<10} | {'F1-Score'}")
    print("-" * 55)
    for cls, metrics in report["per_class_metrics"].items():
        print(f"{cls:<18} | {metrics['precision']:>8.1f}% | {metrics['recall']:>8.1f}% | {metrics['f1_score']:>8.1f}")
    print("-" * 55)

    print("\nConfusion Matrix:")
    classes = list(report["confusion_matrix"].keys())
    header = "True \\ Pred        " + " ".join(f"{c[:6]:>7}" for c in classes)
    print(header)
    print("-" * len(header))
    for true_c in classes:
        row_str = f"{true_c:<18}"
        for pred_c in classes:
            val = report["confusion_matrix"][true_c][pred_c]
            row_str += f"{val:>7} "
        print(row_str)

    print("\n" + "=" * 65)
    print("EVALUATION COMPLETE!")
    print("=" * 65)


if __name__ == "__main__":
    main()
