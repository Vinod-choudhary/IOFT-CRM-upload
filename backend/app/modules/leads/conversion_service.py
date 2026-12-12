import logging

from fastapi import HTTPException
from sqlalchemy import func
from sqlalchemy.exc import IntegrityError, SQLAlchemyError
from sqlalchemy.orm import Session

from app.modules.leads.lead import Lead
from app.modules.institutions.institution import Institution
from app.modules.institutions.contact import InstitutionContact
from app.modules.collaborations.school_partnership import SchoolPartnership
from app.modules.collaborations.college_engagement import CollegeEngagement
from app.modules.audit.service import audit_service


logger = logging.getLogger(__name__)


def convert_lead(db: Session, lead_id: int, data, current_user):
    """
    Atomically convert a PROPOSAL lead into an institution collaboration.
    All newly created records, lead linkage and audit log commit together.
    """

    lead = (
        db.query(Lead)
        .filter(Lead.id == lead_id)
        .with_for_update()
        .first()
    )

    if lead is None:
        raise HTTPException(status_code=404, detail="Lead not found.")

    if lead.lead_status == "CONVERTED":
        raise HTTPException(status_code=409, detail="This lead is already converted.")

    if lead.lead_status != "PROPOSAL":
        raise HTTPException(
            status_code=400,
            detail="Only leads in PROPOSAL status can be converted.",
        )

    # Employees may convert only leads assigned to themselves.
    role_name = (
        current_user.role.name.upper()
        if current_user is not None and current_user.role is not None
        else ""
    )
    if (
        role_name == "EMPLOYEE"
        and lead.assigned_employee_id != current_user.id
    ):
        raise HTTPException(status_code=404, detail="Lead not found.")

    if lead.institution_category != data.institution_category:
        raise HTTPException(
            status_code=400,
            detail="Conversion category must match the lead category.",
        )

    if data.conversion_date < lead.created_at.date():
        raise HTTPException(
            status_code=400,
            detail="Conversion date cannot be earlier than the lead creation date.",
        )

    try:
        # 1. Resolve existing institution or create a new one.
        if data.institution_id is not None:

            institution = (
                db.query(Institution)
                .filter(Institution.id == data.institution_id)
                .first()
            )

            if institution is None:
                raise HTTPException(
                    status_code=404,
                    detail="Selected institution not found.",
                )

            if institution.institution_type != data.institution_category:
                raise HTTPException(
                    status_code=400,
                    detail="Selected institution category does not match the lead.",
                )

            if not institution.is_active:
                raise HTTPException(
                    status_code=400,
                    detail="An inactive institution cannot receive a new collaboration.",
                )

        else:
            resolved_name = (
                data.institution_name or lead.institution_name or ""
            ).strip()

            resolved_city = data.city.strip() if data.city else None

            if not resolved_name:
                raise HTTPException(
                    status_code=400,
                    detail="Institution name is required.",
                )

            query = db.query(Institution).filter(
                func.lower(Institution.name) == resolved_name.lower(),
                Institution.institution_type == data.institution_category,
            )

            query = query.filter(
                Institution.city.is_(None)
                if resolved_city is None
                else func.lower(Institution.city) == resolved_city.lower()
            )

            institution = query.first()

            if institution is not None and not institution.is_active:
                raise HTTPException(
                    status_code=400,
                    detail="The matching institution exists but is inactive.",
                )

            if institution is None:
                institution = Institution(
                    name=resolved_name,
                    institution_type=data.institution_category,
                    city=resolved_city,
                    address=data.address,
                    state=data.state,
                    pincode=data.pincode,
                    is_active=True,
                )

                db.add(institution)
                db.flush()

        # 2. Resolve or create the institution contact.
        contact = None

        if lead.contact_person or lead.email or lead.contact_number:

            contacts_query = db.query(InstitutionContact).filter(
                InstitutionContact.institution_id == institution.id
            )

            if lead.email:
                contact = contacts_query.filter(
                    func.lower(InstitutionContact.email)
                    == str(lead.email).lower()
                ).first()

            if contact is None and lead.contact_person and lead.contact_number:
                contact = contacts_query.filter(
                    func.lower(InstitutionContact.full_name)
                    == lead.contact_person.lower(),
                    InstitutionContact.phone == lead.contact_number,
                ).first()

            if contact is None:
                contact = InstitutionContact(
                    institution_id=institution.id,
                    full_name=lead.contact_person or lead.lead_name,
                    email=str(lead.email) if lead.email else None,
                    phone=lead.contact_number,
                    is_primary=False,
                )

                db.add(contact)
                db.flush()

        # 3. Prevent duplicate active/planned collaborations for the
        # same institution and collaboration identity before creating one.
        if data.institution_category == "SCHOOL":
            duplicate = db.query(SchoolPartnership).filter(
                SchoolPartnership.institution_id == institution.id,
                func.lower(SchoolPartnership.partnership_name)
                == data.collaboration_name.strip().lower(),
                SchoolPartnership.academic_year == data.academic_year,
                SchoolPartnership.is_active.is_(True),
                SchoolPartnership.partnership_status.in_(
                    ("ACTIVE", "PAUSED")
                ),
            ).first()
            if duplicate:
                raise HTTPException(
                    status_code=409,
                    detail=(
                        "An active or paused school partnership with this "
                        "name and academic year already exists."
                    ),
                )

            collaboration = SchoolPartnership(
                institution_id=institution.id,
                partnership_name=data.collaboration_name,
                start_date=data.start_date,
                end_date=data.end_date,
                partnership_status="ACTIVE",
                academic_year=data.academic_year,
                description=data.description or data.remarks,
                is_active=True,
                created_by_id=current_user.id,
            )

            entity_type = "SchoolPartnership"
            action = "LEAD_CONVERTED_TO_SCHOOL_PARTNERSHIP"

        else:
            duplicate = db.query(CollegeEngagement).filter(
                CollegeEngagement.institution_id == institution.id,
                func.lower(CollegeEngagement.engagement_name)
                == data.collaboration_name.strip().lower(),
                CollegeEngagement.engagement_type == data.engagement_type,
                CollegeEngagement.academic_year == data.academic_year,
                CollegeEngagement.is_active.is_(True),
                CollegeEngagement.engagement_status.in_(
                    ("PLANNED", "ACTIVE")
                ),
            ).first()
            if duplicate:
                raise HTTPException(
                    status_code=409,
                    detail=(
                        "An active or planned college engagement with this "
                        "name, type and academic year already exists."
                    ),
                )

            collaboration = CollegeEngagement(
                institution_id=institution.id,
                engagement_name=data.collaboration_name,
                engagement_type=data.engagement_type,
                start_date=data.start_date,
                end_date=data.end_date,
                engagement_status="PLANNED",
                academic_year=data.academic_year,
                description=data.description or data.remarks,
                is_active=True,
                created_by_id=current_user.id,
            )

            entity_type = "CollegeEngagement"
            action = "LEAD_CONVERTED_TO_COLLEGE_ENGAGEMENT"

        db.add(collaboration)
        db.flush()

        # 4. Update the lead.
        old_values = {
            "lead_status": lead.lead_status,
            "institution_id": lead.institution_id,
            "institution_name": lead.institution_name,
        }

        lead.institution_id = institution.id
        lead.institution_name = None
        lead.conversion_date = data.conversion_date
        lead.lead_status = "CONVERTED"

        if data.remarks:
            lead.remarks = (
                f"{lead.remarks}\n{data.remarks}".strip()
                if lead.remarks
                else data.remarks
            )

        # 5. Create audit record in the same transaction.
        audit_service.create_log(
            db,
            actor_id=current_user.id,
            action=action,
            module_name="Lead Management",
            entity_type="Lead",
            entity_id=lead.id,
            description=(
                f"Lead {lead.id} converted to "
                f"{entity_type} {collaboration.id}."
            ),
            old_values=old_values,
            new_values={
                "lead_status": "CONVERTED",
                "institution_id": institution.id,
                "collaboration_type": entity_type,
                "collaboration_id": collaboration.id,
                "contact_id": contact.id if contact else None,
                "conversion_date": data.conversion_date.isoformat(),
            },
            commit=False,
        )

        # 6. Commit everything atomically.
        db.commit()

        db.refresh(lead)
        db.refresh(institution)
        db.refresh(collaboration)

        return {
            "message": "Lead converted successfully.",
            "lead": lead,
            "institution_id": institution.id,
            "contact_id": contact.id if contact else None,
            "collaboration_type": entity_type,
            "collaboration_id": collaboration.id,
        }

    except HTTPException:
        db.rollback()
        raise

    except IntegrityError as exc:
        db.rollback()

        # Temporary diagnostic logging.
        logger.error(
            "LEAD CONVERSION INTEGRITY ERROR: %s",
            str(exc.orig),
        )

        raise HTTPException(
            status_code=409,
            detail="Conversion conflicts with existing database data.",
        )

    except SQLAlchemyError:
        db.rollback()
        logger.exception("LEAD CONVERSION DATABASE ERROR")

        raise HTTPException(
            status_code=500,
            detail="Unable to complete lead conversion.",
        )

    except Exception:
        db.rollback()
        logger.exception("UNEXPECTED LEAD CONVERSION ERROR")
        raise