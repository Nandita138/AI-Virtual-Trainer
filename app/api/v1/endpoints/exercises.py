import math
import os
import uuid
from pathlib import Path
from typing import List, Optional, Tuple

import cv2
import mediapipe as mp
from fastapi import APIRouter, File, Form, HTTPException, UploadFile

from app.schemas.exercise import ExerciseRequest, ExerciseResponse

router = APIRouter()

UPLOAD_DIR = Path(__file__).resolve().parents[3] / "app" / "uploads"
UPLOAD_DIR.mkdir(parents=True, exist_ok=True)

SUPPORTED_EXERCISES = {"squat", "pushup", "pullup"}

pose_detector = mp.solutions.pose.Pose(
    static_image_mode=False,
    model_complexity=1,
    min_detection_confidence=0.5,
    min_tracking_confidence=0.5,
)


def _angle(a, b, c) -> float:
    ax, ay = a
    bx, by = b
    cx, cy = c

    ba_x = ax - bx
    ba_y = ay - by
    bc_x = cx - bx
    bc_y = cy - by

    cosang = (ba_x * bc_x + ba_y * bc_y) / (
        math.hypot(ba_x, ba_y) * math.hypot(bc_x, bc_y) + 1e-12
    )
    cosang = max(-1.0, min(1.0, cosang))
    return math.degrees(math.acos(cosang))


async def _save_upload(upload: UploadFile) -> str:
    suffix = Path(upload.filename or "video.mp4").suffix or ".mp4"
    destination = UPLOAD_DIR / f"{uuid.uuid4().hex}{suffix}"
    with destination.open("wb") as handle:
        handle.write(await upload.read())
    return str(destination)


def _delete_file(file_path: Optional[str]) -> None:
    try:
        if file_path and os.path.exists(file_path):
            os.remove(file_path)
    except OSError:
        pass


def _get_landmarks(frame) -> Optional[list]:
    rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
    results = pose_detector.process(rgb)
    if not results.pose_landmarks:
        return None
    return results.pose_landmarks.landmark


def _get_angle_from_landmarks(landmarks, a_idx: int, b_idx: int, c_idx: int) -> Optional[float]:
    try:
        a = (landmarks[a_idx].x, landmarks[a_idx].y)
        b = (landmarks[b_idx].x, landmarks[b_idx].y)
        c = (landmarks[c_idx].x, landmarks[c_idx].y)
        return _angle(a, b, c)
    except Exception:
        return None


def _smooth_angles(values: List[float], window: int = 5) -> List[float]:
    if len(values) <= 1:
        return values

    smoothed: List[float] = []
    for i in range(len(values)):
        start = max(0, i - window + 1)
        end = i + 1
        smoothed.append(sum(values[start:end]) / (end - start))
    return smoothed


def _count_reps_from_angles(angles: List[float]) -> int:
    if len(angles) < 10:
        return 0

    smoothed = _smooth_angles(angles, window=5)
    if len(smoothed) < 10:
        return 0

    baseline = sum(smoothed[:10]) / min(10, len(smoothed))
    bend_threshold = baseline - 18.0
    rise_threshold = baseline - 8.0

    reps = 0
    state = "up"
    confirm = 0
    min_confirm = 3

    for value in smoothed:
        if state == "up":
            if value <= bend_threshold:
                confirm += 1
                if confirm >= min_confirm:
                    state = "down"
                    confirm = 0
            else:
                confirm = 0
        else:
            if value >= rise_threshold:
                confirm += 1
                if confirm >= min_confirm:
                    reps += 1
                    state = "up"
                    confirm = 0
            else:
                confirm = 0

    return reps


def _collect_angles(video_path: str, angle_indexes: List[Tuple[int, int, int]]) -> Tuple[List[float], int, float]:
    cap = cv2.VideoCapture(video_path)
    if not cap.isOpened():
        raise ValueError("Invalid video")

    angles: List[float] = []
    frame_count = 0
    fps = cap.get(cv2.CAP_PROP_FPS) or 30.0

    try:
        while True:
            success, frame = cap.read()
            if not success:
                break

            frame_count += 1
            if frame_count % 3 != 0:
                continue

            landmarks = _get_landmarks(frame)
            if not landmarks:
                continue

            angle_values = []
            for a_idx, b_idx, c_idx in angle_indexes:
                angle = _get_angle_from_landmarks(landmarks, a_idx, b_idx, c_idx)
                if angle is not None:
                    angle_values.append(angle)

            if angle_values:
                angles.append(sum(angle_values) / len(angle_values))
    finally:
        cap.release()

    duration_seconds = round(frame_count / fps, 2) if fps else 0.0
    return angles, len(angles), duration_seconds


def _analyze_squat(video_path: str) -> Tuple[int, int, float]:
    angles, processed_frames, duration_seconds = _collect_angles(
        video_path,
        [(23, 25, 27), (24, 26, 28)],
    )
    reps = _count_reps_from_angles(angles)
    return reps, processed_frames, duration_seconds


def _analyze_pushup(video_path: str) -> Tuple[int, int, float]:
    angles, processed_frames, duration_seconds = _collect_angles(
        video_path,
        [(11, 13, 15), (12, 14, 16)],
    )
    reps = _count_reps_from_angles(angles)
    return reps, processed_frames, duration_seconds


def _analyze_pullup(video_path: str) -> Tuple[int, int, float]:
    return _analyze_pushup(video_path)


@router.post("/analyze", response_model=ExerciseResponse)
async def analyze_exercise(
    video: UploadFile = File(...),
    exercise: str = Form(...),
) -> ExerciseResponse:
    if not video.filename:
        raise HTTPException(status_code=422, detail="Missing input")
    if not exercise:
        raise HTTPException(status_code=422, detail="Missing input")

    request = ExerciseRequest(exercise=exercise)
    if request.exercise not in SUPPORTED_EXERCISES:
        raise HTTPException(status_code=400, detail="Unsupported exercise")

    temp_path: Optional[str] = None
    try:
        temp_path = await _save_upload(video)

        if request.exercise == "squat":
            reps, processed_frames, duration_seconds = _analyze_squat(temp_path)
        elif request.exercise == "pushup":
            reps, processed_frames, duration_seconds = _analyze_pushup(temp_path)
        else:
            reps, processed_frames, duration_seconds = _analyze_pullup(temp_path)

        return ExerciseResponse(
            exercise=request.exercise,
            exercise_valid=True,
            confidence=0.85 if reps > 0 else 0.4,
            reps=reps,
            processed_frames=processed_frames,
            duration_seconds=duration_seconds,
            warnings=[],
        )
    except Exception as exc:
        return ExerciseResponse(
            exercise=request.exercise,
            exercise_valid=False,
            confidence=0.0,
            reps=0,
            processed_frames=0,
            duration_seconds=0.0,
            warnings=[str(exc)],
        )
    finally:
        _delete_file(temp_path)
