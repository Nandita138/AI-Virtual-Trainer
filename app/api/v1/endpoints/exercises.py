import base64
import json
import math
import os
import uuid
from collections import defaultdict
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import cv2
import numpy as np
from fastapi import APIRouter, File, Form, HTTPException, UploadFile
from fastapi.responses import JSONResponse

# MediaPipe 1.0.1 imports
import mediapipe as mp
from mediapipe.tasks import python
from mediapipe.tasks.python import vision

from app.schemas.exercise import ExerciseRequest, ExerciseResponse

router = APIRouter()

UPLOAD_DIR = Path(__file__).resolve().parents[3] / "app" / "uploads"
UPLOAD_DIR.mkdir(parents=True, exist_ok=True)

SUPPORTED_EXERCISES = {"squat", "pushup", "jumping_jack", "plank"}

# Live session management for real-time rep counting
live_sessions: Dict[str, Dict[str, Any]] = {}

# MediaPipe Pose Landmarker (lazy loaded)
pose_landmarker = None

def _get_pose_landmarker():
    global pose_landmarker
    if pose_landmarker is None:
        try:
            base_options = python.BaseOptions(model_asset_path=None)
            options = vision.PoseLandmarkerOptions(
                base_options=base_options,
                output_segmentation_masks=False,
                running_mode=vision.RunningMode.IMAGE
            )
            pose_landmarker = vision.PoseLandmarker.create_from_options(options)
        except Exception as e:
            print(f"Warning: Could not create pose landmarker: {e}")
            print("Attempting alternative approach...")
    return pose_landmarker


def _draw_pose_on_frame(frame: np.ndarray, landmarks: List) -> np.ndarray:
    """Draw skeleton connections on frame"""
    if not landmarks:
        return frame
    
    h, w, c = frame.shape
    
    # Draw pose connections by connecting landmark points
    annotated_image = frame.copy()
    
    # Define pose connections (from MediaPipe POSE_CONNECTIONS)
    POSE_CONNECTIONS = [
        (0, 1), (0, 4), (1, 2), (2, 3), (3, 7), (4, 5), (5, 6), (6, 8),
        (9, 10), (11, 12), (11, 13), (13, 15), (15, 17), (15, 19), (15, 21),
        (17, 19), (12, 14), (14, 16), (16, 18), (16, 20), (16, 22), (18, 20),
        (11, 23), (12, 24), (23, 24), (23, 25), (24, 26), (25, 27), (26, 28),
        (27, 29), (28, 30), (29, 31), (30, 32), (27, 31), (28, 32)
    ]
    
    # Draw connections
    for connection in POSE_CONNECTIONS:
        start_idx, end_idx = connection
        if start_idx < len(landmarks) and end_idx < len(landmarks):
            start = landmarks[start_idx]
            end = landmarks[end_idx]
            
            # Convert normalized coordinates to pixel coordinates
            start_x = int(start.x * w)
            start_y = int(start.y * h)
            end_x = int(end.x * w)
            end_y = int(end.y * h)
            
            # Draw line
            cv2.line(annotated_image, (start_x, start_y), (end_x, end_y), (0, 255, 0), 2)
    
    # Draw landmarks as circles
    for landmark in landmarks:
        x = int(landmark.x * w)
        y = int(landmark.y * h)
        cv2.circle(annotated_image, (x, y), 5, (0, 0, 255), -1)
    
    return annotated_image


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
    """Detect pose landmarks in frame using MediaPipe"""
    try:
        landmarker = _get_pose_landmarker()
        if landmarker is None:
            return None
        
        # Convert BGR to RGB
        rgb_frame = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
        
        # Create MediaPipe Image
        h, w, _ = frame.shape
        mp_image = mp.Image(image_format=mp.ImageFormat.SRGB, data=rgb_frame)
        
        # Detect pose
        detection_result = landmarker.detect(mp_image)
        
        if not detection_result.pose_landmarks or len(detection_result.pose_landmarks) == 0:
            return None
        
        return detection_result.pose_landmarks[0]
    except Exception as e:
        print(f"Error detecting landmarks: {e}")
        return None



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


