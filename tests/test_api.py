from fastapi.testclient import TestClient
from app.main import app

client = TestClient(app)

def test_exercise_detection():
    response = client.post("/api/v1/exercises/detect", json={"video_url": "http://example.com/video.mp4"})
    assert response.status_code == 200
    assert "exercise" in response.json()
    assert "repetitions" in response.json()

def test_invalid_video_url():
    response = client.post("/api/v1/exercises/detect", json={"video_url": ""})
    assert response.status_code == 422

def test_unsupported_file_format():
    response = client.post("/api/v1/exercises/detect", json={"video_url": "http://example.com/video.txt"})
    assert response.status_code == 415

def test_no_video_url():
    response = client.post("/api/v1/exercises/detect", json={})
    assert response.status_code == 422