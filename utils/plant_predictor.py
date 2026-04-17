"""
utils/plant_predictor.py
Runs inference on leaf images using the trained PlantVillage model.
Supports both TF/Keras (MobileNetV2) and sklearn (HOG) backends.
"""

import json
import numpy as np
from pathlib import Path
from PIL import Image

BASE = Path(__file__).parent.parent / "models"

_model_cache = {}
_meta_cache = None


def _load_meta():
    global _meta_cache
    if _meta_cache is None:
        meta_path = BASE / "plant_meta.json"
        if meta_path.exists():
            with open(meta_path) as f:
                _meta_cache = json.load(f)
        else:
            _meta_cache = {"available": False, "reason": "Model not trained yet"}
    return _meta_cache


def is_model_available():
    meta = _load_meta()
    if not meta.get("available", True):
        return False
    # Check if model file exists
    tf_model = BASE / "plant_disease_model.h5"
    sk_model = BASE / "plant_disease_model.pkl"
    return tf_model.exists() or sk_model.exists()


def predict_disease(image: Image.Image):
    """
    Run disease prediction on a PIL Image.
    Returns dict with disease class, confidence, top3, and remedies.
    """
    meta = _load_meta()
    if not is_model_available():
        return {
            "available": False,
            "message": (
                "Plant disease model not trained yet.\n\n"
                "Run this command with your PlantVillage data:\n"
                "  python training/train_plant_disease.py "
                "--data_dir data/PlantVillage --output models/"
            )
        }

    classes = meta["classes"]
    img_size = tuple(meta.get("img_size", [128, 128]))
    framework = meta.get("framework", "sklearn")

    img_rgb = image.convert("RGB").resize(img_size)

    if framework == "tensorflow":
        try:
            import tensorflow as tf
            if "tf_model" not in _model_cache:
                _model_cache["tf_model"] = tf.keras.models.load_model(
                    BASE / "plant_disease_model.h5"
                )
            model = _model_cache["tf_model"]
            arr = np.array(img_rgb, dtype=np.float32) / 255.0
            arr = np.expand_dims(arr, 0)
            proba = model.predict(arr, verbose=0)[0]
        except Exception as e:
            return {"available": False, "message": f"TF inference error: {e}"}

    else:  # sklearn HOG
        try:
            import joblib
            from skimage.feature import hog
            if "sk_model" not in _model_cache:
                _model_cache["sk_model"] = joblib.load(BASE / "plant_disease_model.pkl")
            model = _model_cache["sk_model"]
            arr = np.array(img_rgb.resize((64, 64)))
            fd = hog(arr, orientations=9, pixels_per_cell=(8, 8),
                     cells_per_block=(2, 2), channel_axis=-1)
            proba = model.predict_proba([fd])[0]
        except Exception as e:
            return {"available": False, "message": f"SKLearn inference error: {e}"}

    top_idx = int(np.argmax(proba))
    top3_idx = np.argsort(proba)[::-1][:3]
    top3 = [(classes[i], round(float(proba[i]) * 100, 1)) for i in top3_idx]

    disease_name = classes[top_idx]
    confidence = round(float(proba[top_idx]) * 100, 1)

    # Parse disease name (PlantVillage format: "Crop___Disease")
    parts = disease_name.replace("___", "|").replace("__", " ").split("|")
    plant = parts[0].replace("_", " ") if len(parts) > 0 else disease_name
    condition = parts[1].replace("_", " ") if len(parts) > 1 else ""
    is_healthy = "healthy" in disease_name.lower()

    # Remedies (agronomic knowledge)
    remedies = get_remedies(disease_name)

    return {
        "available": True,
        "disease_class": disease_name,
        "plant": plant,
        "condition": condition,
        "is_healthy": is_healthy,
        "confidence": confidence,
        "top3": top3,
        "remedies": remedies,
        "model_accuracy": meta.get("val_accuracy", None),
        "model_type": meta.get("model_type", "Unknown"),
    }


def get_remedies(disease_class: str) -> dict:
    """
    Agronomic remedies database for PlantVillage classes.
    Returns action plan based on detected disease.
    """
    d = disease_class.lower()

    if "healthy" in d:
        return {
            "status": "Healthy",
            "action": "No treatment needed. Continue regular monitoring.",
            "prevention": "Maintain proper irrigation and nutrient balance.",
            "severity": "None",
        }

    remedies_db = {
        "apple_scab":       {"fungicide": "Captan or Mancozeb", "severity": "Medium",
                             "action": "Apply fungicide at pink bud stage. Remove infected leaves."},
        "black_rot":        {"fungicide": "Captan or Thiophanate-methyl", "severity": "High",
                             "action": "Prune infected wood, apply fungicide, improve air circulation."},
        "rust":             {"fungicide": "Myclobutanil or Propiconazole", "severity": "Medium",
                             "action": "Remove infected leaves, apply systemic fungicide."},
        "leaf_blight":      {"fungicide": "Copper-based fungicide", "severity": "High",
                             "action": "Apply copper spray. Avoid overhead irrigation."},
        "mosaic_virus":     {"pesticide": "Control aphids with Imidacloprid", "severity": "High",
                             "action": "Remove infected plants. Control vector insects."},
        "late_blight":      {"fungicide": "Metalaxyl + Mancozeb", "severity": "Very High",
                             "action": "Emergency spray every 5 days. Remove all infected tissue."},
        "early_blight":     {"fungicide": "Chlorothalonil or Mancozeb", "severity": "Medium",
                             "action": "Apply protectant fungicide. Improve plant spacing."},
        "bacterial_spot":   {"treatment": "Copper hydroxide spray", "severity": "Medium",
                             "action": "Apply copper bactericide. Avoid working with wet plants."},
        "powdery_mildew":   {"fungicide": "Sulfur or Potassium bicarbonate", "severity": "Medium",
                             "action": "Apply sulfur fungicide. Improve air circulation."},
        "cercospora":       {"fungicide": "Azoxystrobin or Pyraclostrobin", "severity": "Medium",
                             "action": "Apply fungicide at first sign. Rotate crops."},
        "northern_leaf_blight": {"fungicide": "Propiconazole or Azoxystrobin", "severity": "High",
                                  "action": "Apply fungicide at early tassel stage."},
    }

    for key, remedy in remedies_db.items():
        if key.replace("_", " ") in d.replace("_", " "):
            remedy["prevention"] = "Practice crop rotation and remove plant debris after harvest."
            remedy["organic_option"] = "Neem oil spray (5ml/L) as organic alternative."
            return remedy

    # Generic fallback
    return {
        "status": "Disease Detected",
        "action": "Consult local agricultural extension officer for specific treatment.",
        "prevention": "Improve sanitation, crop rotation, and balanced nutrition.",
        "severity": "Unknown",
        "organic_option": "Neem oil spray as general preventive measure.",
    }
