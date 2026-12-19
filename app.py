import io
import json
import numpy as np
import tensorflow as tf
from flask import Flask, request, jsonify, send_from_directory
from PIL import Image, ImageOps

app = Flask(__name__, static_folder="static")#create app upload file static means app.js and index.html

# ---------------- Load everything once at startup ----------------
model = tf.keras.models.load_model("model.keras")# upload modal خطرة time 20 seconds lateيتأخر

with open("classes.json", encoding="utf-8") as f:
    classes = json.load(f)  # read name of flowers كيما مرتبة mainخدمها
  # class names, in the model's output order
with open("plants_info.json", encoding="utf-8") as f:
    info = json.load(f)  #read by name of  flower :description, toxicity, symptoms, ...

# ---------------- Safety settings ----------------
MIN_CONFIDENCE = 0.60    # below this -> "can't be sure" لا استطيع الجزم
TOXIC_GUARD = 0.25       # if the combined probability of toxic classes is at least this,
                         # never answer "non-toxic"
USE_TTA = True           # test-time augmentation: average predictions over 4 views

# Indices of toxic classes (used for the guard rule)
# يعطيني قائمة الاصناف السامة يعطي رقم كل صنف و اسمه 
toxic_idx = [i for i, c in enumerate(classes) if info.get(c, {}).get("toxic")]#true اذا كانت toxic
#
missing = [c for c in classes if c not in info]
if missing:
    print("Warning: classes missing from plants_info.json:", missing)

def make_views(pil_img):
    """Return the image as a batch: original, mirrored, center-cropped, cropped+mirrored."""
    w, h = pil_img.size
    base = pil_img.resize((224, 224))
    crop = pil_img.crop((int(w * .1), int(h * .1), int(w * .9), int(h * .9))).resize((224, 224))
    views = [base, ImageOps.mirror(base), crop, ImageOps.mirror(crop)]
    return np.stack([np.array(v, dtype="float32") for v in views])

@app.route("/")# open  http://localhost:5000
def index():
    return send_from_directory("static", "index.html")

@app.post("/api/analyze")
def analyze():
    f = request.files.get("image")
    if not f:
        return jsonify(error="No image"), 400

    try:
        img = Image.open(io.BytesIO(f.read()))
        img = ImageOps.exif_transpose(img).convert("RGB")   # fix phone-photo rotation
    except Exception:
        return jsonify(error="Invalid file"), 400

    # Preprocessing (scaling to [-1, 1]) is inside the model, so we do NOT divide by 255.
    if USE_TTA:
        probs = model.predict(make_views(img), verbose=0).mean(axis=0)
    else:
        arr = np.expand_dims(np.array(img.resize((224, 224)), dtype="float32"), 0)
        probs = model.predict(arr, verbose=0)[0]

    top = probs.argsort()[::-1][:3]          # three most likely classes
    best = int(top[0])
    conf = float(probs[best])
    key = classes[best]
    p = info.get(key, {})
    toxic_prob = float(probs[toxic_idx].sum()) if toxic_idx else 0.0

    alternatives = [
        {
            "name": info.get(classes[i], {}).get("name_ar", classes[i]),
            "confidence": round(float(probs[i]) * 100, 1),
        }
        for i in top
    ]
    # "Unsure" if confidence is low, or if the top class is non-toxic
    # while there is a meaningful chance the plant is toxic.
    unsure = conf < MIN_CONFIDENCE or (not p.get("toxic") and toxic_prob >= TOXIC_GUARD)
    if unsure:
        return jsonify(
            status="unsure",
            confidence=round(conf * 100, 1),
            toxic_probability=round(toxic_prob * 100, 1),
            alternatives=alternatives,
        )
    return jsonify(
        status="ok",
        key=key,
        name=p.get("name_ar", key),
        name_en=p.get("name_en", ""),
        scientific_name=p.get("scientific_name", ""),
        toxic=bool(p.get("toxic")),
        toxicity_level=p.get("toxicity_level", ""),
        toxic_parts=p.get("toxic_parts", []),
        symptoms=p.get("symptoms", []),
        pets_risk=p.get("pets_risk", ""),
        first_aid=p.get("first_aid", ""),
        definition=p.get("definition", "No description available."),
        danger=p.get("danger", "No information available."),
        symbolism=p.get("symbolism", "No information available."),
        images=p.get("images", []),
        confidence=round(conf * 100, 1),
        alternatives=alternatives,
    )
if __name__ == "__main__":
    app.run(debug=False, port=5000)