def _analyze_bicep_curl(video_path: str) -> Tuple[int, int, float]:
    return _analyze_pushup(video_path)


# ============= JUMPING JACKS ANALYZER =============

def _get_distance(point1, point2) -> float:
    """Calculate Euclidean distance between two 2D points"""
    return math.sqrt((point1[0] - point2[0]) ** 2 + (point1[1] - point2[1]) ** 2)


def _get_torso_height(landmarks) -> float:
    """Calculate torso height from shoulder to hip"""
    # Shoulder (11, 12) to Hip (23, 24)
    shoulder_y = (landmarks[11].y + landmarks[12].y) / 2
    hip_y = (landmarks[23].y + landmarks[24].y) / 2
    return abs(shoulder_y - hip_y) + 1e-6


def _get_hip_width(landmarks) -> float:
    """Calculate hip width"""
    hip_left = (landmarks[23].x, landmarks[23].y)
    hip_right = (landmarks[24].x, landmarks[24].y)
    return _get_distance(hip_left, hip_right) + 1e-6


def _get_ankle_spread(landmarks) -> float:
    """Calculate ankle spread distance"""
    ankle_left = (landmarks[27].x, landmarks[27].y)
    ankle_right = (landmarks[28].x, landmarks[28].y)
    return _get_distance(ankle_left, ankle_right) + 1e-6


def _get_arm_raise_ratio(landmarks) -> float:
    """Calculate arm raise ratio: (shoulder_y - wrist_y) / torso_height"""
    shoulder_y = (landmarks[11].y + landmarks[12].y) / 2
    wrist_y = (landmarks[15].y + landmarks[16].y) / 2
    torso_height = _get_torso_height(landmarks)
    return (shoulder_y - wrist_y) / torso_height


def _get_leg_spread_ratio(landmarks) -> float:
    """Calculate leg spread ratio: ankle_spread / hip_width"""
    ankle_spread = _get_ankle_spread(landmarks)
    hip_width = _get_hip_width(landmarks)
    return ankle_spread / hip_width


def _get_leg_asymmetry(landmarks) -> Tuple[float, float, float]:
    """
    Calculate per-leg outward ratio and asymmetry.
    Returns: (leftOutRatio, rightOutRatio, asymmetryRatio)
    """
    hip_left = landmarks[23].x
    hip_right = landmarks[24].x
    ankle_left = landmarks[27].x
    ankle_right = landmarks[28].x
    
    left_out = ankle_left - hip_left
    right_out = hip_right - ankle_right
    
    max_out = max(abs(left_out), abs(right_out)) + 1e-6
    left_out_ratio = left_out / max_out
    right_out_ratio = right_out / max_out
    
    asymmetry_ratio = abs(left_out_ratio - right_out_ratio)
    
    return left_out_ratio, right_out_ratio, asymmetry_ratio


def _analyze_jumping_jack_frame(landmarks) -> Dict[str, float]:
    """Analyze a single frame for jumping jack metrics"""
    leg_spread_ratio = _get_leg_spread_ratio(landmarks)
    arm_raise_ratio = _get_arm_raise_ratio(landmarks)
    left_out, right_out, asymmetry = _get_leg_asymmetry(landmarks)
    
    return {
        "leg_spread_ratio": leg_spread_ratio,
        "arm_raise_ratio": arm_raise_ratio,
        "left_out_ratio": left_out,
        "right_out_ratio": right_out,
        "asymmetry_ratio": asymmetry,
    }


def _is_in_start_position(metrics: Dict[str, float]) -> bool:
    """Check if in starting position (legs together, arms down)"""
    return metrics["leg_spread_ratio"] < 1.2 and metrics["arm_raise_ratio"] < 0.1


def _is_in_middle_position(metrics: Dict[str, float]) -> bool:
    """Check if in middle position (legs spread, arms raised)"""
    return metrics["leg_spread_ratio"] >= 1.45 and metrics["arm_raise_ratio"] >= 0.30


