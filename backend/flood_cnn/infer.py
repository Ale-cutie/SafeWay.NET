import io, os
import numpy as np
from PIL import Image
_M = None
PATH = os.path.join(os.path.dirname(__file__), "flood_model.keras")

def available():
    return os.path.exists(PATH)

def predict(img_bytes):
    """Returnează probabilitatea ca imaginea (tile satelit/foto) să arate inundație."""
    global _M
    import tensorflow as tf
    if _M is None:
        _M = tf.keras.models.load_model(PATH)
    im = Image.open(io.BytesIO(img_bytes)).convert("RGB").resize((224, 224))
    x = tf.keras.applications.mobilenet.preprocess_input(np.asarray(im, dtype="float32")[None])
    return float(_M.predict(x, verbose=0)[0][0])
