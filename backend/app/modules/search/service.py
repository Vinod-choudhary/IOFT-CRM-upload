from collections import defaultdict
from urllib.parse import quote

from fastapi import HTTPException
from sqlalchemy import or_
from sqlalchemy.orm import Session

from app.modules.collaborations.college_engagement import CollegeEngagement
from app.modules.collaborations.school_partnership import SchoolPartnership
from app.modules.institutions.contact import InstitutionContact
from app.modules.institutions.institution import Institution
from app.modules.leads import service as leads_service
from app.modules.search.schemas import GlobalSearchResponse, SearchGroup, SearchResult
from app.modules.trainers.trainer import Trainer
from app.modules.trainers.trainer_skill import TrainerSkill
from app.modules.training import service as training_service
from app.modules.training.batch import Batch
from app.modules.training.training_program import TrainingProgram
from app.modules.users.user import User
from app.core.geographic_access import apply_geographic_scope


GROUP_LABELS = {
    "institutions": "Institutions",
    "contacts": "Institution contacts",
    "leads": "Leads",
    "trainers": "Trainers",
    "training_programs": "Training programs",
    "batches": "Batches",
    "collaborations": "Collaborations",
}

# Keep search categories aligned with authenticated frontend routes as well
# as the backend read permissions. Results must have a usable destination.
ROLE_CATEGORIES = {
    "ADMIN": set(GROUP_LABELS),
    "MANAGEMENT": set(GROUP_LABELS),
    "EMPLOYEE": {"institutions", "contacts", "leads"},
    "REGIONAL_MANAGER": {
        "institutions",
        "contacts",
        "leads",
        "training_programs",
        "batches",
        "collaborations",
    },
    "TRAINER_COORDINATOR": {
        "institutions",
        "contacts",
        "trainers",
        "training_programs",
        "batches",
        "collaborations",
    },
    "TRAINER": {"training_programs", "batches"},
}


def _result(
    entity_type: str,
    record_id: int,
    label: str,
    description: str | None,
    href: str,
) -> SearchResult:
    return SearchResult(
        entity_type=entity_type,
        id=record_id,
        label=label,
        description=description or None,
        href=href,
    )


def _visible_institution_filter(query):
    return query.filter(
        Institution.archived_at.is_(None),
        Institution.status != "ARCHIVED",
    )


