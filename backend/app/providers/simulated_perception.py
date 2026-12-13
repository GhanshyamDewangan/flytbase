import re

from app.providers.base import PerceptionProvider
from app.schemas.perception import PerceivedActivity, PerceivedObject, PerceptionResult
from app.schemas.simulation import FrameInput

_COLORS = ("blue", "white", "black", "red", "silver", "gray", "grey", "green", "yellow")

_KNOWN_VEHICLES: list[tuple[re.Pattern[str], str, str, str]] = [
    (re.compile(r"\bford\s+f[- ]?150\b", re.IGNORECASE), "Ford", "F150", "truck"),
    (re.compile(r"\btoyota\s+camry\b", re.IGNORECASE), "Toyota", "Camry", "car"),
    (re.compile(r"\bhonda\s+civic\b", re.IGNORECASE), "Honda", "Civic", "car"),
    (re.compile(r"\bchevrolet\s+silverado\b", re.IGNORECASE), "Chevrolet", "Silverado", "truck"),
    (re.compile(r"\bmercedes\s+sprinter\b", re.IGNORECASE), "Mercedes", "Sprinter", "van"),
]

_VEHICLE_CATEGORIES = ("truck", "pickup", "car", "sedan", "van", "suv", "forklift", "motorcycle")

_ZONES = (
    "Main Gate",
    "Parking Area",
    "Warehouse",
    "Garage",
    "Boundary Area",
    "Loading Zone",
)


class SimulatedTextPerceptionProvider(PerceptionProvider):
    """
    Deterministic NLP/pattern-based perception for simulated textual frame descriptions.
    Never fabricates unstated vehicle brands/models and explicitly tracks unknown attributes.
    """

    provider_name = "SimulatedTextPerceptionProvider"
    model_name = "deterministic-nlp-v1"
    prompt_version = "v1.0"

    async def analyze_frame(self, frame: FrameInput) -> PerceptionResult:
        text = frame.description.strip()
        lower = text.lower()
        objects: list[PerceivedObject] = []
        activities: list[PerceivedActivity] = []
        uncertainty_notes: list[str] = [
            "Derived from simulated textual frame description; not raw computer vision detection."
        ]

        detected_color = next((c for c in _COLORS if re.search(rf"\b{c}\b", lower)), None)
        detected_zone = next((z for z in _ZONES if z.lower() in lower), None)

        # 1. Vehicle detection
        matched_known = None
        for pattern, brand, model, default_cat in _KNOWN_VEHICLES:
            if pattern.search(text):
                matched_known = (brand, model, default_cat)
                break

        vehicle_cat = next((cat for cat in _VEHICLE_CATEGORIES if re.search(rf"\b{cat}\b", lower)), None)
        if matched_known or vehicle_cat:
            brand = matched_known[0] if matched_known else None
            model = matched_known[1] if matched_known else None
            category = vehicle_cat or (matched_known[2] if matched_known else "vehicle")
            if category == "pickup":
                category = "truck"

            confirmed = ["object_type", "category"]
            unknown = []
            if detected_color:
                confirmed.append("color")
            else:
                unknown.append("color")
            if brand:
                confirmed.append("brand")
            else:
                unknown.append("brand")
            if model:
                confirmed.append("model")
            else:
                unknown.append("model")

            objects.append(
                PerceivedObject(
                    object_type="vehicle",
                    category=category,
                    color=detected_color,
                    brand=brand,
                    model=model,
                    entity_hint=frame.entity_hints.get("vehicle"),
                    confirmed_attributes=confirmed,
                    unknown_attributes=unknown,
                    confidence=0.95 if matched_known else 0.85,
                )
            )
            activities.append(
                PerceivedActivity(
                    activity_type=self._infer_vehicle_activity(lower),
                    description=text,
                    confidence=0.92,
                )
            )

        # 2. Person detection
        if re.search(r"\b(person|individual|pedestrian|worker|guard|intruder|man|woman)\b", lower):
            objects.append(
                PerceivedObject(
                    object_type="person",
                    category="person",
                    entity_hint=frame.entity_hints.get("person"),
                    confirmed_attributes=["object_type", "category"],
                    unknown_attributes=["identity", "clothing_color"],
                    confidence=0.90,
                )
            )
            activities.append(
                PerceivedActivity(
                    activity_type=self._infer_person_activity(lower),
                    description=text,
                    confidence=0.88,
                )
            )

        # 3. Fallback if neither vehicle nor person was mentioned
        if not objects:
            objects.append(
                PerceivedObject(
                    object_type="unknown",
                    category="scene_observation",
                    confirmed_attributes=[],
                    unknown_attributes=["object_type"],
                    confidence=0.65,
                )
            )
            activities.append(
                PerceivedActivity(
                    activity_type="routine_scan",
                    description=text,
                    confidence=0.75,
                )
            )
            uncertainty_notes.append("No specific person or vehicle entity matched in frame description.")

        avg_conf = sum(obj.confidence for obj in objects) / len(objects)
        return PerceptionResult(
            frame_id=frame.frame_id,
            source_type=frame.source_type,
            objects=objects,
            activities=activities,
            location_context=detected_zone,
            confidence=round(avg_conf, 3),
            uncertainty_notes=uncertainty_notes,
            provider=self.provider_name,
            model_name=self.model_name,
            prompt_version=self.prompt_version,
            used_fallback=False,
        )

    @staticmethod
    def _infer_vehicle_activity(lower: str) -> str:
        if any(w in lower for w in ("enter", "entering", "arrives", "arrived")):
            return "vehicle_entering"
        if any(w in lower for w in ("moving", "driving", "heading", "proceeding")):
            return "vehicle_moving"
        if any(w in lower for w in ("parked", "stopped", "stationary")):
            return "vehicle_parked"
        if any(w in lower for w in ("exit", "exiting", "leaving", "left")):
            return "vehicle_exiting"
        return "vehicle_detected"

    @staticmethod
    def _infer_person_activity(lower: str) -> str:
        if any(w in lower for w in ("remains", "still", "loitering", "waiting", "after five minutes")):
            return "person_loitering"
        if any(w in lower for w in ("enter", "entering", "crossed", "inside")):
            return "person_entering"
        if any(w in lower for w in ("leaves", "leaving", "left", "exiting")):
            return "person_leaving"
        if any(w in lower for w in ("standing", "appears", "near")):
            return "person_present"
        return "person_detected"
