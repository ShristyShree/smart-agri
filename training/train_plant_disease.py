"""
training/train_plant_disease.py
─────────────────────────────────────────────────────────────────────────────
Train a real leaf disease classifier on the PlantVillage dataset
using transfer learning with MobileNetV2 (via scikit-learn + HOG features
for CPU-friendly training) OR TensorFlow/Keras if GPU available.

Usage:
  python training/train_plant_disease.py --data_dir data/PlantVillage --output models/

The script auto-detects whether TensorFlow is available:
  • WITH TF  → full MobileNetV2 transfer learning
  • WITHOUT TF → HOG + RandomForest (good accuracy, no GPU needed)

Place your PlantVillage folder at:
  data/PlantVillage/
    Apple___Apple_scab/
    Apple___Black_rot/
    Apple___healthy/
    ...

"""

import argparse
import os
import json
import joblib
import numpy as np
from pathlib import Path
from collections import Counter

# ── Args ──────────────────────────────────────────────────────────────────────
parser = argparse.ArgumentParser()
parser.add_argument("--data_dir",  default="data/PlantVillage")
parser.add_argument("--output",    default="models")
parser.add_argument("--img_size",  type=int, default=128)
parser.add_argument("--epochs",    type=int, default=10)
parser.add_argument("--batch",     type=int, default=32)
args = parser.parse_args()

DATA_DIR = Path(args.data_dir)
OUT_DIR  = Path(args.output)
OUT_DIR.mkdir(exist_ok=True)

# ── Discover classes ──────────────────────────────────────────────────────────
EXTENSIONS = {".jpg", ".jpeg", ".png", ".JPG", ".JPEG", ".PNG"}
classes = sorted([d.name for d in DATA_DIR.iterdir() if d.is_dir()])
if not classes:
    raise RuntimeError(f"No subdirectories found in {DATA_DIR}")

print(f"Found {len(classes)} disease classes:")
for c in classes:
    count = sum(1 for f in (DATA_DIR / c).iterdir() if f.suffix in EXTENSIONS)
    print(f"  {c}: {count} images")

class_to_idx = {c: i for i, c in enumerate(classes)}
json.dump({"classes": classes, "class_to_idx": class_to_idx},
          open(OUT_DIR / "plant_classes.json", "w"), indent=2)
print(f"\nSaved {len(classes)} classes to models/plant_classes.json")

# ── Try TensorFlow path first ─────────────────────────────────────────────────
try:
    import tensorflow as tf
    from tensorflow.keras.applications import MobileNetV2
    from tensorflow.keras import layers, Model
    from tensorflow.keras.preprocessing.image import ImageDataGenerator
    from tensorflow.keras.callbacks import EarlyStopping, ReduceLROnPlateau

    print(f"\n✅ TensorFlow {tf.__version__} found — using MobileNetV2 transfer learning")

    IMG_SIZE = (args.img_size, args.img_size)

    datagen = ImageDataGenerator(
        rescale=1./255,
        validation_split=0.2,
        horizontal_flip=True,
        zoom_range=0.2,
        rotation_range=20,
        width_shift_range=0.1,
        height_shift_range=0.1,
    )

    train_gen = datagen.flow_from_directory(
        DATA_DIR, target_size=IMG_SIZE, batch_size=args.batch,
        class_mode="sparse", subset="training"
    )
    val_gen = datagen.flow_from_directory(
        DATA_DIR, target_size=IMG_SIZE, batch_size=args.batch,
        class_mode="sparse", subset="validation"
    )

    # Transfer learning
    base = MobileNetV2(input_shape=(*IMG_SIZE, 3), include_top=False,
                       weights="imagenet")
    base.trainable = False  # Freeze base

    inputs = tf.keras.Input(shape=(*IMG_SIZE, 3))
    x = base(inputs, training=False)
    x = layers.GlobalAveragePooling2D()(x)
    x = layers.Dropout(0.3)(x)
    x = layers.Dense(256, activation="relu")(x)
    x = layers.Dropout(0.2)(x)
    outputs = layers.Dense(len(classes), activation="softmax")(x)

    model = Model(inputs, outputs)
    model.compile(optimizer="adam",
                  loss="sparse_categorical_crossentropy",
                  metrics=["accuracy"])

    callbacks = [
        EarlyStopping(patience=3, restore_best_weights=True, verbose=1),
        ReduceLROnPlateau(patience=2, factor=0.5, verbose=1),
    ]

    history = model.fit(
        train_gen, validation_data=val_gen,
        epochs=args.epochs, callbacks=callbacks, verbose=1
    )

    # Fine-tune last 30 layers
    base.trainable = True
    for layer in base.layers[:-30]:
        layer.trainable = False
    model.compile(optimizer=tf.keras.optimizers.Adam(1e-5),
                  loss="sparse_categorical_crossentropy",
                  metrics=["accuracy"])
    model.fit(train_gen, validation_data=val_gen,
              epochs=5, callbacks=callbacks, verbose=1)

    model.save(OUT_DIR / "plant_disease_model.h5")

    val_loss, val_acc = model.evaluate(val_gen, verbose=0)
    meta = {
        "model_type": "MobileNetV2",
        "classes": classes,
        "num_classes": len(classes),
        "img_size": list(IMG_SIZE),
        "val_accuracy": round(float(val_acc), 4),
        "val_loss": round(float(val_loss), 4),
        "framework": "tensorflow",
    }
    json.dump(meta, open(OUT_DIR / "plant_meta.json", "w"), indent=2)
    print(f"\n✅ MobileNetV2 model saved. Val accuracy: {val_acc:.4f}")

