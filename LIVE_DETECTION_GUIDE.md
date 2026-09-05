# Live Pose Detection - User Guide

## Overview

Your Exercise Detection API now includes a **live pose detection system** with a modern web-based UI for real-time exercise counting. The system supports 4 exercises:

1. **Squat** 🦵
2. **Push-up** 💪
3. **Pull-up** 🤸
4. **Jumping Jack** ⚡ (NEW)

## Features

### ✨ New Features

- **Live Camera Stream**: Real-time video from your webcam
- **Real-time Rep Counting**: Get instant feedback on your reps as you exercise
- **Exercise Quality Metrics** (Jumping Jacks): Track form quality with detailed metrics
- **Session Timer**: See how long your workout has been running
- **Frame Counter**: Monitor pose detection processing
- **Responsive UI**: Works on desktop and mobile devices

### 📊 Jumping Jacks Quality Metrics

When you complete a jumping jack session, you'll see:
- **Peak Leg Spread**: Maximum distance between ankles normalized to hip width
- **Peak Arm Raise**: Maximum arm raise ratio relative to torso height
- **Max Asymmetry Ratio**: Measures if one leg is moving differently than the other
- **Desync Detection**: Alerts if asymmetric leg movement is detected

## How to Use

### 1. Start the Server

```bash
cd /path/to/exercise-detection-api
uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
```

### 2. Access the Frontend

Open your browser and go to:
```
http://localhost:8000
```

### 3. Using the Live Detection

1. **Select Exercise**: Click on the exercise button (Squat, Push-up, Pull-up, or Jumping Jack)
2. **Position Yourself**: Stand or position yourself in front of your camera
3. **Click "Start Session"**: The system will begin detecting your poses
4. **Perform Exercise**: Do your exercise repetitions
5. **Watch the Counter**: Your rep count updates in real-time
6. **Click "Stop Session"**: End the session to see final results

## API Endpoints

### Backend Endpoints

#### Start Live Session
```http
POST /api/v1/exercises/live/start
Content-Type: application/x-www-form-urlencoded

exercise=squat
```

**Response:**
```json
{
  "session_id": "uuid-string",
  "exercise": "squat"
}
```

#### Process Live Frame
```http
POST /api/v1/exercises/live/frame
Content-Type: application/x-www-form-urlencoded

session_id=uuid-string
frame_data=base64-encoded-jpeg
```

**Response:**
```json
{
  "reps": 5,
  "landmarks_detected": true,
  "frames_processed": 42
}
```

#### End Live Session
```http
POST /api/v1/exercises/live/end
Content-Type: application/x-www-form-urlencoded

session_id=uuid-string
```

**Response:**
```json
{
  "exercise": "jumping_jack",
  "reps": 10,
  "duration_seconds": 45.23,
  "frames_processed": 150,
  "quality_metrics": {
    "peak_leg_spread": 5.42,
    "peak_arm_raise": 0.78,
    "max_asymmetry_ratio": 0.15,
    "desync_detected": false
  }
}
```

## Exercise Specifics

### Squat Detection
- **Tracked Joints**: Hips and Knees
- **Angle**: Hip-Knee-Ankle angle
- **Rep Detection**: Counts when knees bend and extend

### Push-up Detection
- **Tracked Joints**: Shoulders, Elbows, Wrists
- **Angle**: Shoulder-Elbow-Wrist angle
- **Rep Detection**: Counts when elbows bend and extend

### Pull-up Detection
- **Tracked Joints**: Same as Push-up
- **Angle**: Shoulder-Elbow-Wrist angle
- **Rep Detection**: Counts when elbows bend and extend

### Jumping Jack Detection
- **Tracked Joints**: Shoulders, Wrists, Hips, Ankles
- **Metrics**:
  - `legSpreadRatio`: Ankle spread ÷ Hip width
  - `armRaiseRatio`: (Shoulder Y - Wrist Y) ÷ Torso height
  - `asymmetryRatio`: Difference between left and right leg spread
  
- **State Machine**:
  1. **Start Position**: Legs together (legSpreadRatio < 1.2), arms down (armRaiseRatio < 0.1)
  2. **Middle Position**: Legs spread (legSpreadRatio ≥ 1.45), arms raised (armRaiseRatio ≥ 0.30)
  3. **Complete**: Returns to start position = 1 rep counted

- **Quality Checks**:
  - Requires synchronized middle position for 3+ frames
  - Detects desync if asymmetry > 0.4 for 5+ consecutive frames
  - Invalid if rep takes > 1.5 seconds

## Technical Details

### Frame Processing
- Sends every 3rd frame to reduce network/compute overhead
- Frames are JPEG-encoded (base64) at 80% quality
- Processed frames tracked for monitoring

### Rep Counting Algorithm
- **Smoothing**: Uses 5-frame moving average to reduce noise
- **State Machine**: Tracks "up" and "down" states
- **Confirmation**: Requires 3 consecutive frames in new state
- **Baseline**: Calculates from first 10 frames

### MediaPipe Configuration
- **Model Complexity**: Level 1 (balance between speed and accuracy)
- **Detection Confidence**: 0.5 (medium sensitivity)
- **Tracking Confidence**: 0.5

## Browser Requirements

- Modern browser with WebRTC support (Chrome, Firefox, Safari, Edge)
- Camera/webcam access
- JavaScript enabled
- CORS support (enabled on backend)

## Troubleshooting

### Camera Not Working
- Check browser camera permissions
- Try a different browser
- Ensure camera is not in use by another app

### No Rep Count
- Ensure good lighting
- Position full body in frame
- Move slower and with clear form
- Check that MediaPipe is detecting your pose (video stream should be smooth)

### Inaccurate Counts
- Better lighting helps pose detection
- Stay within camera frame
- Perform exercises with full range of motion
- Check confidence metrics

### API Errors
- Ensure server is running on port 8000
- Check CORS is enabled
- Verify frontend API_BASE URL matches server address

## Original Upload Endpoint

The original video upload endpoint is still available:

```http
POST /api/v1/exercises/analyze
Content-Type: multipart/form-data

video: <video file>
exercise: squat|pushup|pullup|jumping_jack
```

This allows batch analysis of pre-recorded videos.

## Future Enhancements

- [ ] Form correction feedback
- [ ] Workout history tracking
- [ ] Leaderboard/statistics
- [ ] Custom exercise profiles
- [ ] Form analytics dashboard
- [ ] Export workout data

## Support

For issues or feature requests, please check the project repository.
