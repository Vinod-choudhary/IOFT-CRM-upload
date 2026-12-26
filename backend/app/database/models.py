# ============================================================
# USERS
# ============================================================
from app.modules.users.role import Role
from app.modules.users.user import User
from app.modules.users.geographic_scope import UserGeographicScope

# ============================================================
# INSTITUTIONS
# ============================================================
from app.modules.institutions.institution import Institution
from app.modules.institutions.contact import InstitutionContact
from app.modules.institutions.school_details import SchoolDetails
from app.modules.institutions.college_details import CollegeDetails

# ============================================================
# LEADS
# ============================================================
from app.modules.leads.lead import Lead
from app.modules.leads.follow_up import FollowUp

# ============================================================
# TRAINERS
# ============================================================
from app.modules.trainers.trainer import Trainer
from app.modules.trainers.trainer_skill import TrainerSkill
from app.modules.trainers.trainer_availability import TrainerAvailability
from app.modules.trainers.trainer_qualification import TrainerQualification
from app.modules.trainers.trainer_document import TrainerDocument
from app.modules.trainers.identity_request import TrainerIdentityRequest
from app.modules.trainers.identity_otp_send import TrainerIdentityOTPSend

# ============================================================
# COLLABORATIONS
# ============================================================
from app.modules.collaborations.school_partnership import SchoolPartnership
from app.modules.collaborations.school_partnership_academic_year import SchoolPartnershipAcademicYear
from app.modules.collaborations.college_engagement import CollegeEngagement

# ============================================================
# TRAINING
# ============================================================
from app.modules.training.training_program import TrainingProgram
from app.modules.training.batch import Batch
from app.modules.training.training_session import TrainingSession
from app.modules.training.trainer_assignment import TrainerAssignment
from app.modules.training.attendance import TrainingAttendance

# ============================================================
# DOCUMENT MANAGEMENT
# ============================================================
from app.modules.documents.model import CRMDocument
from app.modules.documents.version_model import CRMDocumentVersion

# ============================================================
# AUDIT AND NOTIFICATIONS
# ============================================================
from app.modules.audit.models import AuditLog
from app.modules.notifications.models import Notification
from app.modules.notifications.preferences import NotificationPreference

# ============================================================
# AUTHENTICATION
# ============================================================
from app.modules.auth.token_revocation import RevokedToken
from app.modules.auth.password_reset_request import PasswordResetRequest

# ============================================================
# EMAIL OUTBOX
# ============================================================
from app.modules.notifications.models import Notification
from app.modules.notifications.email_outbox import EmailOutbox


# ============================================================
# MODEL REGISTRY
# ============================================================
__all__ = [
    # Users
    "Role",
    "User",
    "UserGeographicScope",

    # Institutions
    "Institution",
    "InstitutionContact",
    "SchoolDetails",
    "CollegeDetails",

    # Leads
    "Lead",
    "FollowUp",

    # Trainers
    "Trainer",
    "TrainerSkill",
    "TrainerAvailability",
    "TrainerQualification",
    "TrainerDocument",
    "TrainerIdentityRequest",
    "TrainerIdentityOTPSend",

    # Collaborations
    "SchoolPartnership",
    "SchoolPartnershipAcademicYear",
    "CollegeEngagement",

    # Training
    "TrainingProgram",
    "Batch",
    "TrainingSession",
    "TrainerAssignment",
    "TrainingAttendance",

    # Documents
    "CRMDocument",
    "CRMDocumentVersion",

    # Audit
    "AuditLog",

    # Notifications
    "Notification",
    "NotificationPreference",

    # Authentication
    "RevokedToken",
    "PasswordResetRequest",

    # Email Outbox
    "EmailOutbox",
    "AgreementTemplate",
    "Agreement",
    "AgreementEvent",
    "AgreementAcceptance",
]

# AGREEMENT MANAGEMENT
from app.modules.agreements.models import AgreementTemplate, Agreement, AgreementEvent, AgreementAcceptance
