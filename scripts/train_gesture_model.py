"""AIRWAVE AI - Gesture Model Trainer CLI

Trains and exports the k-NN gesture classification model
from recorded SQLite dataset samples and prototype landmarks.
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from app.gestures.classifier import GestureMLClassifier
from app.storage.database import init_database
from app.storage.repositories import GestureSampleRepository


def main():
    print("=" * 60)
    print("AIRWAVE AI — TRAINING GESTURE MODEL")
    print("=" * 60)

    init_database()
    classifier = GestureMLClassifier(k=3, model_path="data/gesture_model.json")

    # Load real user samples from SQLite
    samples = GestureSampleRepository.get_all()
    print(f"Loaded {len(samples)} user-recorded samples from database.")
    for s in samples:
        classifier.add_sample(s["gesture_label"], s["landmarks"])

    print("Training gesture classifier...")
    result = classifier.train()
    print(f"Model trained successfully! Sample count: {result['sample_count']}")
    print(f"Cross-Validation Accuracy: {result['accuracy']}%")

    classifier.save_model("data/gesture_model.json")
    print("Model serialized and saved to 'data/gesture_model.json'.")
    print("=" * 60)


if __name__ == "__main__":
    main()