def _count_jumping_jack_reps(landmarks_list: List) -> Dict[str, Any]:
    """
    Count jumping jack reps using state machine.
    Returns: dict with rep count and quality metrics
    """
    if len(landmarks_list) < 10:
        return {"reps": 0, "quality": {}}
    
    metrics_list = []
    for landmarks in landmarks_list:
        metrics = _analyze_jumping_jack_frame(landmarks)
        metrics_list.append(metrics)
    
    # State machine parameters
    min_synchronized_middle_frames = 3
    max_leg_asymmetry_ratio = 0.4
    desync_consecutive_frames = 5
    max_rep_duration_seconds = 1.5
    
    state = "start"
    reps = 0
    confirm = 0
    middle_frame_count = 0
    desync_count = 0
    
    peak_leg_spread = 0
    peak_arm_raise = 0
    max_asymmetry = 0
    desync_detected = False
    current_rep_start_idx = 0
    
    for idx, metrics in enumerate(metrics_list):
        asymmetry = metrics["asymmetry_ratio"]
        max_asymmetry = max(max_asymmetry, asymmetry)
        
        # Check for desync
        if asymmetry > max_leg_asymmetry_ratio:
            desync_count += 1
            if desync_count >= desync_consecutive_frames:
                desync_detected = True
        else:
            desync_count = 0
        
        if state == "start":
            if _is_in_middle_position(metrics):
                middle_frame_count += 1
                if middle_frame_count >= min_synchronized_middle_frames:
                    state = "middle"
                    current_rep_start_idx = idx
                    peak_leg_spread = metrics["leg_spread_ratio"]
                    peak_arm_raise = metrics["arm_raise_ratio"]
            else:
                middle_frame_count = 0
        
        elif state == "middle":
            peak_leg_spread = max(peak_leg_spread, metrics["leg_spread_ratio"])
            peak_arm_raise = max(peak_arm_raise, metrics["arm_raise_ratio"])
            
            if _is_in_start_position(metrics):
                confirm += 1
                if confirm >= 3:
                    # Check if rep is valid (not too slow)
                    rep_duration = (idx - current_rep_start_idx) / 30.0  # Assuming 30 fps
                    if rep_duration <= max_rep_duration_seconds:
                        reps += 1
                    state = "start"
                    confirm = 0
                    middle_frame_count = 0
            else:
                confirm = 0
    
    quality = {
        "peak_leg_spread": round(peak_leg_spread, 2),
        "peak_arm_raise": round(peak_arm_raise, 2),
        "max_asymmetry_ratio": round(max_asymmetry, 2),
        "desync_detected": desync_detected,
    }
    
    return {"reps": reps, "quality": quality}


# ============= ORIGINAL ANALYZERS =============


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
        elif request.exercise == "pullup":
            reps, processed_frames, duration_seconds = _analyze_pullup(temp_path)
        else:  # jumping_jack
            cap = cv2.VideoCapture(temp_path)
            landmarks_list = []
            fps = cap.get(cv2.CAP_PROP_FPS) or 30.0
            frame_count = 0
            
            try:
                while True:
                    success, frame = cap.read()
                    if not success:
                        break
                    
                    frame_count += 1
                    if frame_count % 3 != 0:
                        continue
                    
                    landmarks = _get_landmarks(frame)
                    if landmarks:
                        landmarks_list.append(landmarks)
            finally:
                cap.release()
            
            result = _count_jumping_jack_reps(landmarks_list)
            reps = result["reps"]
            processed_frames = len(landmarks_list)
            duration_seconds = round(frame_count / fps, 2) if fps else 0.0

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


# ============= LIVE POSE DETECTION ENDPOINTS =============

@router.post("/live/start")
async def start_live_session(exercise: str = Form(...)) -> JSONResponse:
    """Start a live pose detection session"""
    if exercise not in SUPPORTED_EXERCISES:
        raise HTTPException(status_code=400, detail="Unsupported exercise")
    
    session_id = str(uuid.uuid4())
    live_sessions[session_id] = {
        "exercise": exercise,
        "frames": [],
        "landmarks_list": [],
        "metrics_history": [],
        "start_time": datetime.now(),
        "current_reps": 0,
    }
    
    return JSONResponse({"session_id": session_id, "exercise": exercise})


