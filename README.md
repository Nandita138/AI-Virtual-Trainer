# Exercise Detection API

## Overview
The Exercise Detection API is a FastAPI application that utilizes MediaPipe Pose to detect and analyze exercises from video inputs. The API is designed with a modular architecture following clean architecture principles and adheres to SOLID principles, allowing for easy extensibility to support additional exercises in the future.

## Features
- Detects various exercises using pose estimation.
- Modular design for easy addition of new exercises.
- FastAPI for high performance and easy integration.
- Pydantic for data validation and serialization.

## Installation
To set up the project, follow these steps:

1. Clone the repository:
   ```
   git clone <repository-url>
   cd exercise-detection-api
   ```

2. Create a virtual environment:
   ```
   python -m venv venv
   source venv/bin/activate  # On Windows use `venv\Scripts\activate`
   ```

3. Install the required dependencies:
   ```
   pip install -r requirements.txt
   ```

## Usage
To run the FastAPI application, execute the following command:
```
uvicorn app.main:app --reload
```
The API will be available at `http://127.0.0.1:8000`.

## API Endpoints
- **POST /api/v1/exercises**: Analyze a video for exercise detection. The request should include the video file.

## Configuration
You can configure environment variables by creating a `.env` file based on the provided `.env.example`. Ensure to set any sensitive information required for your application.

## Testing
To run the tests, use the following command:
```
pytest
```

## Contributing
Contributions are welcome! Please open an issue or submit a pull request for any enhancements or bug fixes.

## License
This project is licensed under the MIT License. See the LICENSE file for more details.