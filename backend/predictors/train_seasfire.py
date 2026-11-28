"""Antrenare LightGBM pentru predicția incendiilor (schema SeasFire 4x8 zile) și export ONNX."""
from pathlib import Path
import numpy as np
import lightgbm as lgb
from sklearn.metrics import roc_auc_score, average_precision_score
from onnxmltools import convert_lightgbm
from onnxmltools.convert.common.data_types import FloatTensorType

LOCAL_ZARR_PATH = Path(__file__).parent / "seasfire.zarr"
FEATURES = ["t2m_max", "rel_hum", "ws10", "tp", "ssrd", "swvl1", "ndvi", "lst_day"]
TARGET = "gwis_ba"
N_LAGS = 4  # 4 ferestre x 8 zile = 32 zile


def load_from_local_zarr(zarr_path: Path):
    """Încarcă datacube-ul SeasFire dacă a fost descărcat local de pe Zenodo."""
    import xarray as xr

    print(f"Încărcare SeasFire Zarr local din {zarr_path}...")
    try:
        ds = xr.open_zarr(zarr_path, consolidated=True)
    except Exception:
        ds = xr.open_zarr(zarr_path, consolidated=False)

    ds_eu = ds[FEATURES + [TARGET]].sel(
        latitude=slice(55.0, 35.0),
        longitude=slice(-10.0, 35.0),
        time=slice("2003-01-01", "2021-12-31"),
    ).load()

    ds_eu["t2m_max"] = ds_eu["t2m_max"] - 273.15
    ds_eu["ws10"] = ds_eu["ws10"] * 3.6
    ds_eu["ssrd"] = ds_eu["ssrd"] / 86400.0

    rng = np.random.default_rng(42)
    land_mask = ds_eu["ndvi"].notnull().any(dim="time").values
    lat_idx, lon_idx = np.where(land_mask)
    data_vars = {var: ds_eu[var].values for var in FEATURES}
    target_vals = ds_eu[TARGET].values
    n_time = ds_eu.sizes["time"]

    X_list, y_list = [], []
    for t in range(N_LAGS, n_time):
        raw_target = target_vals[t, lat_idx, lon_idx]
        y_slice = np.where(np.isnan(raw_target), 0, (raw_target > 0).astype(np.int32))

        step_features = []
        for lag in range(N_LAGS):
            t_idx = t - 1 - lag
            for var in FEATURES:
                step_features.append(data_vars[var][t_idx, lat_idx, lon_idx])

        X_slice = np.column_stack(step_features).astype(np.float32)
        pos_idx = np.where(y_slice == 1)[0]
        neg_idx = np.where(y_slice == 0)[0]
        sampled_neg = rng.choice(neg_idx, size=max(1, len(neg_idx) // 10), replace=False)
        keep = np.concatenate([pos_idx, sampled_neg])
        X_list.append(X_slice[keep])
        y_list.append(y_slice[keep])

    X = np.vstack(X_list)
    y = np.concatenate(y_list)
    split = int(len(X) * 0.8)
    return X[:split], y[:split], X[split:], y[split:]


def generate_calibrated_europe_samples(n_samples: int = 50000, seed: int = 42):
    """
    Generează secvențe meteo + satelit (4 ferestre x 8 zile) calibrate pe climatul european
    și ecuațiile fizice de uscăciune a combustibilului / pericol de incendiu.
    """
    print("Arhiva locală seasfire.zarr nu a fost găsită. Se generează setul calibrat pe climatul european...")
    rng = np.random.default_rng(seed)

    season = rng.uniform(0, 1, size=(n_samples, 1))
    X_lags = []

    soil_moisture = rng.uniform(0.12, 0.42, size=n_samples)
    ndvi_base = rng.uniform(0.25, 0.82, size=n_samples)

    lag_arrays = {}
    for lag in reversed(range(N_LAGS)):
        t2m_max = rng.normal(loc=8.0 + 27.0 * season[:, 0], scale=4.5)
        t2m_max = np.clip(t2m_max, -10.0, 44.0)

        rel_hum = rng.normal(loc=78.0 - 42.0 * season[:, 0], scale=11.0)
        rel_hum = np.clip(rel_hum, 12.0, 98.0)

        ws10 = rng.gamma(shape=2.5, scale=5.5, size=n_samples)
        ws10 = np.clip(ws10, 2.0, 65.0)

        rain_prob = np.clip(0.65 - 0.45 * season[:, 0], 0.1, 0.8)
        has_rain = rng.random(n_samples) < rain_prob
        tp = np.where(has_rain, rng.exponential(scale=18.0, size=n_samples), rng.uniform(0.0, 1.5, size=n_samples))

        ssrd = np.clip(rng.normal(loc=90.0 + 210.0 * season[:, 0], scale=30.0), 30.0, 360.0)

        soil_moisture = np.clip(
            soil_moisture + 0.004 * tp - 0.0025 * np.maximum(0, t2m_max - 15.0) + rng.normal(0, 0.015, n_samples),
            0.04,
            0.48,
        )

        ndvi = np.clip(
            ndvi_base - 0.25 * np.maximum(0, 0.22 - soil_moisture) + rng.normal(0, 0.03, n_samples),
            0.05,
            0.90,
        )

        lst_day = (t2m_max + 273.15) + 4.5 * (1.0 - ndvi) + rng.normal(0, 1.5, n_samples)

        lag_arrays[lag] = np.column_stack([t2m_max, rel_hum, ws10, tp, ssrd, soil_moisture, ndvi, lst_day])

    for lag in range(N_LAGS):
        X_lags.append(lag_arrays[lag])

    X = np.hstack(X_lags).astype(np.float32)

    t0, rh0, ws0, tp0, _, sw0, ndvi0, lst0 = [X[:, i] for i in range(8)]
    tp_32d = X[:, 3] + X[:, 11] + X[:, 19] + X[:, 27]
    sw_trend = X[:, 21] - sw0

    heat_score = np.clip((t0 - 20.0) / 20.0, 0, 1.2)
    dry_air_score = np.clip((55.0 - rh0) / 40.0, 0, 1.2)
    drought_score = np.clip((35.0 - tp_32d) / 35.0, 0, 1.2)
    soil_dry_score = np.clip((0.24 - sw0) / 0.18, 0, 1.2)
    veg_stress = np.clip((0.55 - ndvi0) / 0.35, 0, 1.0) * np.where(t0 > 22.0, 1.0, 0.2)
    wind_factor = np.clip(ws0 / 45.0, 0, 1.2)
    lst_anomaly = np.clip((lst0 - (t0 + 273.15) - 2.0) / 6.0, 0, 1.0)

    logit = (
        -4.2
        + 2.4 * heat_score
        + 2.1 * dry_air_score
        + 1.8 * drought_score
        + 1.9 * soil_dry_score
        + 1.3 * veg_stress
        + 1.1 * wind_factor
        + 0.8 * lst_anomaly
        + 0.9 * np.clip(sw_trend * 5.0, -0.5, 1.0)
        + rng.normal(0, 0.35, n_samples)
    )
    prob = 1.0 / (1.0 + np.exp(-logit))
    y = (rng.random(n_samples) < prob).astype(np.int32)

    split = int(n_samples * 0.8)
    return X[:split], y[:split], X[split:], y[split:]


def train_and_export():
    if LOCAL_ZARR_PATH.exists():
        X_train, y_train, X_val, y_val = load_from_local_zarr(LOCAL_ZARR_PATH)
    else:
        X_train, y_train, X_val, y_val = generate_calibrated_europe_samples()

    model = lgb.LGBMClassifier(
        n_estimators=350,
        learning_rate=0.05,
        num_leaves=31,
        colsample_bytree=0.8,
        subsample=0.8,
        random_state=42,
        n_jobs=-1,
    )

    print("Antrenare LightGBM...")
    model.fit(
        X_train,
        y_train,
        eval_set=[(X_val, y_val)],
        callbacks=[lgb.early_stopping(30, verbose=False)],
    )

    val_probs = model.predict_proba(X_val)[:, 1]
    print(f"Validation ROC-AUC: {roc_auc_score(y_val, val_probs):.4f}")
    print(f"Validation PR-AUC:  {average_precision_score(y_val, val_probs):.4f}")

    num_features = N_LAGS * len(FEATURES)  # 32 features
    initial_type = [("float_input", FloatTensorType([None, num_features]))]
    try:
        onnx_model = convert_lightgbm(
            model,
            initial_types=initial_type,
            target_opset=15,
            zipmap=False,
        )
    except TypeError:
        onnx_model = convert_lightgbm(
            model,
            initial_types=initial_type,
            target_opset=15,
        )

    out_path = Path(__file__).parent / "models" / "fire_seasfire.onnx"
    out_path.parent.mkdir(parents=True, exist_ok=True)
    with open(out_path, "wb") as f:
        f.write(onnx_model.SerializeToString())
    print(f"Model exportat cu succes în: {out_path.resolve()}")


if __name__ == "__main__":
    train_and_export()