@router.post("/live/frame")
async def process_live_frame(session_id: str = Form(...), frame_data: str = Form(...)) -> JSONResponse:
    """Process a single frame from live camera"""
    if session_id not in live_sessions:
        raise HTTPException(status_code=404, detail="Session not found")
    
    session = live_sessions[session_id]
    exercise = session["exercise"]
    
    try:
        # Decode base64 frame
        frame_bytes = base64.b64decode(frame_data)
        nparr = np.frombuffer(frame_bytes, np.uint8)
        frame = cv2.imdecode(nparr, cv2.IMREAD_COLOR)
        
        if frame is None:
            raise ValueError("Invalid frame data")
        
        # Get landmarks
        landmarks = _get_landmarks(frame)
        if not landmarks:
            return JSONResponse({"reps": session["current_reps"], "landmarks_detected": False})
        
        # Draw skeleton on frame
        annotated_frame = _draw_pose_on_frame(frame, landmarks)
        
        session["frames"].append(annotated_frame)
        session["landmarks_list"].append(landmarks)
        
        # Update rep count based on exercise
        if exercise == "squat":
            if len(session["landmarks_list"]) % 5 == 0:
                angles = []
                for lm in session["landmarks_list"]:
                    angle_values = []
                    angle = _get_angle_from_landmarks(lm, 23, 25, 27)
                    if angle is not None:
                        angle_values.append(angle)
                    angle = _get_angle_from_landmarks(lm, 24, 26, 28)
                    if angle is not None:
                        angle_values.append(angle)
                    if angle_values:
                        angles.append(sum(angle_values) / len(angle_values))
                
                if angles:
                    session["current_reps"] = _count_reps_from_angles(angles)
        
        elif exercise == "pushup" or exercise == "pullup":
            if len(session["landmarks_list"]) % 5 == 0:
                angles = []
                for lm in session["landmarks_list"]:
                    angle_values = []
                    angle = _get_angle_from_landmarks(lm, 11, 13, 15)
                    if angle is not None:
                        angle_values.append(angle)
                    angle = _get_angle_from_landmarks(lm, 12, 14, 16)
                    if angle is not None:
                        angle_values.append(angle)
                    if angle_values:
                        angles.append(sum(angle_values) / len(angle_values))
                
                if angles:
                    session["current_reps"] = _count_reps_from_angles(angles)
        
        elif exercise == "jumping_jack":
            if len(session["landmarks_list"]) % 5 == 0:
                result = _count_jumping_jack_reps(session["landmarks_list"])
                session["current_reps"] = result["reps"]
                session["metrics_history"].append(result.get("quality", {}))
        
        # Encode annotated frame back to base64 for frontend
        _, buffer = cv2.imencode('.jpg', annotated_frame)
        annotated_frame_b64 = base64.b64encode(buffer).decode('utf-8')
        
        return JSONResponse({
            "reps": session["current_reps"],
            "landmarks_detected": True,
            "frames_processed": len(session["landmarks_list"]),
            "annotated_frame": annotated_frame_b64,
        })
    
    except Exception as exc:
        return JSONResponse({"error": str(exc), "reps": session["current_reps"]}, status_code=400)


@router.post("/live/end")
async def end_live_session(session_id: str = Form(...)) -> JSONResponse:
    """End a live pose detection session and return final results"""
    if session_id not in live_sessions:
        raise HTTPException(status_code=404, detail="Session not found")
    
    session = live_sessions[session_id]
    exercise = session["exercise"]
    final_reps = session["current_reps"]
    duration = (datetime.now() - session["start_time"]).total_seconds()
    
    # Final quality metrics for jumping jacks
    quality_metrics = {}
    if exercise == "jumping_jack" and session["landmarks_list"]:
        result = _count_jumping_jack_reps(session["landmarks_list"])
        final_reps = result["reps"]
        quality_metrics = result.get("quality", {})
    
    # Clean up session
    del live_sessions[session_id]
    
    return JSONResponse({
        "exercise": exercise,
        "reps": final_reps,
        "duration_seconds": round(duration, 2),
        "frames_processed": len(session["landmarks_list"]),
        "quality_metrics": quality_metrics,
    })
