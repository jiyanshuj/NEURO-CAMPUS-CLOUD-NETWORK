"""Zero-CMake face detection and recognition engine powered by OpenCV YuNet + SFace."""

import hashlib
import io
import os
import threading
import urllib.request
from pathlib import Path
from typing import List, Optional, Tuple

import cv2
import numpy as np
from PIL import Image, ImageOps

Image.MAX_IMAGE_PIXELS = 25_000_000  # Mitigate image decompression bombs

ENGINE_NAME = "opencv_sface"
MODEL_CACHE_DIR = Path(__file__).resolve().parent / "models_cache"

YUNET_FILENAME = "face_detection_yunet_2023mar.onnx"
SFACE_FILENAME = "face_recognition_sface_2021dec.onnx"

_MODEL_SHA256 = {
    YUNET_FILENAME: "8f2383e4dd3cfbb4553ea8718107fc0423210dc964f9f4280604804ed2552fa4",
    SFACE_FILENAME: "0ba9fbfa01b5270c96627c4ef784da859931e02f04419c829e83484087c34e79",
}

YUNET_URL = (
    "https://github.com/opencv/opencv_zoo/raw/main/models/"
    "face_detection_yunet/face_detection_yunet_2023mar.onnx"
)
SFACE_URL = (
    "https://github.com/opencv/opencv_zoo/raw/main/models/"
    "face_recognition_sface/face_recognition_sface_2021dec.onnx"
)

_LOCK = threading.Lock()
_DETECTOR = None
_RECOGNIZER = None