def global_search(
    db: Session,
    query_text: str,
    limit: int,
    current_user: User,
) -> GlobalSearchResponse:
    term = query_text.strip()
    if len(term) < 2:
        raise HTTPException(
            status_code=422,
            detail="Search query must contain at least 2 non-space characters.",
        )

    role_name = str(
        getattr(getattr(current_user, "role", None), "name", "") or ""
    ).strip().upper()
    categories = ROLE_CATEGORIES.get(role_name, set())
    pattern = f"%{term}%"
    group_results: dict[str, list[SearchResult]] = {}

    if "institutions" in categories:
        institution_query = _visible_institution_filter(db.query(Institution))
        institution_query = apply_geographic_scope(
            institution_query, Institution, db, current_user
        )
        institutions = (
            institution_query
            .filter(
                or_(
                    Institution.name.ilike(pattern),
                    Institution.official_name.ilike(pattern),
                    Institution.official_email.ilike(pattern),
                    Institution.phone.ilike(pattern),
                    Institution.alternate_phone.ilike(pattern),
                    Institution.city.ilike(pattern),
                    Institution.district.ilike(pattern),
                    Institution.state.ilike(pattern),
                    Institution.country.ilike(pattern),
                    Institution.locality.ilike(pattern),
                    Institution.address.ilike(pattern),
                    Institution.pincode.ilike(pattern),
                )
            )
            .order_by(Institution.name, Institution.id)
            .limit(limit)
            .all()
        )
        group_results["institutions"] = [
            _result(
                "institution",
                institution.id,
                institution.name,
                " · ".join(
                    part
                    for part in (
                        institution.institution_type.title(),
                        institution.city,
                    )
                    if part
                ),
                f"/institutions?institutionId={institution.id}",
            )
            for institution in institutions
        ]

    if "contacts" in categories:
        contact_query = (
            db.query(InstitutionContact, Institution)
            .join(
                Institution,
                Institution.id == InstitutionContact.institution_id,
            )
        )
        contact_query = apply_geographic_scope(
            contact_query, Institution, db, current_user
        )
        contacts = (
            contact_query
            .filter(
                InstitutionContact.archived_at.is_(None),
                Institution.archived_at.is_(None),
                Institution.status != "ARCHIVED",
                or_(
                    InstitutionContact.full_name.ilike(pattern),
                    InstitutionContact.designation.ilike(pattern),
                    InstitutionContact.email.ilike(pattern),
                    InstitutionContact.phone.ilike(pattern),
                ),
            )
            .order_by(InstitutionContact.full_name, InstitutionContact.id)
            .limit(limit)
            .all()
        )
        group_results["contacts"] = [
            _result(
                "contact",
                contact.id,
                contact.full_name,
                " · ".join(
                    part
                    for part in (
                        contact.designation,
                        institution.name,
                        contact.phone,
                        contact.email,
                    )
                    if part
                ),
                (
                    f"/institutions?institutionId={institution.id}"
                    f"&contactId={contact.id}"
                    f"&contactName={quote(contact.full_name)}"
                ),
            )
            for contact, institution in contacts
        ]

    if "leads" in categories:
        lead_response = leads_service.list_leads(
            skip=0,
            limit=limit,
            search=term,
            current_user=current_user,
            db=db,
        )
        group_results["leads"] = [
            _result(
                "lead",
                lead.id,
                lead.lead_name,
                " · ".join(
                    part
                    for part in (
                        lead.institution_name,
                        lead.contact_person,
                        lead.email,
                        lead.contact_number,
                    )
                    if part
                ),
                f"/leads?leadId={lead.id}",
            )
            for lead in lead_response["leads"]
        ]

    if "trainers" in categories:
        matching_skill_ids = db.query(TrainerSkill.trainer_id).filter(
            TrainerSkill.skill_name.ilike(pattern)
        )
        trainers = (
            db.query(Trainer)
            .filter(
                or_(
                    Trainer.full_name.ilike(pattern),
                    Trainer.email.ilike(pattern),
                    Trainer.phone.ilike(pattern),
                    Trainer.id.in_(matching_skill_ids),
                )
            )
            .order_by(Trainer.full_name, Trainer.id)
            .limit(limit)
            .all()
        )
        trainer_ids = [trainer.id for trainer in trainers]
        skill_names: dict[int, list[str]] = defaultdict(list)
        if trainer_ids:
            for trainer_id, skill_name in (
                db.query(TrainerSkill.trainer_id, TrainerSkill.skill_name)
                .filter(TrainerSkill.trainer_id.in_(trainer_ids))
                .order_by(TrainerSkill.skill_name)
                .all()
            ):
                skill_names[trainer_id].append(skill_name)

        group_results["trainers"] = [
            _result(
                "trainer",
                trainer.id,
                trainer.full_name,
                " · ".join(
                    part
                    for part in (
                        trainer.email,
                        trainer.phone,
                        ", ".join(skill_names[trainer.id]),
                    )
                    if part
                ),
                f"/trainers?trainerId={trainer.id}",
            )
            for trainer in trainers
        ]

    if "training_programs" in categories:
        program_query = training_service._scope_program_query(
            db,
            db.query(TrainingProgram),
            current_user,
        )
        programs = (
            program_query.outerjoin(
                Institution,
                Institution.id == TrainingProgram.institution_id,
            )
            .filter(
                or_(
                    TrainingProgram.institution_id.is_(None),
                    (
                        Institution.archived_at.is_(None)
                        & (Institution.status != "ARCHIVED")
                    ),
                ),
                or_(
                    TrainingProgram.program_name.ilike(pattern),
                    TrainingProgram.description.ilike(pattern),
                    TrainingProgram.program_code.ilike(pattern),
                ),
            )
            .order_by(TrainingProgram.program_name, TrainingProgram.id)
            .limit(limit)
            .all()
        )
        group_results["training_programs"] = [
            _result(
                "training_program",
                program.id,
                program.program_name,
                " · ".join(
                    part
                    for part in (program.program_code, program.program_status)
                    if part
                ),
                f"/training-programs?programId={program.id}",
            )
            for program in programs
        ]

    if "batches" in categories:
        batch_query = training_service._scope_batch_query(
            db,
            db.query(Batch, TrainingProgram),
            current_user,
        )
        batches = (
            batch_query.join(
                TrainingProgram,
                TrainingProgram.id == Batch.training_program_id,
            )
            .outerjoin(
                Institution,
                Institution.id == TrainingProgram.institution_id,
            )
            .filter(
                or_(
                    TrainingProgram.institution_id.is_(None),
                    (
                        Institution.archived_at.is_(None)
                        & (Institution.status != "ARCHIVED")
                    ),
                ),
                or_(
                    Batch.batch_name.ilike(pattern),
                    Batch.batch_code.ilike(pattern),
                    Batch.location.ilike(pattern),
                    TrainingProgram.program_name.ilike(pattern),
                ),
            )
            .order_by(Batch.batch_name, Batch.id)
            .limit(limit)
            .all()
        )
        group_results["batches"] = [
            _result(
                "batch",
                batch.id,
                batch.batch_name,
                " · ".join(
                    part
                    for part in (
                        program.program_name,
                        batch.batch_code,
                        batch.batch_status,
                    )
                    if part
                ),
                f"/training-programs?batchId={batch.id}",
            )
            for batch, program in batches
        ]

    if "collaborations" in categories:
        school_query = (
            db.query(SchoolPartnership, Institution)
            .join(
                Institution,
                Institution.id == SchoolPartnership.institution_id,
            )
        )
        school_query = apply_geographic_scope(
            school_query, Institution, db, current_user
        )
        school_partnerships = (
            school_query
            .filter(
                Institution.archived_at.is_(None),
                Institution.status != "ARCHIVED",
                or_(
                    SchoolPartnership.partnership_name.ilike(pattern),
                    SchoolPartnership.academic_year.ilike(pattern),
                    SchoolPartnership.description.ilike(pattern),
                    Institution.name.ilike(pattern),
                ),
            )
            .order_by(
                SchoolPartnership.partnership_name,
                SchoolPartnership.id,
            )
            .limit(limit)
            .all()
        )
        college_query = (
            db.query(CollegeEngagement, Institution)
            .join(
                Institution,
                Institution.id == CollegeEngagement.institution_id,
            )
        )
        college_query = apply_geographic_scope(
            college_query, Institution, db, current_user
        )
        college_engagements = (
            college_query
            .filter(
                Institution.archived_at.is_(None),
                Institution.status != "ARCHIVED",
                or_(
                    CollegeEngagement.engagement_name.ilike(pattern),
                    CollegeEngagement.engagement_type.ilike(pattern),
                    CollegeEngagement.academic_year.ilike(pattern),
                    CollegeEngagement.description.ilike(pattern),
                    Institution.name.ilike(pattern),
                ),
            )
            .order_by(
                CollegeEngagement.engagement_name,
                CollegeEngagement.id,
            )
            .limit(limit)
            .all()
        )
        collaboration_results = [
            _result(
                "school_partnership",
                partnership.id,
                partnership.partnership_name,
                " · ".join(
                    part
                    for part in (
                        institution.name,
                        partnership.academic_year,
                        partnership.partnership_status,
                    )
                    if part
                ),
                (
                    "/collaborations?kind=school"
                    f"&recordId={partnership.id}"
                ),
            )
            for partnership, institution in school_partnerships
        ] + [
            _result(
                "college_engagement",
                engagement.id,
                engagement.engagement_name,
                " · ".join(
                    part
                    for part in (
                        institution.name,
                        engagement.engagement_type,
                        engagement.academic_year,
                        engagement.engagement_status,
                    )
                    if part
                ),
                (
                    "/collaborations?kind=college"
                    f"&recordId={engagement.id}"
                ),
            )
            for engagement, institution in college_engagements
        ]
        group_results["collaborations"] = collaboration_results[:limit]

    groups = [
        SearchGroup(key=key, label=GROUP_LABELS[key], results=results)
        for key, results in group_results.items()
        if results
    ]
    return GlobalSearchResponse(
        query=term,
        groups=groups,
        total=sum(len(group.results) for group in groups),
    )
