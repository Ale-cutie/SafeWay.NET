"""Clasificator inundat / neinundat pe imagini (transfer learning MobileNet), aceeași idee ca în
repo-ul nanditha213/Natural-Disaster-Prediction (FloodDetection.ipynb), rescris ca script.
Date: data/train|valid|test/{flooding,no_flooding}/*.jpg  (ex. un dataset Kaggle de inundații sau
decupaje Sentinel-2 etichetate; pentru segmentare vezi Sen1Floods11 / UNOSAT).
Rulare: pip install -r requirements-ml.txt && python train.py"""
import tensorflow as tf
from tensorflow import keras
from tensorflow.keras.preprocessing.image import ImageDataGenerator

pre = tf.keras.applications.mobilenet.preprocess_input
gen = lambda p, sh: ImageDataGenerator(preprocessing_function=pre).flow_from_directory(
    p, target_size=(224, 224), batch_size=16, class_mode="categorical", shuffle=sh)
train, valid = gen("data/train", True), gen("data/valid", False)

base = tf.keras.applications.MobileNet(weights="imagenet", include_top=False, input_shape=(224, 224, 3))
for l in base.layers[:-12]:
    l.trainable = False
x = keras.layers.GlobalAveragePooling2D()(base.output)
x = keras.layers.Dropout(0.2)(x)
out = keras.layers.Dense(2, activation="softmax")(x)
model = keras.Model(base.input, out)
model.compile(optimizer=keras.optimizers.Adam(1e-4), loss="categorical_crossentropy", metrics=["accuracy"])
model.fit(train, validation_data=valid, epochs=10)
print("class order:", train.class_indices)  # flooding trebuie să fie indexul 0 (ordine alfabetică)
model.save("flood_cnn/flood_model.keras")
