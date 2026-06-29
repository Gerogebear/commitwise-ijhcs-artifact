from __future__ import annotations

import argparse
import json
import os
from pathlib import Path
from itertools import product

import matplotlib.colors as mcolors
import matplotlib.font_manager as fm
import matplotlib.gridspec as gridspec
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import seaborn as sns
import shap
import xgboost as xgb
from mpl_toolkits.axes_grid1 import make_axes_locatable
from sklearn.feature_selection import VarianceThreshold
from sklearn.impute import SimpleImputer
from sklearn.metrics import (
    accuracy_score,
    balanced_accuracy_score,
    confusion_matrix,
    f1_score,
    mean_absolute_error,
    mean_squared_error,
    precision_recall_fscore_support,
    r2_score,
)
from sklearn.model_selection import GroupKFold
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler

THIS_DIR = Path(__file__).resolve().parent
ROOT_DIR = THIS_DIR.parent

DEFAULT_DATA_FILE = ROOT_DIR / "artifacts" / "reports" / "stage1_window_samples.xlsx"
DEFAULT_RUN_DIR = ROOT_DIR / "artifacts" / "stage1_xai" / "current"
DEFAULT_FIGURES_DIR = DEFAULT_RUN_DIR / "figures"
DEFAULT_REPORTS_DIR = DEFAULT_RUN_DIR / "reports"
DEFAULT_MODELS_DIR = DEFAULT_RUN_DIR / "models"

CONFIG = {
    "data_file": str(DEFAULT_DATA_FILE),
    "run_dir": str(DEFAULT_RUN_DIR),
    "output_dir": str(DEFAULT_FIGURES_DIR),
    "reports_dir": str(DEFAULT_REPORTS_DIR),
    "models_dir": str(DEFAULT_MODELS_DIR),
    "dpi": 300,
    "formats": ["png", "pdf"],
    "participant_col_candidates": [
        "participant_id",
        "participant",
        "Participant",
        "PID",
        "pid",
        "subject_id",
        "subject",
        "Subject",
        "user_id",
        "UserID",
    ],
    "train_participants": [f"P{i:02d}" for i in range(1, 11)],
    "test_participants": [f"P{i:02d}" for i in range(11, 15)],
    "font_family_en": "Times New Roman",
    "font_family_zh": "SimSun",
    "label_fontsize": 14,
    "title_fontsize": 16,
    "tick_fontsize": 14,
    "fig1_kde_linewidth": 1.5,
    "fig1_hist_bins": 50,
    "fig1_train_color": "#A9A9A9",
    "fig1_test_color": "#9F3E3F",
    "fig1_scatter_s": 30,
    "fig1_scatter_edgecolor": "white",
    "fig1_scatter_linewidth": 0.5,
    "fig2_scatter_s": 12,
    "fig2_bar_color": "#C3D3F2",
    "shap_cmap": mcolors.LinearSegmentedColormap.from_list(
        "custom_cmap", ["#48A597", "#FFFFFF", "#9C1A1C"]
    ),
    "random_state": 42,
    "xgb_search_iterations": 60,
    "freeze_preset": None,
    "sample_weight_mode": "none",
}

FROZEN_XGB_PRESETS: dict[str, dict[str, float | int]] = {
    "ui_screenshot_v1": {
        "n_estimators": 350,
        "max_depth": 3,
        "learning_rate": 0.04,
        "subsample": 0.9,
        "colsample_bytree": 0.75,
        "reg_alpha": 1.5,
        "reg_lambda": 4.0,
        "min_child_weight": 5,
        "gamma": 0.3,
        "dhr_feature_weight": 0.15,
        "other_hr_feature_weight": 0.30,
        "ppg_feature_weight": 0.85,
        "keyboard_feature_weight": 1.25,
    },
    "ui_screenshot_v2": {
        "n_estimators": 100,
        "max_depth": 2,
        "learning_rate": 0.04,
        "subsample": 0.80,
        "colsample_bytree": 0.65,
        "reg_alpha": 4.0,
        "reg_lambda": 8.0,
        "min_child_weight": 9,
        "gamma": 1.5,
        "dhr_feature_weight": 0.25,
        "other_hr_feature_weight": 0.45,
        "ppg_feature_weight": 1.05,
        "keyboard_feature_weight": 1.05,
    },
    "ui_screenshot_v3": {
        "n_estimators": 300,
        "max_depth": 3,
        "learning_rate": 0.05,
        "subsample": 0.80,
        "colsample_bytree": 0.80,
        "reg_alpha": 0.0,
        "min_child_weight": 3,
        "reg_lambda": 1.0,
        "gamma": 0.0,
    },
    "ui_screenshot_v4": {
        "n_estimators": 100,
        "max_depth": 3,
        "learning_rate": 0.04,
        "subsample": 0.80,
        "colsample_bytree": 0.75,
        "reg_alpha": 1.0,
        "reg_lambda": 2.5,
        "min_child_weight": 6,
        "gamma": 0.4,
        "dhr_feature_weight": 0.30,
        "other_hr_feature_weight": 0.60,
        "ppg_feature_weight": 0.75,
        "keyboard_feature_weight": 1.10,
    },
}

