"""Local one-to-one verification. Do not log photos or embeddings."""
import io
from functools import lru_cache
from pathlib import Path
from threading import Lock

import cv2
import numpy as np
from cryptography.fernet import Fernet, InvalidToken
from fastapi import HTTPException
from PIL import Image, ImageOps

from app.config import settings

BASE = Path(__file__).resolve().parents[1] / "models"
VERSION = "sface-2021dec"
LOCK = Lock()


@lru_cache(maxsize=1)
def models():
    return (
        cv2.FaceDetectorYN.create(str(BASE / "face_detection_yunet_2023mar.onnx"), "", (640, 480), 0.85),
        cv2.FaceRecognizerSF.create(str(BASE / "face_recognition_sface_2021dec.onnx"), ""),
    )


def unit(vector):
    norm = np.linalg.norm(vector)
    if not np.isfinite(norm) or norm < 1e-6:
        raise HTTPException(422, "Unclear face. Retake the photo.")
    return vector / norm


def embedding(data):
    try:
        with Image.open(io.BytesIO(data), formats=["JPEG", "PNG"]) as photo:
            if photo.width * photo.height > 8000000 or min(photo.size) < 120:
                raise HTTPException(422, "Use a clear camera photo up to 8 megapixels.")
            photo.thumbnail((960, 960))
            frame = cv2.cvtColor(np.asarray(ImageOps.exif_transpose(photo).convert("RGB")), cv2.COLOR_RGB2BGR)
    except (OSError, ValueError, Image.DecompressionBombError):
        raise HTTPException(422, "Invalid photo. Use JPEG or PNG.")
    try:
        with LOCK:
            detector, recognizer = models()
            detector.setInputSize((frame.shape[1], frame.shape[0]))
            _, faces = detector.detect(frame)
            if faces is None or len(faces) != 1:
                raise HTTPException(422, "Show exactly one face in good lighting.")
            if min(faces[0][2:4]) < 80:
                raise HTTPException(422, "Move closer to the camera.")
            aligned = recognizer.alignCrop(frame, faces[0])
            return unit(recognizer.feature(aligned).flatten())
    except cv2.error:
        raise HTTPException(503, "Face engine unavailable. Contact the administrator.")


def cipher():
    try:
        return Fernet(settings.FACE_TEMPLATE_KEY)
    except (TypeError, ValueError, UnicodeError):
        raise HTTPException(503, "Configure FACE_TEMPLATE_KEY before enrollment.")


def enroll(employee_id, photos):
    key = cipher()
    vectors = np.stack([embedding(photo) for photo in photos])
    if np.min(vectors @ vectors.T) < settings.FACE_THRESHOLD:
        raise HTTPException(422, "Photos do not match. Retake all three with the same person.")
    template = unit(vectors.mean(axis=0)).astype("<f4")
    return key.encrypt(employee_id.encode() + template.tobytes()).decode()


def verify(employee_id, token, photo):
    try:
        payload = cipher().decrypt(token.encode())
    except InvalidToken:
        raise HTTPException(503, "Face template unavailable. Contact HR.")
    if payload[:-512] != employee_id.encode():
        raise HTTPException(503, "Face template does not belong to this account.")
    return float(embedding(photo) @ np.frombuffer(payload[-512:], dtype="<f4"))
