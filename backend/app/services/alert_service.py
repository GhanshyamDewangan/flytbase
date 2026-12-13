from datetime import datetime, timezone

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.exceptions import ConflictError, NotFoundError
from app.models.intelligence import Alert, AlertRule
from app.schemas.surveillance import AlertOut, AlertRuleOut, AlertRuleUpdate


class AlertService:
    """Manage security alerts and configurable alert rules."""

    def list_alerts(
        self,
        db: Session,
        *,
        limit: int = 20,
        offset: int = 0,
        severity: str | None = None,
        status: str | None = None,
        location: str | None = None,
    ) -> tuple[list[AlertOut], int]:
        stmt = select(Alert)
        if severity:
            stmt = stmt.where(Alert.severity == severity)
        if status:
            stmt = stmt.where(Alert.status == status)
        if location:
            stmt = stmt.where(Alert.location.ilike(f"%{location}%"))

        total = db.scalar(select(func.count()).select_from(stmt.subquery())) or 0
        rows = db.scalars(
            stmt.order_by(Alert.triggered_at.desc()).offset(offset).limit(limit)
        ).all()
        return [self._to_out(r) for r in rows], total

    def get_alert(self, db: Session, alert_id: str) -> AlertOut:
        alert = db.get(Alert, alert_id)
        if alert is None:
            raise NotFoundError("Alert", alert_id)
        return self._to_out(alert)

    def acknowledge_alert(self, db: Session, alert_id: str) -> AlertOut:
        alert = db.get(Alert, alert_id)
        if alert is None:
            raise NotFoundError("Alert", alert_id)
        if alert.status == "resolved":
            raise ConflictError("Resolved alerts cannot be reverted to acknowledged.")
        alert.status = "acknowledged"
        alert.acknowledged_at = alert.acknowledged_at or datetime.now(timezone.utc)
        db.commit()
        db.refresh(alert)
        return self._to_out(alert)

    def resolve_alert(self, db: Session, alert_id: str) -> AlertOut:
        alert = db.get(Alert, alert_id)
        if alert is None:
            raise NotFoundError("Alert", alert_id)
        now = datetime.now(timezone.utc)
        alert.status = "resolved"
        alert.acknowledged_at = alert.acknowledged_at or now
        alert.resolved_at = alert.resolved_at or now
        db.commit()
        db.refresh(alert)
        return self._to_out(alert)

    def list_rules(self, db: Session) -> list[AlertRuleOut]:
        rules = db.scalars(select(AlertRule).order_by(AlertRule.rule_id)).all()
        return [
            AlertRuleOut(
                rule_id=r.rule_id,
                name=r.name,
                description=r.description,
                rule_type=r.rule_type,
                severity=r.severity,
                enabled=r.enabled,
                parameters=r.parameters or {},
            )
            for r in rules
        ]

    def update_rule(self, db: Session, rule_id: str, payload: AlertRuleUpdate) -> AlertRuleOut:
        rule = db.get(AlertRule, rule_id)
        if rule is None:
            raise NotFoundError("AlertRule", rule_id)
        if payload.enabled is not None:
            rule.enabled = payload.enabled
        if payload.severity is not None:
            rule.severity = payload.severity
        if payload.parameters is not None:
            merged = dict(rule.parameters or {})
            merged.update(payload.parameters)
            rule.parameters = merged
        db.commit()
        db.refresh(rule)
        return AlertRuleOut(
            rule_id=rule.rule_id,
            name=rule.name,
            description=rule.description,
            rule_type=rule.rule_type,
            severity=rule.severity,
            enabled=rule.enabled,
            parameters=rule.parameters or {},
        )

    @staticmethod
    def _to_out(r: Alert) -> AlertOut:
        return AlertOut(
            alert_id=r.alert_id,
            rule_id=r.rule_id,
            title=r.title,
            description=r.description,
            severity=r.severity,
            status=r.status,
            location=r.location,
            reason=r.reason,
            related_event_ids=r.related_event_ids or [],
            supporting_frame_ids=r.supporting_frame_ids or [],
            triggered_at=r.triggered_at,
            acknowledged_at=r.acknowledged_at,
            resolved_at=r.resolved_at,
        )
