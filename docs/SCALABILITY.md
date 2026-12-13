# Scalability & Production Considerations

## Current Implementation vs. Production Evolution
- **Multi-Drone Support**: Schema already keys `telemetry_records` and `video_frames` by `drone_id` (`drones` table). Multiple concurrent simulation or live ingestion streams can be partitioned by `drone_id`.
- **Asynchronous Ingestion & Message Queues**: Currently frames are processed via FastAPI async endpoints and an in-process `asyncio` simulation loop. In production, `POST /api/v1/frames/ingest` can publish to Kafka/NATS/SQS and return `202 Accepted`, with stateless worker pools consuming frames horizontally.
- **Database Partitioning**: `video_frames`, `telemetry_records`, and `object_observations` can be range-partitioned by `captured_at` (monthly/weekly) in PostgreSQL to sustain millions of frames without index degradation.
- **Object Storage for Video Clips**: Actual MP4/JPEG frames should be stored in S3/MinIO with only signed object keys and metadata persisted in `video_frames`.
- **Real-Time Computer Vision**: Plug `OpenCV` + `YOLO` + `VLM` into `FutureVisionPerceptionProvider` without modifying downstream correlation, rule evaluation, or dashboard APIs.
- **Observability**: Structured JSON logs with secret redaction are already emitted; OpenTelemetry traces and Prometheus `/metrics` can be added at the FastAPI middleware layer.
