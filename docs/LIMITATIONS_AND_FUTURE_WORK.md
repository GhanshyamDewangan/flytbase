# Limitations & Future Work

## Known Limitations (Current Simulation-First Release)
1. **Simulated Textual Frames**: Frame inputs are textual descriptions rather than raw RTSP/MP4 video streams; `FutureVisionPerceptionProvider` is an extension interface.
2. **Geolocation Calibration**: Drone GPS coordinates are mapped to 6 predefined property zones (`PROPERTY_ZONES`). Real-world object geolocation requires camera intrinsics, gimbal pitch/yaw/roll, terrain DEM ray-casting, and homography calibration.
3. **Controlled Entity Hints**: Multi-frame tracking across distant frames relies on controlled `entity_hints` or exact vehicle attributes; unidentified persons without hints are conservatively marked `tracking_confidence="low"` rather than performing visual re-identification.
4. **Local Environment Verification**: Automated tests and local server verification ran against SQLite (`pysqlite`) because Docker/PostgreSQL are not installed on the local Windows host; PostgreSQL `JSONB` compatibility and `docker-compose.yml` are configured and ready for container deployment.

## Future Improvements
- Implement `FutureVisionPerceptionProvider` with YOLOv8/v11 + VLM captioning.
- Add pgvector semantic embeddings for natural-language frame similarity search.
- Add WebSocket push updates for sub-second live dashboard streaming.
- Add RBAC authentication (JWT/OIDC) for multi-operator security teams.
