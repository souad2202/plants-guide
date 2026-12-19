import json
import os
from collections import Counter

import numpy as np
import tensorflow as tf
from tensorflow.keras import layers, Model

# ---------------- Settings ----------------
IMG = 224                                # input image size (MobileNetV2 expects 224x224)
BATCH = 32                               # images processed before each weight update
ROOT = "poisonous_plants_dataset"        # folder containing train / valid / test


# ---------------- Load the data ----------------
def load(split, shuffle):
    """Each sub-folder of <ROOT>/<split> is treated as one class."""
    return tf.keras.utils.image_dataset_from_directory(
        f"{ROOT}/{split}",
        image_size=(IMG, IMG),
        batch_size=BATCH,
        shuffle=shuffle,
        seed=42,
    )

train_ds = load("train", True)
val_ds = load("valid", False)
test_ds = load("test", False)

classes = train_ds.class_names           # sorted alphabetically by Keras
with open("classes.json", "w", encoding="utf-8") as f:
    json.dump(classes, f, ensure_ascii=False)
print("Number of classes:", len(classes), classes)


# ---------------- Class weights (handle imbalance) ----------------
counts = [len(os.listdir(f"{ROOT}/train/{c}")) for c in classes]
print("\nTraining images per class:")
for c, n in zip(classes, counts):
    print(f"  {c:22s} {n}")

# Rare classes (the toxic plants) get a larger weight, so mistakes on them cost more.
# The square root softens the effect so we don't over-correct.
mx = max(counts)
class_weight = {i: (mx / n) ** 0.5 for i, n in enumerate(counts)}
print("\nClass weights:", {classes[i]: round(w, 2) for i, w in class_weight.items()})

train_ds = train_ds.prefetch(tf.data.AUTOTUNE)
val_ds = val_ds.prefetch(tf.data.AUTOTUNE)


# ---------------- Data augmentation (active only during training) ----------------
aug = tf.keras.Sequential([
    layers.RandomFlip("horizontal"),
    layers.RandomRotation(0.15),
    layers.RandomZoom(0.15),
    layers.RandomContrast(0.2),
    layers.RandomBrightness(0.2),
])


# ---------------- Build the model (transfer learning) ----------------
base = tf.keras.applications.MobileNetV2(
    input_shape=(IMG, IMG, 3), include_top=False, weights="imagenet")
base.trainable = False                   # freeze the pretrained layers for stage 1

inputs = tf.keras.Input((IMG, IMG, 3))
x = aug(inputs)
x = tf.keras.applications.mobilenet_v2.preprocess_input(x)   # scales pixels to [-1, 1]
x = base(x, training=False)
x = layers.GlobalAveragePooling2D()(x)   # compress feature maps into one vector
x = layers.Dropout(0.3)(x)               # randomly switch off 30% of units (anti-overfitting)
outputs = layers.Dense(len(classes), activation="softmax")(x)   # probability per class
model = Model(inputs, outputs)


# ---------------- Stage 1: train only the new top layer ----------------
model.compile(
    optimizer=tf.keras.optimizers.Adam(1e-3),
    loss="sparse_categorical_crossentropy",
    metrics=["accuracy"],
)
model.fit(train_ds, validation_data=val_ds, epochs=10, class_weight=class_weight)


# ---------------- Stage 2: fine-tune the last 30 layers of MobileNetV2 ----------------
base.trainable = True
for layer in base.layers[:-30]:
    layer.trainable = False

model.compile(
    optimizer=tf.keras.optimizers.Adam(1e-5),     # very small learning rate
    loss="sparse_categorical_crossentropy",
    metrics=["accuracy"],
)
early_stop = tf.keras.callbacks.EarlyStopping(
    monitor="val_loss", patience=3, restore_best_weights=True)
model.fit(train_ds, validation_data=val_ds, epochs=8,
          class_weight=class_weight, callbacks=[early_stop])


# ---------------- Evaluation on the test set ----------------
loss, acc = model.evaluate(test_ds)
print(f"\nOverall test accuracy: {acc * 100:.1f}%")

y_true, y_pred = [], []
for imgs, labels in test_ds:
    y_true.extend(labels.numpy())
    y_pred.extend(np.argmax(model.predict(imgs, verbose=0), axis=1))
y_true, y_pred = np.array(y_true), np.array(y_pred)

print("\nAccuracy per class:")
for i, c in enumerate(classes):
    mask = y_true == i
    if mask.sum():
        print(f"  {c:22s} {(y_pred[mask] == i).mean() * 100:5.1f}%   ({mask.sum()} images)")


# ---------------- Safety analysis: toxic plants predicted as safe ----------------
with open("plants_info.json", encoding="utf-8") as f:
    info = json.load(f)
toxic = np.array([bool(info.get(c, {}).get("toxic")) for c in classes])

dangerous = toxic[y_true] & ~toxic[y_pred]
total_toxic = toxic[y_true].sum()
print(f"\nToxic plants predicted as SAFE: {dangerous.sum()} of {total_toxic} "
      f"({dangerous.sum() / total_toxic * 100:.1f}%)")
for t, p in zip(y_true[dangerous], y_pred[dangerous]):
    print(f"   {classes[t]} -> predicted as {classes[p]}")

errors = [(classes[t], classes[p]) for t, p in zip(y_true, y_pred) if t != p]
print("\nMost frequent mistakes (true -> predicted):")
for (a, b), n in Counter(errors).most_common(10):
    print(f"   {a} -> {b}: {n}")


# ---------------- Save ----------------
model.save("model.keras")
print("\nSaved model.keras")