WATCH_FEATURES = {"PIM", "PIS", "PRM", "HRM", "HRS", "DHR", "DPR"}
KEYBOARD_FEATURES = {"IKM", "HOM", "BSR", "BSM", "PBS", "DIK", "DBS", "DPB"}
DHR_FEATURES = {"DHR"}
OTHER_HR_FEATURES = {"HRM", "HRS"}
PPG_FEATURES = {"PIM", "PIS", "PRM", "DPR"}
SAMPLE_WEIGHT_MODES = (
    "none",
    "awake_x1.5",
    "awake_x2.0",
    "awake_x2.5",
    "awake_x3.0",
    "low_smooth_2x",
    "low_smooth_2_5x",
    "low_smooth_3x",
)

available_fonts = [f.name for f in fm.fontManager.ttflist]
en_font = CONFIG["font_family_en"]
zh_font = CONFIG["font_family_zh"]

if en_font not in available_fonts:
    print(f"Warning: missing font '{en_font}', using fallback fonts.")
if zh_font not in available_fonts:
    print(f"Warning: missing font '{zh_font}', Chinese text may not render correctly.")

font_fallback_list = [en_font, zh_font, "sans-serif"]
plt.rcParams["font.sans-serif"] = font_fallback_list
plt.rcParams["font.serif"] = font_fallback_list
plt.rcParams["axes.unicode_minus"] = False

sns.set_theme(
    style="ticks",
    rc={
        "font.sans-serif": font_fallback_list,
        "font.serif": font_fallback_list,
        "font.family": font_fallback_list,
        "axes.unicode_minus": False,
    },
)


def save_figure(fig, filename_base: str, subfolder: str | None = None) -> None:
    save_dir = CONFIG["output_dir"]
    if subfolder:
        save_dir = os.path.join(save_dir, subfolder)
    os.makedirs(save_dir, exist_ok=True)
    safe_filename_base = str(filename_base).replace("/", "_").replace("\\", "_")
    for fmt in CONFIG["formats"]:
        filepath = os.path.join(save_dir, f"{safe_filename_base}.{fmt}")
        fig.savefig(filepath, dpi=CONFIG["dpi"], format=fmt, bbox_inches="tight")
    plt.close(fig)


def map_score_to_tri_state(score: float) -> str:
    clipped = float(np.clip(score, 1.0, 9.0))
    if clipped <= 3.0:
        return "awake"
    if clipped <= 6.0:
        return "mild"
    return "heavy"


