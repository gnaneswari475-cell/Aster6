# Aster6 - AI-Powered Mobile Urban Intelligence Platform

A Smart India Hackathon 2026 prototype that uses road video and AI to detect potholes, vehicles and pedestrians and visualize location-based events on a web dashboard.

## Pipeline

Road Video
→ OpenCV
→ YOLO Detection
→ ByteTrack
→ Location and Timestamp
→ FastAPI
→ SQLite
→ Web Dashboard

## Features

- AI-based pothole detection
- Vehicle detection
- Pedestrian detection
- Traffic density estimation
- Pedestrian safety alerts
- Pothole severity classification
- Location-based detection records
- Interactive map visualization
- Video processing dashboard

## Technology Stack

- Python
- Ultralytics YOLO
- OpenCV
- ByteTrack
- FastAPI
- SQLite
- HTML
- CSS
- JavaScript
- Leaflet

## Prototype

The prototype processes recorded road videos and displays detected road events through a web-based dashboard.

## Note

The current prototype uses simulated location coordinates to demonstrate the location-based workflow. Real deployment would use GPS data from the public transport vehicle.