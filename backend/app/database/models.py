# Users
from app.modules.users.role import Role
from app.modules.users.user import User

# Institutions
from app.modules.institutions.institution import Institution
from app.modules.institutions.contact import InstitutionContact

# Leads
from app.modules.leads.lead import Lead
from app.modules.leads.follow_up import FollowUp

# Trainers
from app.modules.trainers.trainer import Trainer
from app.modules.trainers.trainer_skill import TrainerSkill
from app.modules.trainers.trainer_availability import TrainerAvailability

# Collaborations
from app.modules.collaborations.school_partnership import SchoolPartnership
from app.modules.collaborations.college_engagement import CollegeEngagement

# Training
from app.modules.training.training_program import TrainingProgram
from app.modules.training.batch import Batch
from app.modules.training.training_session import TrainingSession
from app.modules.training.trainer_assignment import TrainerAssignment

# Audit and Activity Tracking
from app.modules.audit.models import AuditLog

# Notifications
from app.modules.notifications.models import Notification

# Authentication and JWT Revocation
from app.modules.auth.token_revocation import RevokedToken

# Institution Details
from app.modules.institutions.school_details import SchoolDetails
from app.modules.institutions.college_details import CollegeDetails


__all__ = [
    "Role",
    "User",
    "Institution",
    "InstitutionContact",
    "Lead",
    "FollowUp",
    "Trainer",
    "TrainerSkill",
    "TrainerAvailability",
    "SchoolPartnership",
    "CollegeEngagement",
    "TrainingProgram",
    "Batch",
    "TrainingSession",
    "TrainerAssignment",
    "AuditLog",
    "Notification",
    "RevokedToken",
    "SchoolDetails",
    "CollegeDetails"
]