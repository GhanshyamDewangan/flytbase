# Demo Voiceover Script (Synced to `demo_walkthrough.mp4` — 1m 42s)

> **Tip**: Speak naturally at a steady pace. Every timestamp below matches the exact action visible on screen in `demo_walkthrough.mp4`.

---

### [0:00 – 0:12] Overview Dashboard
> "Hi, I'm Ghanshyam, and this is **Drone Security Analyst** — an agentic AI surveillance intelligence platform built for monitoring industrial properties.
> Everything you see on the Overview dashboard is backed by live **Supabase PostgreSQL** records: 15 processed CCTV frames, 13 correlated events, 33 vehicle detections, 9 person detections, and 3 high-priority alerts. Below the KPIs is an auto-generated Daily Summary, followed by the Zone Activity chart and latest rule-triggered alerts."

---

### [0:12 – 0:38] Live & CCTV (YOLOv8n + OpenCV Tracking)
> "Next, let's open **Live & CCTV**. At the top, we have backend-managed **Simulation Controls** for testing 24-hour patrol scenarios like midnight loitering or telemetry drops.
> Below that is our **Real CCTV Footage Processor**. Here, you can see live **YOLOv8n ONNX** object detection and **OpenCV** centroid tracking running directly on our sample CCTV footage — drawing real-time bounding boxes, Track IDs, confidence scores, and movement trails for every person and vehicle.
> Let's switch to our second CCTV clip assigned to the **Warehouse** zone and click **Analyze Footage** to run it through OpenCV, Groq AI perception, temporal correlation, and our security rule engine."

---

### [0:38 – 0:54] Frame Explorer & Indexing
> "Moving to **Frame Explorer** — every processed frame is indexed with its timestamp, monitored zone, detected objects, and drone telemetry.
> Clicking any frame opens the **Frame Inspector** on the right, showing the exact YOLOv8n-annotated frame image, object attributes, and GPS telemetry. We can also filter frames instantly — for example, searching for **Warehouse** and clearing filters."

---

### [0:54 – 1:06] Correlated Events & Timeline
> "Under **Events**, consecutive observations of the same entity are grouped into logical events to reduce operator noise, with clickable Frame IDs for auditability.
> Switching to **Timeline**, we get a chronological view of all activity across the property."

---

### [1:06 – 1:12] Security Alerts
> "In **Alerts**, our deterministic rule engine flags incidents with explainable reasons and supporting frame evidence — here, restricted-area person entries in the Warehouse. Operators can **Acknowledge** and **Resolve** alerts directly from this view."

---

### [1:12 – 1:24] Analytics & Settings
> "In **Analytics**, we track zone-level activity, alert severity distribution, and repeated vehicle appearances.
> Under **Settings**, operators can toggle our 4 configurable security rules — including Nighttime Loitering, Restricted Area Entry, Nighttime Boundary Activity, and Repeated Vehicle Entry."

---

### [1:24 – 1:42] Draggable Floating AI Assistant
> "Finally, on every page we have a draggable **AI Security Assistant** powered by **Groq** and 8 read-only database tools.
> When I ask *'What happened today?'*, *'How many vehicles entered?'*, or *'Which alerts are unresolved?'*, it queries the live Supabase database and responds strictly from stored records, citing supporting Frame IDs — never fabricating events. And as you can see, the assistant window can be dragged anywhere on the screen. Thank you!"
