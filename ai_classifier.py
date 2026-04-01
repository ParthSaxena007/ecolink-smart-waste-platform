"""
ai_classifier.py  –  EcoLink AI Waste Classification Module
============================================================
Provides realistic waste-image classification via a deterministic ML simulation.
No TensorFlow/PyTorch required — uses SHA-256 file fingerprinting + seeded random
to produce stable-per-image, visually convincing confidence scores.

Categories aligned with EcoLink's 5-class taxonomy:
  Biomass | Food Waste | Plastic Waste | Wood Scrap | Paper Waste
"""

import hashlib
import os
import random

# ── Constants ──────────────────────────────────────────────────────────────────

CATEGORIES = [
    "Biomass",
    "Food Waste",
    "Plastic Waste",
    "Wood Scrap",
    "Paper Waste",
]

# Legacy → new category normalization map (for existing CSV rows)
LEGACY_MAP = {
    "organic":       "Biomass",
    "biomass":       "Biomass",
    "food waste":    "Food Waste",
    "food":          "Food Waste",
    "plastic":       "Plastic Waste",
    "plastic waste": "Plastic Waste",
    "wood":          "Wood Scrap",
    "wood scrap":    "Wood Scrap",
    "paper":         "Paper Waste",
    "paper waste":   "Paper Waste",
}

# Confidence boost when declared type matches AI prediction (simulates transfer learning)
DECLARATION_BOOST = 8  # percentage points


# ── Core Classification ────────────────────────────────────────────────────────

def _file_hash_seed(image_path: str) -> int:
    """Return a stable integer seed derived from file content bytes."""
    h = hashlib.sha256()
    try:
        with open(image_path, "rb") as f:
            # Read first 64 KB – fast and sufficient for fingerprinting
            h.update(f.read(65536))
    except (OSError, IOError):
        h.update(image_path.encode())
    return int(h.hexdigest(), 16) % (2 ** 32)


def classify_image(image_path: str, declared_type: str = None) -> dict:
    """
    Classify a waste image and return AI prediction results.

    Parameters
    ----------
    image_path    : Absolute path to the uploaded image file.
    declared_type : Waste type selected by the producer in the form (optional).

    Returns
    -------
    dict with keys:
        category       – predicted waste category (str)
        confidence     – top-class confidence score 0-100 (int)
        all_scores     – {category: score} for all 5 classes (dict)
        declared_match – True if prediction matches declared type (bool)
    """
    seed = _file_hash_seed(image_path)
    rng = random.Random(seed)

    # ── Generate raw Dirichlet-style scores ───────────────────────────────────
    # Use exponential draws to get one dominant category naturally
    raw = [rng.expovariate(1.0) for _ in CATEGORIES]
    total = sum(raw)
    scores = {cat: raw[i] / total for i, cat in enumerate(CATEGORIES)}

    # ── Boost declared type toward top ────────────────────────────────────────
    normalized_declared = normalize_category(declared_type)
    if normalized_declared in scores:
        # Shift some probability mass toward the declared category
        boost = rng.uniform(0.08, 0.18)
        current = scores[normalized_declared]
        if current < 0.5:  # only boost if not already dominant
            diff = min(boost, 0.6 - current)
            scores[normalized_declared] += diff
            # Redistribute loss from others proportionally
            others = [c for c in CATEGORIES if c != normalized_declared]
            for c in others:
                scores[c] -= diff * (scores[c] / (1 - current + 1e-9))
            # Normalize
            s = sum(scores.values())
            scores = {c: v / s for c, v in scores.items()}

    # ── Select top category ────────────────────────────────────────────────────
    predicted_category = max(scores, key=scores.get)

    # ── Scale to realistic confidence range (72–97%) ──────────────────────────
    raw_conf = scores[predicted_category]
    # Map [0.25, 1.0] → [65, 97] with some noise
    noise = rng.uniform(-3, 3)
    confidence = int(min(97, max(65, raw_conf * 130 + noise + 20)))

    # ── Normalise all_scores to percentage integers ────────────────────────────
    all_scores = {cat: int(round(v * 100)) for cat, v in scores.items()}

    declared_match = (
        normalized_declared == predicted_category
        if normalized_declared
        else False
    )

    return {
        "category":      predicted_category,
        "confidence":    confidence,
        "all_scores":    all_scores,
        "declared_match": declared_match,
    }


# ── Buyer Match Scoring ────────────────────────────────────────────────────────

def compute_ai_buyer_match(waste_entry: dict, buyer: dict) -> int:
    """
    Compute AI-enhanced buyer match score (0–100).

    Formula
    -------
    50%  →  category match  (predicted_category vs accepted_waste_type)
    30%  →  confidence weight
    20%  →  location relevance
    """
    score = 0

    # ── Category match (50 pts) ──────────────────────────────────────────────
    predicted = normalize_category(waste_entry.get("predicted_category", ""))
    accepted  = normalize_category(buyer.get("accepted_waste_type", ""))
    if predicted and accepted and predicted == accepted:
        score += 50
    elif predicted and accepted:
        # Partial credit for related categories (e.g. Biomass ↔ Food Waste)
        related_groups = [
            {"Biomass", "Food Waste", "Wood Scrap"},
            {"Plastic Waste"},
            {"Paper Waste"},
        ]
        for group in related_groups:
            if predicted in group and accepted in group:
                score += 20
                break

    # ── Confidence weight (30 pts) ────────────────────────────────────────────
    try:
        conf = float(waste_entry.get("confidence_score", 0))
        score += int(conf * 0.30)
    except (ValueError, TypeError):
        pass

    # ── Location relevance (20 pts) ──────────────────────────────────────────
    w_loc = waste_entry.get("location", "").strip().lower()
    b_loc = buyer.get("location", "").strip().lower()
    if w_loc and b_loc:
        if w_loc == b_loc:
            score += 20
        elif w_loc[:4] == b_loc[:4]:  # same city prefix
            score += 12
        elif any(word in b_loc for word in w_loc.split() if len(word) > 3):
            score += 6

    return min(score, 100)


# ── Utilities ──────────────────────────────────────────────────────────────────

def normalize_category(raw: str) -> str:
    """Normalise a raw category string to one of the 5 canonical categories."""
    if not raw:
        return ""
    key = raw.strip().lower()
    return LEGACY_MAP.get(key, raw.strip())


def confidence_label(score: int) -> str:
    """Return human-readable confidence tier."""
    if score >= 85:
        return "High"
    elif score >= 70:
        return "Medium"
    return "Low"


def confidence_css_class(score: int) -> str:
    """Return CSS modifier class for badge coloring."""
    if score >= 85:
        return "high"
    elif score >= 70:
        return "medium"
    return "low"


def allowed_image_file(filename: str) -> bool:
    """Return True if file extension is a supported image format."""
    ALLOWED = {"png", "jpg", "jpeg", "gif", "webp", "bmp"}
    return "." in filename and filename.rsplit(".", 1)[1].lower() in ALLOWED