except ImportError:
    # ── Fallback: HOG + GradientBoosting (CPU-friendly) ──────────────────────
    print("\n⚠️  TensorFlow not found. Using HOG features + GradientBoosting (CPU).")
    print("    For best accuracy install: pip install tensorflow")
    print("    Training now on HOG features (this may take a few minutes)...\n")

    from PIL import Image
    from skimage.feature import hog
    from sklearn.ensemble import GradientBoostingClassifier
    from sklearn.model_selection import train_test_split
    from sklearn.metrics import accuracy_score, classification_report

    IMG_SIZE = (64, 64)  # Smaller for HOG
    X_list, y_list = [], []
    MAX_PER_CLASS = 200  # Cap for speed; remove cap for full training

    for cls in classes:
        cls_dir = DATA_DIR / cls
        imgs = [f for f in cls_dir.iterdir() if f.suffix in EXTENSIONS][:MAX_PER_CLASS]
        for img_path in imgs:
            try:
                img = Image.open(img_path).convert("RGB").resize(IMG_SIZE)
                arr = np.array(img)
                fd = hog(arr, orientations=9, pixels_per_cell=(8, 8),
                         cells_per_block=(2, 2), channel_axis=-1)
                X_list.append(fd)
                y_list.append(class_to_idx[cls])
            except Exception:
                continue

    X = np.array(X_list)
    y = np.array(y_list)
    print(f"Extracted HOG features from {len(X)} images ({X.shape[1]} features each)")

    X_tr, X_te, y_tr, y_te = train_test_split(X, y, test_size=0.2,
                                               random_state=42, stratify=y)
    clf = GradientBoostingClassifier(n_estimators=150, max_depth=4,
                                     learning_rate=0.1, random_state=42)
    clf.fit(X_tr, y_tr)
    acc = accuracy_score(y_te, clf.predict(X_te))
    print(f"\nValidation accuracy: {acc:.4f}")
    print(classification_report(y_te, clf.predict(X_te),
                                 target_names=classes, zero_division=0))

    joblib.dump(clf, OUT_DIR / "plant_disease_model.pkl")
    meta = {
        "model_type": "HOG+GradientBoosting",
        "classes": classes,
        "num_classes": len(classes),
        "img_size": list(IMG_SIZE),
        "val_accuracy": round(float(acc), 4),
        "framework": "sklearn",
        "hog_params": {"orientations": 9, "pixels_per_cell": [8, 8],
                       "cells_per_block": [2, 2]},
    }
    json.dump(meta, open(OUT_DIR / "plant_meta.json", "w"), indent=2)
    print(f"\n✅ HOG model saved to models/plant_disease_model.pkl")

print("\n📁 Output files:")
for f in sorted(OUT_DIR.iterdir()):
    print(f"  {f}")
print("\n✅ Training complete!")
