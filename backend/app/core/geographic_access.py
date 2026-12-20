from fastapi import HTTPException
from sqlalchemy import and_, or_, func
from sqlalchemy.orm import Query

from app.modules.users.geographic_scope import UserGeographicScope


def role_name(user) -> str:
    return user.role.name.upper() if user and user.role else ""


def apply_geographic_scope(query: Query, model, db, user):
    """Fail-closed geographical filter for Regional Managers and scoped Employees."""
    role = role_name(user)
    if role != "REGIONAL_MANAGER":
        return query

    scopes = db.query(UserGeographicScope).filter(
        UserGeographicScope.user_id == user.id
    ).all()
    if not scopes:
        return query.filter(model.id == -1)

    alternatives = []
    for scope in scopes:
        conditions = []
        for field in ("country", "state", "district", "city"):
            value = getattr(scope, field)
            if value:
                column = getattr(model, field, None)
                if column is None:
                    conditions = []
                    break
                conditions.append(func.lower(column) == value.strip().lower())
        # An empty geographical scope is never treated as organization-wide access.
        if conditions:
            alternatives.append(and_(*conditions))

    if not alternatives:
        return query.filter(model.id == -1)
    return query.filter(or_(*alternatives))


def ensure_geographic_access(db, model, record, user):
    role = role_name(user)
    if role != "REGIONAL_MANAGER":
        return
    query = db.query(model).filter(model.id == record.id)
    query = apply_geographic_scope(query, model, db, user)
    if query.first() is None:
        raise HTTPException(status_code=404, detail="Record not found.")


def ensure_location_access(db, user, *, country=None, state=None, district=None, city=None):
    """Validate a proposed institution location before it is persisted."""
    if role_name(user) != "REGIONAL_MANAGER":
        return
    scopes = db.query(UserGeographicScope).filter(UserGeographicScope.user_id == user.id).all()
    for scope in scopes:
        matches = True
        for field, value in (("country", country), ("state", state), ("district", district), ("city", city)):
            expected = getattr(scope, field)
            if expected and (not value or expected.strip().casefold() != value.strip().casefold()):
                matches = False
                break
        if matches and any((scope.country, scope.state, scope.district, scope.city)):
            return
    raise HTTPException(status_code=403, detail="The requested location is outside your assigned geographical scope.")