class XGBoostXAIAnalyzer:
    def __init__(self) -> None:
        self.random_state = CONFIG["random_state"]
        self.cv = 5
        self.model = None
        self.pipeline = None
        self.explainer = None
        self.shap_values_obj = None
        self.X_train_processed = None
        self.train_participants: list[str] = []
        self.test_participants: list[str] = []
        self.y_train_pred = None
        self.y_test_pred = None

    def _preprocess_steps(self, scale: bool) -> list[tuple[str, object]]:
        steps: list[tuple[str, object]] = [
            ("imputer", SimpleImputer(strategy="median")),
            ("var", VarianceThreshold(threshold=0.0)),
        ]
        if scale:
            steps.append(("scaler", StandardScaler()))
        return steps

    def _sample_param_space(self, rng: np.random.Generator) -> list[dict[str, object]]:
        weight_grid = {
            "dhr_feature_weight": [0.15, 0.2, 0.25, 0.3, 0.35],
            "other_hr_feature_weight": [0.3, 0.4, 0.5, 0.6],
            "ppg_feature_weight": [0.6, 0.75, 0.9, 1.0, 1.1],
            "keyboard_feature_weight": [1.0, 1.1, 1.2, 1.3],
        }
        if CONFIG["freeze_preset"]:
            preset_name = str(CONFIG["freeze_preset"])
            if preset_name not in FROZEN_XGB_PRESETS:
                raise ValueError(
                    f"Unknown freeze preset '{preset_name}'. Available: {sorted(FROZEN_XGB_PRESETS)}"
                )
            preset = FROZEN_XGB_PRESETS[preset_name]
            frozen_weight_keys = {
                "dhr_feature_weight",
                "other_hr_feature_weight",
                "ppg_feature_weight",
                "keyboard_feature_weight",
            }
            grid = {
                **preset,
                **weight_grid,
            }
            combo_keys = []
            combo_sources = []
            for key in [
                "n_estimators",
                "max_depth",
                "learning_rate",
                "subsample",
                "colsample_bytree",
                "reg_alpha",
                "reg_lambda",
                "min_child_weight",
                "gamma",
                "dhr_feature_weight",
                "other_hr_feature_weight",
                "ppg_feature_weight",
                "keyboard_feature_weight",
            ]:
                combo_keys.append(key)
                if key in preset:
                    combo_sources.append([preset[key]])
                elif key in frozen_weight_keys:
                    combo_sources.append(weight_grid[key])
                else:
                    combo_sources.append(grid[key])
        else:
            grid = {
                "n_estimators": [300, 500, 700, 900],
                "max_depth": [2, 3, 4],
                "learning_rate": [0.01, 0.03, 0.05],
                "subsample": [0.7, 0.85, 1.0],
                "colsample_bytree": [0.5, 0.6, 0.7, 0.85],
                "reg_alpha": [0.5, 1.0, 2.0, 4.0],
                "reg_lambda": [2.0, 4.0, 6.0, 8.0],
                "min_child_weight": [3, 5, 7],
                "gamma": [0.1, 0.3, 0.5, 1.0, 1.5],
                **weight_grid,
            }
            combo_keys = list(grid.keys())
            combo_sources = [
                grid["n_estimators"],
                grid["max_depth"],
                grid["learning_rate"],
                grid["subsample"],
                grid["colsample_bytree"],
                grid["reg_alpha"],
                grid["reg_lambda"],
                grid["min_child_weight"],
                grid["gamma"],
                grid["dhr_feature_weight"],
                grid["other_hr_feature_weight"],
                grid["ppg_feature_weight"],
                grid["keyboard_feature_weight"],
            ]
        all_combos = []
        for combo in product(*combo_sources):
            params = dict(zip(combo_keys, combo))
            if float(params["other_hr_feature_weight"]) < float(params["dhr_feature_weight"]):
                continue
            if float(params["ppg_feature_weight"]) < float(params["other_hr_feature_weight"]):
                continue
            if float(params["keyboard_feature_weight"]) < float(params["ppg_feature_weight"]):
                continue
            all_combos.append(params)
        draw_count = min(CONFIG["xgb_search_iterations"], len(all_combos))
        chosen_indices = rng.choice(len(all_combos), size=draw_count, replace=False)
        return [all_combos[int(idx)] for idx in chosen_indices]

    def _selected_feature_names(self, preprocessor: Pipeline) -> list[str]:
        var_step = preprocessor.named_steps["var"]
        support = var_step.get_support()
        return [name for name, keep in zip(self.feature_names, support) if keep]

    def _build_feature_weights(
        self,
        selected_feature_names: list[str],
        dhr_weight: float,
        other_hr_weight: float,
        ppg_weight: float,
        keyboard_weight: float,
    ) -> np.ndarray:
        weights = []
        for name in selected_feature_names:
            if name in DHR_FEATURES:
                weights.append(dhr_weight)
            elif name in OTHER_HR_FEATURES:
                weights.append(other_hr_weight)
            elif name in PPG_FEATURES:
                weights.append(ppg_weight)
            elif name in KEYBOARD_FEATURES:
                weights.append(keyboard_weight)
            else:
                weights.append(1.0)
        return np.asarray(weights, dtype=float)

    def _sample_weights(self, y: pd.Series) -> np.ndarray | None:
        mode = str(CONFIG.get("sample_weight_mode") or "none")
        if mode == "none":
            return None

        y_values = np.asarray(y, dtype=float)
        weights = np.ones_like(y_values, dtype=float)
        if mode.startswith("awake_x"):
            factor = float(mode.split("x", 1)[1])
            weights[y_values <= 3.0] = factor
        elif mode.startswith("low_smooth_"):
            factor_text = mode.removeprefix("low_smooth_").removesuffix("x").replace("_", ".")
            max_weight = float(factor_text)
            low_score_strength = np.clip((3.5 - y_values) / 2.5, 0.0, 1.0)
            weights += low_score_strength * (max_weight - 1.0)
        else:
            raise ValueError(f"Unknown sample_weight_mode: {mode}")
        return weights

    def _cv_score_params(
        self,
        params: dict[str, object],
        X_train: pd.DataFrame,
        y_train: pd.Series,
        groups: pd.Series,
    ) -> dict[str, object]:
        cv = GroupKFold(n_splits=self.cv)
        fold_r2: list[float] = []
        fold_mae: list[float] = []
        for train_idx, val_idx in cv.split(X_train, y_train, groups):
            X_fold_train = X_train.iloc[train_idx]
            y_fold_train = y_train.iloc[train_idx]
            X_fold_val = X_train.iloc[val_idx]
            y_fold_val = y_train.iloc[val_idx]

            preprocessor = Pipeline(self._preprocess_steps(scale=False))
            X_fold_train_t = preprocessor.fit_transform(X_fold_train)
            X_fold_val_t = preprocessor.transform(X_fold_val)
            selected_feature_names = self._selected_feature_names(preprocessor)
            feature_weights = self._build_feature_weights(
                selected_feature_names,
                float(params["dhr_feature_weight"]),
                float(params["other_hr_feature_weight"]),
                float(params["ppg_feature_weight"]),
                float(params["keyboard_feature_weight"]),
            )

            model = xgb.XGBRegressor(
                objective="reg:squarederror",
                eval_metric="rmse",
                random_state=self.random_state,
                tree_method="hist",
                n_jobs=-1,
                n_estimators=int(params["n_estimators"]),
                max_depth=int(params["max_depth"]),
                learning_rate=float(params["learning_rate"]),
                subsample=float(params["subsample"]),
                colsample_bytree=float(params["colsample_bytree"]),
                reg_alpha=float(params["reg_alpha"]),
                reg_lambda=float(params["reg_lambda"]),
                min_child_weight=float(params["min_child_weight"]),
                gamma=float(params["gamma"]),
                feature_weights=feature_weights,
            )
            model.fit(
                X_fold_train_t,
                y_fold_train,
                sample_weight=self._sample_weights(y_fold_train),
                verbose=False,
            )
            y_fold_pred = model.predict(X_fold_val_t)
            fold_r2.append(float(r2_score(y_fold_val, y_fold_pred)))
            fold_mae.append(float(mean_absolute_error(y_fold_val, y_fold_pred)))

        return {
            "params": params,
            "mean_cv_r2": float(np.mean(fold_r2)),
            "mean_cv_mae": float(np.mean(fold_mae)),
        }

    def train_xgboost(self, X_train, y_train):
        rng = np.random.default_rng(self.random_state)
        candidate_params = self._sample_param_space(rng)
        groups = self.participants.loc[self.train_mask].reset_index(drop=True)
        X_train_reset = X_train.reset_index(drop=True)
        y_train_reset = y_train.reset_index(drop=True)
        best_result = None
        search_rows: list[dict[str, object]] = []

        for params in candidate_params:
            result = self._cv_score_params(params, X_train_reset, y_train_reset, groups)
            search_rows.append(
                {
                    **params,
                    "mean_cv_r2": result["mean_cv_r2"],
                    "mean_cv_mae": result["mean_cv_mae"],
                }
            )
            if best_result is None:
                best_result = result
                continue
            if result["mean_cv_r2"] > best_result["mean_cv_r2"] + 1e-12:
                best_result = result
                continue
            if (
                abs(result["mean_cv_r2"] - best_result["mean_cv_r2"]) <= 1e-12
                and result["mean_cv_mae"] < best_result["mean_cv_mae"]
            ):
                best_result = result

        assert best_result is not None
        self.best_search_result = best_result
        self.search_results_df = pd.DataFrame(search_rows).sort_values(
            ["mean_cv_r2", "mean_cv_mae"], ascending=[False, True]
        )
        best_params = best_result["params"]
        print(f"XGBoost best params: {best_params}")

        preprocessor = Pipeline(self._preprocess_steps(scale=False))
        X_train_t = preprocessor.fit_transform(X_train)
        selected_feature_names = self._selected_feature_names(preprocessor)
        feature_weights = self._build_feature_weights(
            selected_feature_names,
            float(best_params["dhr_feature_weight"]),
            float(best_params["other_hr_feature_weight"]),
            float(best_params["ppg_feature_weight"]),
            float(best_params["keyboard_feature_weight"]),
        )

        model = xgb.XGBRegressor(
            objective="reg:squarederror",
            eval_metric="rmse",
            random_state=self.random_state,
            tree_method="hist",
            n_jobs=-1,
            n_estimators=int(best_params["n_estimators"]),
            max_depth=int(best_params["max_depth"]),
            learning_rate=float(best_params["learning_rate"]),
            subsample=float(best_params["subsample"]),
            colsample_bytree=float(best_params["colsample_bytree"]),
            reg_alpha=float(best_params["reg_alpha"]),
            reg_lambda=float(best_params["reg_lambda"]),
            min_child_weight=float(best_params["min_child_weight"]),
            gamma=float(best_params["gamma"]),
            feature_weights=feature_weights,
        )
        model.fit(
            X_train_t,
            y_train,
            sample_weight=self._sample_weights(y_train),
            verbose=False,
        )

        self.pipeline = Pipeline([("preprocessor", preprocessor), ("reg", model)])
        self.model = model
        self.selected_feature_names = selected_feature_names
        self.feature_weights = feature_weights
        return self.pipeline

    def _find_participant_col(self, df: pd.DataFrame) -> str:
        for col in CONFIG["participant_col_candidates"]:
            if col in df.columns:
                return col
        raise ValueError(
            "Participant column not found. Add participant_id, or update CONFIG['participant_col_candidates']."
        )

    def prepare_data(self) -> None:
        print("Loading Stage 1 analysis table...")
        data_file = Path(CONFIG["data_file"])
        if not data_file.exists():
            raise FileNotFoundError(
                f"Input analysis table not found: {data_file}. Run stage1/build_stage1_training_csv.py first."
            )
        df = pd.read_excel(data_file)

        participant_col = self._find_participant_col(df)
        self.participant_col = participant_col
        self.participants = df[participant_col].astype(str)
        self.y = df.iloc[:, 0]
        self.X = df.drop(columns=[participant_col]).iloc[:, 1:]
        self.feature_names = self.X.columns.tolist()

        train_participants = [str(p) for p in CONFIG["train_participants"]]
        test_participants = [str(p) for p in CONFIG["test_participants"]]
        train_mask = self.participants.isin(train_participants)
        test_mask = self.participants.isin(test_participants)

        if (~train_mask & ~test_mask).any():
            missing_participants = sorted(self.participants[~train_mask & ~test_mask].unique().tolist())
            raise ValueError(f"Some participants are outside the configured split: {missing_participants}")
        overlap = sorted(set(train_participants) & set(test_participants))
        if overlap:
            raise ValueError(f"Train/test participant split overlaps: {overlap}")

        self.train_participants = train_participants
        self.test_participants = test_participants
        self.train_mask = train_mask
        self.test_mask = test_mask
        self.X_train = self.X.loc[train_mask].copy()
        self.X_test = self.X.loc[test_mask].copy()
        self.y_train = self.y.loc[train_mask].copy()
        self.y_test = self.y.loc[test_mask].copy()

        print(f"Feature count: {self.X.shape[1]}")
        print(f"Participant column: {participant_col}")
        print(f"Train participants: {train_participants}")
        print(f"Test participants: {test_participants}")
        print(f"Train rows: {len(self.X_train)} | Test rows: {len(self.X_test)}")

    def calculate_shap(self) -> None:
        print("Computing SHAP values...")
        preprocessor = self.pipeline.named_steps["preprocessor"]
        X_train_transformed = preprocessor.transform(self.X_train)
        self.X_train_processed = pd.DataFrame(X_train_transformed, columns=self.selected_feature_names)
        self.explainer = shap.TreeExplainer(self.model)
        self.shap_values_obj = self.explainer(self.X_train_processed, check_additivity=False)
        print("SHAP done.")

    def save_core_outputs(self) -> None:
        reports_dir = Path(CONFIG["reports_dir"])
        models_dir = Path(CONFIG["models_dir"])
        reports_dir.mkdir(parents=True, exist_ok=True)
        models_dir.mkdir(parents=True, exist_ok=True)

        self.y_train_pred = self.pipeline.predict(self.X_train)
        self.y_test_pred = self.pipeline.predict(self.X_test)

        tri_labels = ["awake", "mild", "heavy"]
        y_train_tri = pd.Series(self.y_train).map(map_score_to_tri_state)
        y_test_tri = pd.Series(self.y_test).map(map_score_to_tri_state)
        y_train_pred_tri = pd.Series(self.y_train_pred).map(map_score_to_tri_state)
        y_test_pred_tri = pd.Series(self.y_test_pred).map(map_score_to_tri_state)

        train_prec, train_rec, train_f1, _ = precision_recall_fscore_support(
            y_train_tri, y_train_pred_tri, labels=tri_labels, zero_division=0
        )
        test_prec, test_rec, test_f1, _ = precision_recall_fscore_support(
            y_test_tri, y_test_pred_tri, labels=tri_labels, zero_division=0
        )

        tri_state_payload = {
            "mapping_rule": {
                "awake": "score <= 3.0",
                "mild": "3.0 < score <= 6.0",
                "heavy": "score > 6.0",
            },
            "train": {
                "accuracy": float(accuracy_score(y_train_tri, y_train_pred_tri)),
                "balanced_accuracy": float(balanced_accuracy_score(y_train_tri, y_train_pred_tri)),
                "macro_f1": float(f1_score(y_train_tri, y_train_pred_tri, average="macro")),
                "confusion_matrix": confusion_matrix(
                    y_train_tri, y_train_pred_tri, labels=tri_labels
                ).tolist(),
                "per_class": {
                    label: {
                        "precision": float(train_prec[idx]),
                        "recall": float(train_rec[idx]),
                        "f1": float(train_f1[idx]),
                    }
                    for idx, label in enumerate(tri_labels)
                },
            },
            "test": {
                "accuracy": float(accuracy_score(y_test_tri, y_test_pred_tri)),
                "balanced_accuracy": float(balanced_accuracy_score(y_test_tri, y_test_pred_tri)),
                "macro_f1": float(f1_score(y_test_tri, y_test_pred_tri, average="macro")),
                "confusion_matrix": confusion_matrix(
                    y_test_tri, y_test_pred_tri, labels=tri_labels
                ).tolist(),
                "per_class": {
                    label: {
                        "precision": float(test_prec[idx]),
                        "recall": float(test_rec[idx]),
                        "f1": float(test_f1[idx]),
                    }
                    for idx, label in enumerate(tri_labels)
                },
            },
        }

        metrics_payload = {
            "participant_col": self.participant_col,
            "train_participants": self.train_participants,
            "test_participants": self.test_participants,
            "train_rows": int(len(self.X_train)),
            "test_rows": int(len(self.X_test)),
            "train_r2": float(r2_score(self.y_train, self.y_train_pred)),
            "train_rmse": float(np.sqrt(mean_squared_error(self.y_train, self.y_train_pred))),
            "train_mae": float(mean_absolute_error(self.y_train, self.y_train_pred)),
            "test_r2": float(r2_score(self.y_test, self.y_test_pred)),
            "test_rmse": float(np.sqrt(mean_squared_error(self.y_test, self.y_test_pred))),
            "test_mae": float(mean_absolute_error(self.y_test, self.y_test_pred)),
            "mean_cv_r2": float(self.best_search_result["mean_cv_r2"]),
            "mean_cv_mae": float(self.best_search_result["mean_cv_mae"]),
            "freeze_preset": CONFIG["freeze_preset"],
            "sample_weight_mode": CONFIG["sample_weight_mode"],
            "best_params": {
                key: (float(value) if isinstance(value, float) else int(value) if isinstance(value, int) else value)
                for key, value in self.best_search_result["params"].items()
            },
            "feature_weights": {
                feature_name: float(weight)
                for feature_name, weight in zip(self.selected_feature_names, self.feature_weights)
            },
            "tri_state_mapping": tri_state_payload,
        }
        (reports_dir / "stage1_xgboost_metrics.json").write_text(
            json.dumps(metrics_payload, ensure_ascii=False, indent=2) + "\n",
            encoding="utf-8",
        )
        (reports_dir / "stage1_regression_tri_state_metrics.json").write_text(
            json.dumps(tri_state_payload, ensure_ascii=False, indent=2) + "\n",
            encoding="utf-8",
        )
        self.search_results_df.to_csv(
            reports_dir / "stage1_xgboost_feature_weight_search.csv",
            index=False,
            encoding="utf-8-sig",
        )

        prediction_rows = pd.concat(
            [
                pd.DataFrame(
                    {
                        "split": "train",
                        "participant_id": self.participants.loc[self.train_mask].values,
                        "y_true": self.y_train.values,
                        "y_pred": self.y_train_pred,
                    }
                ),
                pd.DataFrame(
                    {
                        "split": "test",
                        "participant_id": self.participants.loc[self.test_mask].values,
                        "y_true": self.y_test.values,
                        "y_pred": self.y_test_pred,
                    }
                ),
            ],
            ignore_index=True,
        )
        prediction_rows["abs_error"] = (prediction_rows["y_pred"] - prediction_rows["y_true"]).abs()
        prediction_rows["y_true_tri"] = prediction_rows["y_true"].map(map_score_to_tri_state)
        prediction_rows["y_pred_tri"] = prediction_rows["y_pred"].map(map_score_to_tri_state)
        prediction_rows.to_csv(reports_dir / "stage1_xgboost_predictions.csv", index=False, encoding="utf-8-sig")

        mean_abs_shap = np.abs(self.shap_values_obj.values).mean(axis=0)
        shap_df = pd.DataFrame({"feature_name": self.selected_feature_names, "mean_abs_shap": mean_abs_shap}).sort_values(
            "mean_abs_shap", ascending=False
        )
        shap_df.to_csv(reports_dir / "stage1_xgboost_shap_global.csv", index=False, encoding="utf-8-sig")

        self.model.save_model(models_dir / "stage1_xgboost_model_from_xai.json")
        (models_dir / "stage1_feature_order_from_xai.json").write_text(
            json.dumps(self.selected_feature_names, ensure_ascii=False, indent=2) + "\n",
            encoding="utf-8",
        )

    def plot_figure_1(self) -> None:
        print("Plotting Figure 1...")
        y_train_pred = self.y_train_pred if self.y_train_pred is not None else self.pipeline.predict(self.X_train)
        y_test_pred = self.y_test_pred if self.y_test_pred is not None else self.pipeline.predict(self.X_test)

        r2_train = r2_score(self.y_train, y_train_pred)
        rmse_train = np.sqrt(mean_squared_error(self.y_train, y_train_pred))
        r2_test = r2_score(self.y_test, y_test_pred)
        rmse_test = np.sqrt(mean_squared_error(self.y_test, y_test_pred))
        mae_train = mean_absolute_error(self.y_train, y_train_pred)
        mae_test = mean_absolute_error(self.y_test, y_test_pred)
        res_train = y_train_pred - self.y_train
        res_test = y_test_pred - self.y_test

        fig = plt.figure(figsize=(8, 10))
        gs = gridspec.GridSpec(3, 2, width_ratios=[4, 1], height_ratios=[1, 4, 1.5], wspace=0.05, hspace=0.05)

        ax_main = fig.add_subplot(gs[1, 0])
        ax_main.scatter(
            self.y_train,
            y_train_pred,
            color=CONFIG["fig1_train_color"],
            s=CONFIG["fig1_scatter_s"],
            edgecolor=CONFIG["fig1_scatter_edgecolor"],
            linewidth=CONFIG["fig1_scatter_linewidth"],
            label="Train data",
            alpha=0.8,
            zorder=2,
        )
        ax_main.scatter(
            self.y_test,
            y_test_pred,
            color=CONFIG["fig1_test_color"],
            s=CONFIG["fig1_scatter_s"],
            edgecolor=CONFIG["fig1_scatter_edgecolor"],
            linewidth=CONFIG["fig1_scatter_linewidth"],
            label="Test data",
            alpha=0.8,
            zorder=2,
        )

        xlims = ax_main.get_xlim()
        ylims = ax_main.get_ylim()
        ax_main.plot(xlims, ylims, "k--", zorder=5)
        m, b = np.polyfit(self.y_test, y_test_pred, 1)
        ax_main.plot(xlims, [m * xlims[0] + b, m * xlims[1] + b], color="black", linewidth=2, label="Fitted line", zorder=5)
        ax_main.set_xlim(xlims)
        ax_main.set_ylim(ylims)
        ax_main.text(
            0.5,
            0.96,
            "XGBoost",
            transform=ax_main.transAxes,
            ha="center",
            va="top",
            fontsize=CONFIG["title_fontsize"] + 4,
            fontweight="bold",
            zorder=10,
        )
        metrics_text = f"Train $R^2$ = {r2_train:.2f}, $RMSE$ = {rmse_train:.2f}\nTest $R^2$ = {r2_test:.2f}, $RMSE$ = {rmse_test:.2f}"
        ax_main.text(
            0.05,
            0.85,
            metrics_text,
            transform=ax_main.transAxes,
            va="top",
            ha="left",
            fontsize=CONFIG["title_fontsize"] - 2,
            color="darkred",
            bbox=dict(facecolor="white", alpha=0.8, edgecolor="none", pad=3),
            zorder=10,
        )
        ax_main.legend(loc="lower right", frameon=False, fontsize=CONFIG["label_fontsize"])
        ax_main.grid(True, linestyle="--", alpha=0.5, color="lightgray")

        ax_top = fig.add_subplot(gs[0, 0], sharex=ax_main)
        sns.histplot(self.y_train, color=CONFIG["fig1_train_color"], bins=CONFIG["fig1_hist_bins"], ax=ax_top, alpha=0.5, stat="density", element="bars", edgecolor="white", linewidth=0.3)
        sns.histplot(self.y_test, color=CONFIG["fig1_test_color"], bins=CONFIG["fig1_hist_bins"], ax=ax_top, alpha=0.5, stat="density", element="bars", edgecolor="white", linewidth=0.3)
        sns.kdeplot(self.y_train, color=CONFIG["fig1_train_color"], ax=ax_top, linewidth=CONFIG["fig1_kde_linewidth"], zorder=10, cut=0)
        sns.kdeplot(self.y_test, color=CONFIG["fig1_test_color"], ax=ax_top, linewidth=CONFIG["fig1_kde_linewidth"], zorder=10, cut=0)
        ax_top.axis("off")

        ax_right = fig.add_subplot(gs[1, 1], sharey=ax_main)
        sns.histplot(y=y_train_pred, color=CONFIG["fig1_train_color"], bins=CONFIG["fig1_hist_bins"], ax=ax_right, alpha=0.5, stat="density", element="bars", edgecolor="white", linewidth=0.3)
        sns.histplot(y=y_test_pred, color=CONFIG["fig1_test_color"], bins=CONFIG["fig1_hist_bins"], ax=ax_right, alpha=0.5, stat="density", element="bars", edgecolor="white", linewidth=0.3)
        sns.kdeplot(y=y_train_pred, color=CONFIG["fig1_train_color"], ax=ax_right, linewidth=CONFIG["fig1_kde_linewidth"], zorder=10, cut=0)
        sns.kdeplot(y=y_test_pred, color=CONFIG["fig1_test_color"], ax=ax_right, linewidth=CONFIG["fig1_kde_linewidth"], zorder=10, cut=0)
        ax_right.axis("off")

        ax_res = fig.add_subplot(gs[2, 0], sharex=ax_main)
        ax_res.scatter(self.y_train, res_train, color=CONFIG["fig1_train_color"], s=CONFIG["fig1_scatter_s"], edgecolor=CONFIG["fig1_scatter_edgecolor"], linewidth=CONFIG["fig1_scatter_linewidth"], alpha=0.8)
        ax_res.scatter(self.y_test, res_test, color=CONFIG["fig1_test_color"], s=CONFIG["fig1_scatter_s"], edgecolor=CONFIG["fig1_scatter_edgecolor"], linewidth=CONFIG["fig1_scatter_linewidth"], alpha=0.8)
        ax_res.plot(xlims, [0, 0], color="black", linewidth=1.5, zorder=5)
        ax_res.grid(True, linestyle="--", alpha=0.5, color="lightgray")
        res_text = f"MAE (Train) = {mae_train:.3f}\nMAE (Test) = {mae_test:.3f}"
        ax_res.text(
            0.95,
            0.95,
            res_text,
            transform=ax_res.transAxes,
            fontsize=CONFIG["label_fontsize"],
            verticalalignment="top",
            horizontalalignment="right",
            bbox=dict(facecolor="white", alpha=0.8, edgecolor="none", pad=3),
            zorder=6,
        )
        save_figure(fig, "Fig1_Prediction_Residuals")

    def plot_figure_2(self) -> None:
        print("Plotting Figure 2...")
        fig, ax1 = plt.subplots(figsize=(10, 8))
        mean_abs_shap = np.abs(self.shap_values_obj.values).mean(axis=0)
        sort_inds = np.argsort(mean_abs_shap)
        sorted_features = [self.feature_names[i] for i in sort_inds]
        sorted_mean_shap = mean_abs_shap[sort_inds]
        total_shap_sum = np.sum(mean_abs_shap)
        shap_vals = self.shap_values_obj.values[:, sort_inds]
        feat_vals = self.X_train_processed.values[:, sort_inds]
        y_pos = np.arange(len(sorted_features))

        ax2 = ax1.twiny()
        ax2.barh(y_pos, sorted_mean_shap, color=CONFIG["fig2_bar_color"], align="center", alpha=0.8, height=0.6, zorder=2)

        cmap = CONFIG["shap_cmap"]
        for i in range(len(sorted_features)):
            row_shap = shap_vals[:, i]
            row_feat = feat_vals[:, i]
            feat_min, feat_max = np.min(row_feat), np.max(row_feat)
            row_feat_norm = (row_feat - feat_min) / (feat_max - feat_min) if feat_max > feat_min else np.zeros_like(row_feat)
            jitter = np.random.normal(0, 0.1, size=len(row_shap))
            ax1.scatter(
                row_shap,
                np.repeat(i, len(row_shap)) + jitter,
                c=row_feat_norm,
                cmap=cmap,
                s=CONFIG["fig2_scatter_s"],
                alpha=0.8,
                edgecolors="none",
                zorder=4,
            )

        max_mean_val = np.max(sorted_mean_shap)
        ax2.set_xlim(0, max_mean_val * 1.2)
        for i, v in enumerate(sorted_mean_shap):
            pct = (v / total_shap_sum) * 100
            offset = max_mean_val * 0.01
            ax1.text(
                v + offset,
                i,
                f"{pct:.1f}%",
                va="center",
                ha="left",
                fontsize=CONFIG["label_fontsize"],
                transform=ax2.transData,
                zorder=10,
                bbox=dict(facecolor="white", alpha=0.8, edgecolor="none", pad=1),
            )

        ax1.set_zorder(ax2.get_zorder() + 1)
        ax1.patch.set_visible(False)
        ax1.set_yticks(y_pos)
        ax1.set_yticklabels(sorted_features, fontsize=CONFIG["tick_fontsize"])
        ax1.set_xlabel("SHAP value (impact on model output)", fontsize=CONFIG["label_fontsize"])
        ax2.set_xlabel("Mean Absolute SHAP Value", fontsize=CONFIG["label_fontsize"])
        ax1.grid(True, axis="x", linestyle="--", alpha=0.4)

        divider = make_axes_locatable(ax1)
        cax = divider.append_axes("right", size="3%", pad=0.1)
        sm_map = plt.cm.ScalarMappable(cmap=cmap, norm=plt.Normalize(vmin=0, vmax=1))
        sm_map.set_array([])
        cbar = fig.colorbar(sm_map, cax=cax)
        cbar.set_ticks([0, 1])
        cbar.set_ticklabels(["Low", "High"])
        cbar.set_label("Feature value", rotation=270, labelpad=15, fontsize=CONFIG["label_fontsize"])
        save_figure(fig, "Fig2_Global_Contribution")

    def run_all(self) -> None:
        self.prepare_data()
        self.train_xgboost(self.X_train, self.y_train)
        self.calculate_shap()
        self.save_core_outputs()
        self.plot_figure_1()
        self.plot_figure_2()
        print(f"Stage 1 XGBoost + XAI run finished. Outputs saved to: {CONFIG['run_dir']}")


