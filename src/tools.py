"""Actual, case-scoped tools; never load evaluator labels into this module."""
from __future__ import annotations

import json
from pathlib import Path

import joblib
import pandas as pd
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity

from .detector import FEATURES, NUM


class EvidenceTools:
    def __init__(self, cases_path: Path, model_path: Path, knowledge_path: Path):
        self.cases = pd.read_csv(cases_path).set_index("case_id", verify_integrity=True)
        bundle = joblib.load(model_path)
        self.model = bundle["pipeline"]
        self.reference = bundle["reference"]
        self.knowledge = json.loads(knowledge_path.read_text())
        self.vectorizer = TfidfVectorizer(stop_words="english", ngram_range=(1, 2))
        self.knowledge_matrix = self.vectorizer.fit_transform([
            f'{p["title"]} {p["keywords"]} {p["text"]}' for p in self.knowledge
        ])

    def _row(self, case_id: str) -> pd.Series:
        if case_id not in self.cases.index:
            raise ValueError(f"Unknown blind case ID: {case_id}")
        return self.cases.loc[case_id]

    def inspect_traffic(self, case_id: str, features: list[str] | None = None):
        row = self._row(case_id)
        chosen = features or ["proto", "service", "conn_state", "duration", "src_bytes",
                              "dst_bytes", "src_pkts", "dst_pkts", "dst_port",
                              "http_status_error"]
        if not chosen or any(k not in FEATURES for k in chosen):
            raise ValueError("Invalid features. Omit the optional features argument for defaults, or choose exactly from: " + ", ".join(FEATURES))
        observations = {}
        for key in chosen:
            value, ref = row[key], self.reference[key]
            if key in NUM:
                value = float(value)
                observations[key] = {"value": value, "benign_train_median": ref,
                                     "difference": round(value - ref, 6)}
            else:
                observations[key] = {"value": str(value), "benign_train_mode": ref,
                                     "matches_mode": str(value) == ref}
        return {"record_ids": [str(row["uid"])], "case_id": case_id,
                "observations": observations,
                "scope": "One connection record; no capture timestamp or neighbouring flow context in this case view. Benign references are training-only."}

    def run_intrusion_detector(self, case_id: str):
        row = self._row(case_id)
        proba = self.model.predict_proba(pd.DataFrame([row[FEATURES]]))[0]
        return {"case_id": case_id, "model_id": "netslab-rf96-depth18-seed73",
                "predicted_class": str(self.model.classes_[proba.argmax()]),
                "class_scores": {str(k): round(float(v), 6) for k, v in zip(self.model.classes_, proba)},
                "score_note": "Random Forest vote/probability output, not calibrated incident certainty."}

    def explain_prediction(self, case_id: str, target_class: str | None = None, top_k: int = 6):
        row = self._row(case_id)
        base = pd.DataFrame([row[FEATURES]])
        baseline_scores = self.model.predict_proba(base)[0]
        target = target_class or str(self.model.classes_[baseline_scores.argmax()])
        if target not in self.model.classes_:
            raise ValueError(f"Unknown class: {target}")
        if not 1 <= top_k <= len(FEATURES):
            raise ValueError("top_k outside available feature count")
        class_idx = list(self.model.classes_).index(target)
        counterfactuals = pd.concat([base] * len(FEATURES), ignore_index=True)
        for i, feature in enumerate(FEATURES):
            counterfactuals.loc[i, feature] = self.reference[feature]
        altered = self.model.predict_proba(counterfactuals)[:, class_idx]
        contributions = [{"feature": feature, "observed_value": str(row[feature]),
                          "benign_reference_value": self.reference[feature],
                          "delta_class_score": round(float(baseline_scores[class_idx] - altered[i]), 6)}
                         for i, feature in enumerate(FEATURES)]
        contributions.sort(key=lambda x: abs(x["delta_class_score"]), reverse=True)
        return {"case_id": case_id, "target_class": target, "output_scale": "class score probability points",
                "base_class_score": round(float(baseline_scores[class_idx]), 6),
                "method": "Replace one feature at a time with its training-benign median/mode; original class score minus replacement score. Non-additive, potentially off-manifold, model-behaviour diagnostic rather than cause.",
                "contributions": contributions[:top_k]}

    def retrieve_security_knowledge(self, query: str, top_k: int = 2):
        if not query.strip() or not 1 <= top_k <= 4:
            raise ValueError("A nonempty query and top_k between 1 and 4 are required")
        similarity = cosine_similarity(self.vectorizer.transform([query]), self.knowledge_matrix)[0]
        indices = [i for i in similarity.argsort()[::-1] if similarity[i] > 0][:top_k]
        return {"query": query, "retrieval_method": "Local TF-IDF cosine similarity on curated source summaries",
                "passages": [{**self.knowledge[int(i)], "retrieval_score": round(float(similarity[i]), 5)}
                             for i in indices]}


TOOL_SCHEMAS = [
    {"type": "function", "function": {"name": "inspect_traffic", "description": "Read this case's actual connection record and compare chosen observed features to train-benign reference. Call again with other features if needed.",
      "parameters": {"type": "object", "properties": {"case_id": {"type": "string"}, "features": {"type": "array", "items": {"type": "string", "enum": FEATURES}}}, "required": ["case_id"]}}},
    {"type": "function", "function": {"name": "run_intrusion_detector", "description": "Execute the trained six-class Random Forest on this blind case and return class scores.",
      "parameters": {"type": "object", "properties": {"case_id": {"type": "string"}}, "required": ["case_id"]}}},
    {"type": "function", "function": {"name": "explain_prediction", "description": "Locally perturb each feature to training-benign reference and measure change in chosen class score. Positive delta supports class relative to that replacement; nonadditive.",
      "parameters": {"type": "object", "properties": {"case_id": {"type": "string"}, "target_class": {"type": "string"}, "top_k": {"type": "integer", "minimum": 1, "maximum": 19}}, "required": ["case_id"]}}},
    {"type": "function", "function": {"name": "retrieve_security_knowledge", "description": "Search local MITRE ATT&CK/OWASP source notes; return passage IDs, titles, URLs and text. A mechanism description cannot prove the case label.",
      "parameters": {"type": "object", "properties": {"query": {"type": "string"}, "top_k": {"type": "integer", "minimum": 1, "maximum": 4}}, "required": ["query"]}}},
]