def _file_sha256(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        while True:
            chunk = f.read(65536)
            if not chunk:
                break
            h.update(chunk)
    return h.hexdigest()


def _ensure_model_file(filename: str, url: str) -> str:
    MODEL_CACHE_DIR.mkdir(parents=True, exist_ok=True)
    target = MODEL_CACHE_DIR / filename
    expected_hash = _MODEL_SHA256.get(filename)

    if target.exists() and target.stat().st_size > 10_000:
        if not expected_hash or _file_sha256(target) == expected_hash:
            return str(target)

    tmp_path = MODEL_CACHE_DIR / f"{filename}.tmp"
    req = urllib.request.Request(url, headers={"User-Agent": "NeuroCampus-Backend/2.0"})
    with urllib.request.urlopen(req, timeout=60) as resp, open(tmp_path, "wb") as out:
        while True:
            chunk = resp.read(65536)
            if not chunk:
                break
            out.write(chunk)
    if expected_hash and _file_sha256(tmp_path) != expected_hash:
        tmp_path.unlink(missing_ok=True)
        raise RuntimeError(f"Checksum mismatch for model file: {filename}")
    os.replace(tmp_path, target)
    return str(target)


def _get_models():
    global _DETECTOR, _RECOGNIZER
    if _DETECTOR is None or _RECOGNIZER is None:
        yunet_path = _ensure_model_file(YUNET_FILENAME, YUNET_URL)
        sface_path = _ensure_model_file(SFACE_FILENAME, SFACE_URL)
        _DETECTOR = cv2.FaceDetectorYN.create(
            yunet_path,
            "",
            (320, 320),
            score_threshold=0.65,
            nms_threshold=0.3,
            top_k=5000,
        )
        _RECOGNIZER = cv2.FaceRecognizerSF.create(sface_path, "")
    return _DETECTOR, _RECOGNIZER


def check_engine_ready() -> bool:
    """Ensure OpenCV YuNet and SFace models load cleanly without CMake/dlib."""
    with _LOCK:
        detector, recognizer = _get_models()
        return detector is not None and recognizer is not None


def bytes_to_bgr(image_data: bytes) -> Optional[np.ndarray]:
    """Decode JPEG/PNG/WEBP bytes into an upright OpenCV BGR image."""
    try:
        pil_image = Image.open(io.BytesIO(image_data))
        pil_image = ImageOps.exif_transpose(pil_image)
        if pil_image.mode != "RGB":
            pil_image = pil_image.convert("RGB")
        rgb = np.array(pil_image)
        return cv2.cvtColor(rgb, cv2.COLOR_RGB2BGR)
    except Exception as exc:
        print(f"[FACE ENGINE] Error decoding image: {type(exc).__name__}")
        return None


def _resize_for_detection(bgr: np.ndarray, max_side: int = 1024) -> Tuple[np.ndarray, float]:
    h, w = bgr.shape[:2]
    longest = max(h, w)
    if longest <= max_side:
        return bgr, 1.0
    scale = max_side / float(longest)
    resized = cv2.resize(bgr, (int(w * scale), int(h * scale)), interpolation=cv2.INTER_AREA)
    return resized, scale


def extract_faces_and_embeddings(
    bgr_image: np.ndarray,
) -> List[Tuple[np.ndarray, Tuple[int, int, int, int]]]:
    """
    Detect faces and extract 128-D L2-normalized SFace embeddings.

    Returns list of (embedding_128d, (top, right, bottom, left)).
    """
    if bgr_image is None or bgr_image.size == 0:
        return []

    det_img, scale = _resize_for_detection(bgr_image)
    h, w = det_img.shape[:2]

    with _LOCK:
        detector, recognizer = _get_models()
        detector.setInputSize((w, h))
        _, faces = detector.detect(det_img)

        if faces is None or len(faces) == 0:
            return []

        results: List[Tuple[np.ndarray, Tuple[int, int, int, int]]] = []
        inv_scale = 1.0 / scale
        for face in faces:
            aligned = recognizer.alignCrop(det_img, face)
            feat = recognizer.feature(aligned).flatten().astype(np.float32)
            norm = float(np.linalg.norm(feat))
            if norm > 0:
                feat = feat / norm

            x, y, fw, fh = face[:4]
            left = max(0, int(round(x * inv_scale)))
            top = max(0, int(round(y * inv_scale)))
            right = max(left + 1, int(round((x + fw) * inv_scale)))
            bottom = max(top + 1, int(round((y + fh) * inv_scale)))
            results.append((feat, (top, right, bottom, left)))

        return results


def extract_primary_embedding_from_bytes(image_data: bytes) -> Optional[np.ndarray]:
    """Extract the dominant (largest) face 128-D embedding from raw image bytes."""
    bgr = bytes_to_bgr(image_data)
    if bgr is None:
        return None
    faces = extract_faces_and_embeddings(bgr)
    if not faces:
        return None
    # Pick largest bounding box
    best = max(faces, key=lambda item: (item[1][2] - item[1][0]) * (item[1][1] - item[1][3]))
    return best[0]


def cosine_similarity(a: np.ndarray, b: np.ndarray) -> float:
    a_flat = np.asarray(a, dtype=np.float32).flatten()
    b_flat = np.asarray(b, dtype=np.float32).flatten()
    denom = float(np.linalg.norm(a_flat) * np.linalg.norm(b_flat))
    if denom == 0.0:
        return 0.0
    return float(np.dot(a_flat, b_flat) / denom)


def match_embedding(
    known_encodings: List[np.ndarray],
    test_encoding: np.ndarray,
    tolerance: float = 0.5,
) -> Tuple[int, bool, float, float]:
    """
    Match test_encoding against known_encodings using SFace cosine similarity.

    Returns (best_index, is_match, best_distance, confidence).
    """
    if not known_encodings or test_encoding is None:
        return -1, False, 1.0, 0.0

    tolerance = max(0.0, min(1.0, float(tolerance)))
    # Map tolerance (0.5 default -> min_cos 0.38, 0.6 -> min_cos 0.33) to SFace cosine threshold
    min_cosine = max(0.28, 0.63 - 0.5 * tolerance)

    similarities = np.array(
        [cosine_similarity(enc, test_encoding) for enc in known_encodings],
        dtype=np.float32,
    )
    best_index = int(np.argmax(similarities))
    best_similarity = float(similarities[best_index])
    best_distance = max(0.0, 1.0 - best_similarity)
    confidence = max(0.0, min(1.0, best_similarity))
    is_match = best_similarity >= min_cosine
    return best_index, is_match, best_distance, confidence
