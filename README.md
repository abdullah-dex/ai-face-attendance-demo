# ai-face-attendance-demo
An automated attendance system that uses face recognition to mark attendance. You are invited to volunteer as a participant to help test and evaluate the system.
# Face Recognition-Based Automated Attendance System

Academic project (Complex Computing Problem) exploring browser-based face detection/embeddings, liveness checks, and database-backed attendance logging[cite: 1, 2, 3].

## How It Works & Privacy Notes
- **Client-side feature extraction:** `index.html` uses `@vladmandic/face-api` in the browser to detect faces, locate facial landmarks, and compute 128-dimensional face embeddings[cite: 2].
- **What is stored:** The backend (`app.py`) stores computed embeddings and attendance logs rather than raw camera image files, and provides an admin view with CSV export and user record deletion[cite: 1, 2, 3].
- **Academic prototype status:** This is a student coursework prototype—use placeholder/environment credentials in deployment and do not use real secrets or unconsented personal data in public repositories[cite: 1, 3].

## Project Files
- `index.html` — Frontend UI for enrollment (student/anonymous volunteer modes), liveness + recognition flow, and admin controls[cite: 2].
- `app.py` — FastAPI backend handling embedding comparison, duplicate/threshold checks, attendance records, CSV export, and deletion.
