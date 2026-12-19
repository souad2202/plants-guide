# Poisonous Plants Detector (المشتل)

Student project: identifies a plant from a photo among 15 classes and shows
whether it is toxic, with symptoms and first aid.

## Important
Results are approximate. The model can be wrong. Never use it to decide
if a plant is safe to eat or touch. In case of poisoning, contact a doctor
or a poison control center.

## How it works
1. `split_flower.py` splits the images into train / valid / test (70 / 20 / 10).
2. `main.py` trains a MobileNetV2 model (transfer learning, then fine-tuning
   of the last 30 layers) and saves `model.keras` and `classes.json`.
3. `app.py` is a Flask server that loads the model and serves the website
   (`static/index.html`, `static/app.js`).

## Safety rules in the app
- If confidence is below 60%, the app answers "can't be sure".
- If the top class is non-toxic but the combined probability of toxic
  classes is at least 25%, the app also answers "can't be sure".

## Results (test set, 588 images)
- Overall accuracy: 88.3%
- Toxic plants predicted as safe: 20 of 252 (7.9%), 17 of them tulips
  (mild toxicity). The most serious miss: oleander predicted as sunflower.
- Most frequent confusion: tulip <-> rose.
- Rare classes have only 13 to 15 test images, so their per-class
  accuracy is not reliable.

## Data
Images were collected for 15 classes (3717 train / 1054 valid / 588 test).
The images are not included in this repository.

Source: Kaggle "Poisonous Plants Dataset" and Kaggle "Flowers Recognition",
extended with web-collected images for hydrangea, daffodil, wisteria,
foxglove and oleander.

## Limitations
- Only 15 plant types; any other plant will be mapped to one of them.
- Confusion between similar flowers (tulip / rose).
- Small test sets for rare classes.

## Run locally
```
pip install -r requirements.txt
