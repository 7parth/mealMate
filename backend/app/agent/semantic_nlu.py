"""Offline multilingual semantic intent matcher using FastEmbed ONNX (no API keys)."""

from __future__ import annotations

import logging
import math
import os
from typing import Optional

logger = logging.getLogger(__name__)

MODEL_NAME = "sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2"

# Multilingual intent templates covering English, Hindi, Marathi, Hinglish, and Marathlish
INTENT_TEMPLATES: dict[str, list[str]] = {
    "search": [
        "I want to eat something",
        "show me food options",
        "मुझे कुछ खाना है विकल्प दिखाओ",
        "मला काहीतरी खायचे आहे पर्याय दाखवा",
        "mujhe khana mangwana hai options dikhao",
    ],
    "read_cart": [
        "what is in my cart",
        "show my cart total",
        "मेरे कार्ट में क्या है",
        "माझ्या कार्टमध्ये काय आहे",
        "mere cart me kya hai batao",
    ],
    "confirm_order": [
        "confirm my order and checkout",
        "place the order now",
        "ऑर्डर कन्फर्म करो और चेकआउट करें",
        "माझी ऑर्डर कन्फर्म करा",
        "order confirm karo bhai checkout",
    ],
    "undo": [
        "undo the last change",
        "go back one step",
        "पिछला बदलाव वापस लो",
        "मागील बदल परत घ्या",
        "pichla wala hatao undo karo",
    ],
    "cancel": [
        "cancel everything and stop",
        "never mind cancel my order",
        "सब रद्द करो अभी नहीं चाहिए",
        "सगळं रद्द करा आता नको",
        "sab cancel karo abhi nahi chahiye",
    ],
    "greeting": [
        "hello good morning",
        "hi there how are you",
        "नमस्ते कैसे हो",
        "नमस्कार कसे आहात",
        "hello bhai kya haal hai",
    ],
    "order_status": [
        "where is my order",
        "track my delivery status",
        "मेरा ऑर्डर कहाँ पहुंचा है",
        "माझी ऑर्डर कुठे आली आहे",
        "mera order kaha tak aaya",
    ],
    "vague_query": [
        "suggest something light to eat",
        "what is good for breakfast or snacks",
        "कुछ हल्का खाने का सुझाव दो",
        "काहीतरी हलकं खाण्यासाठी सुचवा",
        "kuch halka ya tasty suggest karo",
    ],
    "add_more": [
        "add one more of that",
        "increase the quantity",
        "एक और जोड़ो मात्रा बढ़ाओ",
        "आणखी एक वाढवा",
        "ek aur add karo quantity badhao",
    ],
    "remove_one": [
        "remove one from cart",
        "reduce the quantity by one",
        "कार्ट से एक कम करो",
        "कार्टमधून एक कमी करा",
        "ek kam karo cart se",
    ],
}


def _cosine_similarity(a: list[float], b: list[float]) -> float:
    dot = sum(x * y for x, y in zip(a, b))
    na = math.sqrt(sum(x * x for x in a))
    nb = math.sqrt(sum(y * y for y in b))
    if na == 0.0 or nb == 0.0:
        return 0.0
    return dot / (na * nb)


class SemanticIntentMatcher:
    """Lazy-loaded FastEmbed ONNX matcher for offline multilingual intent fallback."""

    def __init__(self) -> None:
        self._model = None
        self._load_failed = False
        self._phrases: list[str] = []
        self._labels: list[str] = []
        self._embeddings: list[list[float]] = []

    def _ensure_loaded(self) -> bool:
        if self._model is not None:
            return True
        if self._load_failed:
            return False
        if os.getenv("DISABLE_EMBEDDINGS", "0") == "1" or os.getenv("DISABLE_ROUTER_WARMUP", "0") == "1":
            self._load_failed = True
            return False
        try:
            from fastembed import TextEmbedding

            self._model = TextEmbedding(model_name=MODEL_NAME)
            for intent_name, phrases in INTENT_TEMPLATES.items():
                for p in phrases:
                    self._phrases.append(p)
                    self._labels.append(intent_name)
            self._embeddings = [list(vec) for vec in self._model.embed(self._phrases)]
            return True
        except Exception as exc:
            logger.warning("FastEmbed offline model unavailable: %s", exc)
            self._load_failed = True
            return False

    def predict(self, text: str, threshold: float = 0.54) -> Optional[tuple[str, float]]:
        """Return (intent, score) if cosine similarity meets threshold, else None."""
        cleaned = (text or "").strip()
        if len(cleaned) < 3:
            return None
        if not self._ensure_loaded():
            return None
        try:
            q_vec = list(next(self._model.embed([cleaned])))
        except Exception as exc:
            logger.warning("FastEmbed inference failed: %s", exc)
            return None

        best_idx = -1
        best_score = -1.0
        for idx, ref_vec in enumerate(self._embeddings):
            score = _cosine_similarity(q_vec, ref_vec)
            if score > best_score:
                best_score = score
                best_idx = idx

        if best_idx >= 0 and best_score >= threshold:
            return self._labels[best_idx], float(best_score)
        return None


_matcher = SemanticIntentMatcher()


def predict_semantic_intent(text: str, threshold: float = 0.54) -> Optional[tuple[str, float]]:
    """Predict intent using cached multilingual FastEmbed ONNX embeddings."""
    return _matcher.predict(text, threshold=threshold)
