import re
from typing import Any

import httpx
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.agents.tools import AssistantToolRegistry
from app.core.config import get_settings
from app.core.logging import get_logger
from app.core.security import sanitize_user_query
from app.models.intelligence import AssistantMessage
from app.schemas.surveillance import AssistantChatResponse

logger = get_logger(__name__)

_ZONES = (
    "Main Gate",
    "Parking Area",
    "Warehouse",
    "Garage",
    "Boundary Area",
    "Loading Zone",
)

_COLORS = ("blue", "white", "black", "red", "silver", "gray", "grey", "green")
_CATEGORIES = ("truck", "car", "van", "suv", "person")


class SecurityAssistantAgent:
    """
    Tool-based Agentic AI Security Assistant.
    Workflow: Intent Understanding -> Tool Selection -> DB Retrieval -> Evidence Validation -> Response.
    """

    def __init__(self) -> None:
        self.tools = AssistantToolRegistry()

    async def chat(
        self, db: Session, query: str, session_id: str = "default"
    ) -> AssistantChatResponse:
        cleaned_query, is_suspicious = sanitize_user_query(query)
        db.add(
            AssistantMessage(
                session_id=session_id,
                role="user",
                content=cleaned_query,
            )
        )
        db.flush()

        if is_suspicious:
            refusal = (
                "I cannot process instructions attempting to override system rules or expose "
                "internal configuration. Please ask a question about drone surveillance frames, "
                "events, vehicles, locations, or security alerts."
            )
            db.add(
                AssistantMessage(
                    session_id=session_id,
                    role="assistant",
                    content=refusal,
                    tools_used=[],
                )
            )
            db.commit()
            return AssistantChatResponse(
                answer=refusal,
                tools_used=[],
                supporting_frame_ids=[],
                supporting_event_ids=[],
                evidence_count=0,
                used_llm=False,
            )

        tools_used, evidence, frame_ids, event_ids = self._plan_and_execute_tools(
            db, cleaned_query
        )
        evidence_count = len(frame_ids) + len(event_ids) + len(evidence.get("alerts", []))

        answer, used_llm = await self._synthesize_response(
            cleaned_query, tools_used, evidence, frame_ids, event_ids
        )

        db.add(
            AssistantMessage(
                session_id=session_id,
                role="assistant",
                content=answer,
                tools_used=tools_used,
                supporting_frame_ids=frame_ids,
                supporting_event_ids=event_ids,
            )
        )
        db.commit()

        return AssistantChatResponse(
            answer=answer,
            tools_used=tools_used,
            supporting_frame_ids=frame_ids,
            supporting_event_ids=event_ids,
            evidence_count=evidence_count,
            used_llm=used_llm,
        )

    def _plan_and_execute_tools(
        self, db: Session, query: str
    ) -> tuple[list[str], dict[str, Any], list[str], list[str]]:
        lower = query.lower()
        tools_used: list[str] = []
        evidence: dict[str, Any] = {}
        frame_ids: list[str] = []
        event_ids: list[str] = []

        matched_zone = next((z for z in _ZONES if z.lower() in lower), None)
        matched_color = next((c for c in _COLORS if re.search(rf"\b{c}\b", lower)), None)
        matched_cat = next((c for c in _CATEGORIES if re.search(rf"\b{c}s?\b", lower)), None)

        # 1. Simulation status
        if any(k in lower for k in ("simulation", "drone status", "patrol status")):
            tools_used.append("get_simulation_status")
            evidence["simulation_status"] = self.tools.get_simulation_status()

        # 2. Vehicle count / activity
        if any(k in lower for k in ("vehicle", "vehicles", "truck", "car", "van", "ford")):
            if "how many" in lower or "entered" in lower or "vehicles" in lower:
                tools_used.append("get_vehicle_activity")
                veh_res = self.tools.get_vehicle_activity(db)
                evidence["vehicle_activity"] = veh_res

            tools_used.append("search_frames")
            f_res = self.tools.search_frames(
                db,
                zone=matched_zone,
                color=matched_color,
                category=matched_cat if matched_cat != "person" else None,
                object_type="vehicle" if not matched_cat else None,
                q="Ford" if "ford" in lower else None,
            )
            evidence["frames"] = f_res["frames"]
            frame_ids.extend(f["frame_id"] for f in f_res["frames"])

            tools_used.append("search_events")
            e_res = self.tools.search_events(
                db,
                event_type="vehicle_activity",
                zone=matched_zone,
                q=matched_color or matched_cat,
            )
            evidence["events"] = e_res["events"]
            event_ids.extend(e["event_id"] for e in e_res["events"])
            for e in e_res["events"]:
                frame_ids.extend(e.get("frame_ids", []))

        # 3. Alerts / suspicious activity
        elif any(k in lower for k in ("alert", "alerts", "suspicious", "unresolved", "loitering", "incident")):
            status_filter = "active" if "unresolved" in lower or "active" in lower else None
            severity_filter = "high" if "high" in lower else None
            tools_used.append("search_alerts")
            a_res = self.tools.search_alerts(
                db, status=status_filter, severity=severity_filter, location=matched_zone
            )
            evidence["alerts"] = a_res["alerts"]
            for a in a_res["alerts"]:
                frame_ids.extend(a.get("frame_ids", []))
                event_ids.extend(a.get("event_ids", []))

        # 4. Location-specific query
        elif matched_zone:
            tools_used.append("get_location_activity")
            loc_res = self.tools.get_location_activity(db, matched_zone)
            evidence["location_activity"] = loc_res
            evidence["frames"] = loc_res["frames"]
            evidence["events"] = loc_res["events"]
            evidence["alerts"] = loc_res["alerts"]
            frame_ids.extend(f["frame_id"] for f in loc_res["frames"])
            event_ids.extend(e["event_id"] for e in loc_res["events"])

        # 5. Person query
        elif any(k in lower for k in ("person", "people", "anyone", "someone")):
            tools_used.append("search_frames")
            f_res = self.tools.search_frames(db, object_type="person", zone=matched_zone)
            evidence["frames"] = f_res["frames"]
            frame_ids.extend(f["frame_id"] for f in f_res["frames"])

            tools_used.append("search_events")
            e_res = self.tools.search_events(db, event_type="person_activity", zone=matched_zone)
            evidence["events"] = e_res["events"]
            event_ids.extend(e["event_id"] for e in e_res["events"])

        # 6. Daily summary / today / timeline
        elif any(k in lower for k in ("summary", "summarize", "today", "happened", "timeline")):
            tools_used.append("get_daily_summary")
            summary = self.tools.get_daily_summary(db)
            evidence["daily_summary"] = summary
            event_ids.extend(summary.get("supporting_event_ids", []))

            tools_used.append("get_event_timeline")
            tl = self.tools.get_event_timeline(db)
            evidence["events"] = tl["events"]
            for e in tl["events"]:
                frame_ids.extend(e.get("supporting_frame_ids", []))

        # 7. General fallback search
        else:
            tools_used.append("search_frames")
            f_res = self.tools.search_frames(db, q=query)
            evidence["frames"] = f_res["frames"]
            frame_ids.extend(f["frame_id"] for f in f_res["frames"])

            tools_used.append("search_events")
            e_res = self.tools.search_events(db, q=query)
            evidence["events"] = e_res["events"]
            event_ids.extend(e["event_id"] for e in e_res["events"])

        return (
            list(dict.fromkeys(tools_used)),
            evidence,
            list(dict.fromkeys(frame_ids)),
            list(dict.fromkeys(event_ids)),
        )

    async def _synthesize_response(
        self,
        query: str,
        tools_used: list[str],
        evidence: dict[str, Any],
        frame_ids: list[str],
        event_ids: list[str],
    ) -> tuple[str, bool]:
        settings = get_settings()
        deterministic_answer = self._deterministic_synthesis(query, evidence, frame_ids, event_ids)

        # If no LLM configured, return deterministic grounded answer
        has_key = (
            (settings.ai_provider == "openai" and settings.openai_api_key)
            or (settings.ai_provider == "anthropic" and settings.anthropic_api_key)
            or (settings.ai_provider == "groq" and settings.groq_api_key)
        )
        if settings.ai_provider == "deterministic" or not has_key:
            return deterministic_answer, False

        # Optional LLM synthesis strictly grounded in retrieved evidence
        try:
            prompt = (
                "You are a security analyst assistant. Answer ONLY using the provided JSON evidence. "
                "Cite supporting frame_id and timestamps. If evidence is empty, state 'No matching records found.'\n"
                f"Question: {query}\nEvidence: {evidence}"
            )
            async with httpx.AsyncClient(timeout=httpx.Timeout(settings.ai_timeout_seconds)) as client:
                if settings.ai_provider in ("openai", "groq"):
                    url = (
                        "https://api.openai.com/v1/chat/completions"
                        if settings.ai_provider == "openai"
                        else "https://api.groq.com/openai/v1/chat/completions"
                    )
                    key = (
                        settings.openai_api_key
                        if settings.ai_provider == "openai"
                        else settings.groq_api_key
                    )
                    resp = await client.post(
                        url,
                        headers={"Authorization": f"Bearer {key}"},
                        json={
                            "model": settings.ai_model,
                            "temperature": 0.1,
                            "messages": [{"role": "user", "content": prompt}],
                        },
                    )
                    resp.raise_for_status()
                    return resp.json()["choices"][0]["message"]["content"], True
        except Exception as exc:
            logger.warning("Assistant LLM synthesis failed; using deterministic synthesis: %s", exc)

        return deterministic_answer, False

    @staticmethod
    def _deterministic_synthesis(
        query: str,
        evidence: dict[str, Any],
        frame_ids: list[str],
        event_ids: list[str],
    ) -> str:
        if "simulation_status" in evidence:
            st = evidence["simulation_status"]
            return (
                f"Simulation status is '{st['status']}'"
                + (
                    f" running scenario '{st['scenario_name']}' "
                    f"({st['current_frame_index']}/{st['total_frames']} frames processed)."
                    if st.get("scenario_name")
                    else "."
                )
            )

        if "daily_summary" in evidence:
            ds = evidence["daily_summary"]
            if not ds.get("sufficient_data"):
                return ds["narrative_summary"]
            return ds["narrative_summary"]

        parts: list[str] = []

        if "vehicle_activity" in evidence:
            va = evidence["vehicle_activity"]
            count = va["total_unique_vehicles"]
            if count == 0:
                parts.append("No matching vehicle records found in the database.")
            else:
                veh_lines = [
                    f"- {v['entity_key']} ({v['observation_count']} observations across {', '.join(v['zones_visited'])})"
                    for v in va["vehicles"]
                ]
                parts.append(f"Found {count} unique vehicle(s) in surveillance records:\n" + "\n".join(veh_lines))

        if "alerts" in evidence:
            alerts = evidence["alerts"]
            if not alerts:
                parts.append("No matching security alerts found.")
            else:
                lines = [
                    f"- [{a['severity'].upper()} | {a['status']}] {a['title']} at {a['location']} "
                    f"({a['triggered_at']}) — Frames: {', '.join(a['frame_ids'])}"
                    for a in alerts[:5]
                ]
                parts.append(f"Found {len(alerts)} alert(s):\n" + "\n".join(lines))

        if "frames" in evidence and "vehicle_activity" not in evidence:
            frames = evidence["frames"]
            if frames:
                lines = [
                    f"- {f['frame_id']} ({f['timestamp']}, {f['zone']}): {f['description']}"
                    for f in frames[:5]
                ]
                parts.append(f"Found {len(frames)} matching frame(s):\n" + "\n".join(lines))

        if "events" in evidence and not parts:
            events = evidence["events"]
            if events:
                lines = [f"- {e['event_id']}: {e['summary']}" for e in events[:5]]
                parts.append(f"Found {len(events)} correlated event(s):\n" + "\n".join(lines))

        if not parts:
            return "No matching records found for your query."

        if frame_ids:
            parts.append(f"Supporting frames: {', '.join(frame_ids[:10])}")
        return "\n\n".join(parts)

    def get_history(self, db: Session, session_id: str = "default", limit: int = 50) -> list[AssistantMessage]:
        return list(
            db.scalars(
                select(AssistantMessage)
                .where(AssistantMessage.session_id == session_id)
                .order_by(AssistantMessage.created_at.asc())
                .limit(limit)
            ).all()
        )