def main() -> None:
    parser = argparse.ArgumentParser(description="Run the participant-split Stage 1 XGBoost + plotting analyzer.")
    parser.add_argument("--data-file", default=CONFIG["data_file"], help="Input Excel file.")
    parser.add_argument("--run-dir", default=CONFIG["run_dir"], help="Run output root directory.")
    parser.add_argument(
        "--freeze-preset",
        default=None,
        choices=sorted(FROZEN_XGB_PRESETS.keys()),
        help="Freeze the XGBoost core parameters to a named preset while still searching feature weights.",
    )
    parser.add_argument(
        "--sample-weight-mode",
        default=CONFIG["sample_weight_mode"],
        choices=SAMPLE_WEIGHT_MODES,
        help=(
            "Optional continuous-regression sample weighting. "
            "Use low_smooth_3x to emphasize low fatigue scores without changing labels or thresholds."
        ),
    )
    args = parser.parse_args()

    run_dir = Path(args.run_dir)
    CONFIG["data_file"] = args.data_file
    CONFIG["run_dir"] = str(run_dir)
    CONFIG["output_dir"] = str(run_dir / "figures")
    CONFIG["reports_dir"] = str(run_dir / "reports")
    CONFIG["models_dir"] = str(run_dir / "models")
    CONFIG["freeze_preset"] = args.freeze_preset
    CONFIG["sample_weight_mode"] = args.sample_weight_mode

    analyzer = XGBoostXAIAnalyzer()
    analyzer.run_all()
    print("Program finished.")


if __name__ == "__main__":
    main()

