from fastapi import APIRouter, Depends, status
from sqlalchemy.orm import Session

from app.core.dependencies import require_roles
from app.database.session import get_db
from app.database.models import User
from app.modules.leads.schemas import LeadResponse
from app.modules.leads.conversion_schemas import LeadConversionRequest
from app.modules.leads.conversion_service import convert_lead

router = APIRouter(prefix="/leads", tags=["Lead Conversion"])

@router.post(
    "/{lead_id}/convert",
    status_code=status.HTTP_200_OK,
    dependencies=[Depends(require_roles("ADMIN", "MANAGEMENT", "EMPLOYEE"))],
)
def convert_lead_endpoint(
    lead_id: int,
    data: LeadConversionRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("ADMIN", "MANAGEMENT", "EMPLOYEE")),
):
    result = convert_lead(db, lead_id, data, current_user)
    return {
        "message": result["message"],
        "lead": LeadResponse.model_validate(result["lead"]),
        "institution_id": result["institution_id"],
        "contact_id": result["contact_id"],
        "collaboration_type": result["collaboration_type"],
        "collaboration_id": result["collaboration_id"],
    }
