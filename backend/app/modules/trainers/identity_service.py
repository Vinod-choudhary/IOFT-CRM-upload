import hashlib
import hmac
import secrets

from datetime import datetime, timedelta, timezone

from fastapi import HTTPException, status
from sqlalchemy import func
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.config import settings
from app.modules.notifications.email_outbox_service import enqueue_email

from app.modules.trainers.trainer import Trainer
from app.modules.trainers.identity_request import TrainerIdentityRequest
from app.modules.trainers.identity_otp_send import TrainerIdentityOTPSend

from app.modules.users.user import User

from app.modules.audit.service import audit_service
from app.modules.notifications.service import notification_service


# ============================================================
# OTP CONFIGURATION
# ============================================================

OTP_EXPIRY_MINUTES = 10
OTP_RESEND_COOLDOWN_SECONDS = 60
OTP_MAX_ATTEMPTS = 5
OTP_MAX_SENDS_PER_HOUR = 3


# ============================================================
# COMMON HELPERS
# ============================================================

def utc_now() -> datetime:
    return datetime.now(timezone.utc)


def normalize_email(email: str) -> str:
    return email.strip().lower()


def hash_otp(otp: str) -> str:
    return hmac.new(
        settings.SECRET_KEY.encode("utf-8"),
        otp.encode("utf-8"),
        hashlib.sha256,
    ).hexdigest()


def generate_otp() -> str:
    return f"{secrets.randbelow(1_000_000):06d}"


def get_identity_request(
    db: Session,
    request_id: int,
    *,
    lock: bool = False,
) -> TrainerIdentityRequest:

    query = db.query(TrainerIdentityRequest).filter(
        TrainerIdentityRequest.id == request_id
    )

    if lock:
        query = query.with_for_update()

    identity_request = query.first()

    if identity_request is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Identity request not found.",
        )

    return identity_request


def check_pending_request(
    identity_request: TrainerIdentityRequest,
) -> None:

    if identity_request.status != "PENDING":
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="This identity request is no longer pending.",
        )


# ============================================================
# EMAIL UNIQUENESS
# ============================================================

def check_email_availability(
    db: Session,
    email: str,
    trainer_id: int,
) -> None:

    normalized_email = normalize_email(email)

    trainer = db.query(Trainer).filter(
        func.lower(Trainer.email) == normalized_email,
        Trainer.id != trainer_id,
    ).first()

    if trainer:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="This email is already registered to another trainer.",
        )

    current_trainer = db.query(Trainer).filter(
        Trainer.id == trainer_id
    ).first()

    if current_trainer is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Trainer not found.",
        )

    linked_user_id = current_trainer.user_id

    user_query = db.query(User).filter(
        func.lower(User.email) == normalized_email
    )

    if linked_user_id is not None:
        user_query = user_query.filter(
            User.id != linked_user_id
        )

    if user_query.first():
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="This email is already registered to another CRM user.",
        )


# ============================================================
# OTP RATE LIMIT
# ============================================================

def check_otp_rate_limit(
    db: Session,
    identity_request: TrainerIdentityRequest,
) -> None:

    now = utc_now()

    if identity_request.otp_sent_at:

        last_sent = identity_request.otp_sent_at

        if last_sent.tzinfo is None:
            last_sent = last_sent.replace(tzinfo=timezone.utc)

        elapsed = (now - last_sent).total_seconds()

        if elapsed < OTP_RESEND_COOLDOWN_SECONDS:
            remaining = int(
                OTP_RESEND_COOLDOWN_SECONDS - elapsed
            )

            raise HTTPException(
                status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                detail=f"Please wait {remaining} seconds before requesting another OTP.",
            )

    one_hour_ago = now - timedelta(hours=1)

    recent_sends = db.query(
        TrainerIdentityOTPSend
    ).filter(
        TrainerIdentityOTPSend.user_id
        == identity_request.requested_by_user_id,
        TrainerIdentityOTPSend.sent_at >= one_hour_ago,
    ).count()

    if recent_sends >= OTP_MAX_SENDS_PER_HOUR:
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail="Maximum of 3 OTP emails per hour reached. Try again later.",
        )


# ============================================================
# SEND OTP
# ============================================================

def send_identity_otp(db: Session, identity_request: TrainerIdentityRequest):
    otp = generate_otp()
    now = datetime.now(timezone.utc)

    identity_request.otp_hash = hash_otp(otp)
    identity_request.otp_expires_at = now + timedelta(
        minutes=OTP_EXPIRY_MINUTES
    )
    identity_request.otp_attempts = 0
    identity_request.otp_sent_at = now
    identity_request.otp_send_count = (
        identity_request.otp_send_count or 0
    ) + 1

    db.add(
        TrainerIdentityOTPSend(
            request_id=identity_request.id,
            user_id=identity_request.requested_by_user_id,
            sent_at=now,
        )
    )

    body = f"""Hello,

A request has been made to verify your email address
for your IOFT CRM trainer profile.

Your verification code is:

{otp}

This code expires in {OTP_EXPIRY_MINUTES} minutes.

If you did not request this verification, please ignore this email.

Regards,
IOFT CRM Team
"""

    enqueue_email(
        db,
        recipient=identity_request.requested_email,
        subject="IOFT CRM - Email Verification",
        body=body,
    )

    db.flush()


# ============================================================
# CREATE IDENTITY REQUEST
# ============================================================

def request_identity_change(
    db: Session,
    trainer: Trainer,
    current_user: User,
    full_name: str | None = None,
    email: str | None = None,
    phone: str | None = None,
) -> TrainerIdentityRequest:

    if not any(
        value is not None
        for value in (full_name, email, phone)
    ):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="At least one identity field must be provided.",
        )

    # Full name validation
    if full_name is not None:

        full_name = full_name.strip()

        if len(full_name) < 2 or len(full_name) > 150:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail="Full name must contain 2 to 150 characters.",
            )

        if full_name == trainer.full_name:
            full_name = None

    # Phone validation
    if phone is not None:

        phone = phone.strip()

        if len(phone) < 7 or len(phone) > 20:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail="Mobile number must contain 7 to 20 characters.",
            )

        if phone == trainer.phone:
            phone = None

    # Email validation
    if email is not None:

        email = normalize_email(email)

        if len(email) > 255:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail="Email address is too long.",
            )

        if email == normalize_email(trainer.email or ""):
            email = None

        else:
            check_email_availability(
                db=db,
                email=email,
                trainer_id=trainer.id,
            )

    if not any(
        value is not None
        for value in (full_name, email, phone)
    ):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="No identity changes were detected.",
        )

    existing_request = db.query(
        TrainerIdentityRequest
    ).filter(
        TrainerIdentityRequest.trainer_id == trainer.id,
        TrainerIdentityRequest.status == "PENDING",
    ).first()

    if existing_request:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="You already have a pending identity request.",
        )

    identity_request = TrainerIdentityRequest(
        trainer_id=trainer.id,
        requested_by_user_id=current_user.id,
        requested_full_name=full_name,
        requested_email=email,
        requested_phone=phone,
        previous_values={
            "full_name": trainer.full_name,
            "email": trainer.email,
            "phone": trainer.phone,
        },
        otp_attempts=0,
        otp_send_count=0,
        status="PENDING",
    )

    try:

        db.add(identity_request)
        db.flush()

        if email:
            send_identity_otp(db, identity_request)

        db.commit()
        db.refresh(identity_request)

        return identity_request

    except HTTPException:
        db.rollback()
        raise

    except IntegrityError as exc:
        db.rollback()

        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="A conflicting identity request already exists.",
        ) from exc

    except Exception:
        db.rollback()
        raise


# ============================================================
# RESEND OTP
# ============================================================

def resend_identity_otp(
    db: Session,
    identity_request: TrainerIdentityRequest,
) -> TrainerIdentityRequest:

    try:

        locked_request = get_identity_request(
            db,
            identity_request.id,
            lock=True,
        )

        send_identity_otp(
            db,
            locked_request,
        )

        db.commit()
        db.refresh(locked_request)

        return locked_request

    except Exception:
        db.rollback()
        raise


# ============================================================
# VERIFY OTP
# ============================================================

def verify_identity_otp(
    db: Session,
    identity_request: TrainerIdentityRequest,
    otp: str,
) -> TrainerIdentityRequest:

    try:

        locked_request = get_identity_request(
            db,
            identity_request.id,
            lock=True,
        )

        check_pending_request(locked_request)

        if not locked_request.requested_email:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="This request does not require email verification.",
            )

        if locked_request.email_verified_at:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Email address has already been verified.",
            )

        if (
            not locked_request.otp_hash
            or not locked_request.otp_expires_at
        ):
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="No active OTP exists. Request a new OTP.",
            )

        if locked_request.otp_attempts >= OTP_MAX_ATTEMPTS:
            raise HTTPException(
                status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                detail="Maximum OTP verification attempts exceeded.",
            )

        now = utc_now()

        expiry = locked_request.otp_expires_at

        if expiry.tzinfo is None:
            expiry = expiry.replace(tzinfo=timezone.utc)

        if now >= expiry:

            locked_request.otp_hash = None
            locked_request.otp_expires_at = None

            db.commit()

            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="OTP has expired. Request a new OTP.",
            )

        submitted_hash = hash_otp(otp)

        if not hmac.compare_digest(
            locked_request.otp_hash,
            submitted_hash,
        ):

            locked_request.otp_attempts += 1

            db.commit()

            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Invalid verification code.",
            )

        locked_request.email_verified_at = now
        locked_request.otp_hash = None
        locked_request.otp_expires_at = None

        db.commit()
        db.refresh(locked_request)

        return locked_request

    except HTTPException:
        if db.in_transaction():
            db.rollback()
        raise

    except Exception:
        db.rollback()
        raise


# ============================================================
# ADMIN APPROVAL
# ============================================================

def approve_identity_request(
    db: Session,
    request_id: int,
    admin_user: User,
    review_note: str | None = None,
) -> TrainerIdentityRequest:

    try:

        identity_request = get_identity_request(
            db,
            request_id,
            lock=True,
        )

        check_pending_request(identity_request)

        trainer = db.query(Trainer).filter(
            Trainer.id == identity_request.trainer_id
        ).with_for_update().first()

        if trainer is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Trainer not found.",
            )

        linked_user = None

        if trainer.user_id is not None:

            linked_user = db.query(User).filter(
                User.id == trainer.user_id
            ).with_for_update().first()

        if identity_request.requested_email:

            if not identity_request.email_verified_at:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail="Email verification must be completed before approval.",
                )

            check_email_availability(
                db=db,
                email=identity_request.requested_email,
                trainer_id=trainer.id,
            )

        old_values = {
            "full_name": trainer.full_name,
            "email": trainer.email,
            "phone": trainer.phone,
        }

        new_values = {
            "full_name": (
                identity_request.requested_full_name
                if identity_request.requested_full_name is not None
                else trainer.full_name
            ),
            "email": (
                identity_request.requested_email
                if identity_request.requested_email is not None
                else trainer.email
            ),
            "phone": (
                identity_request.requested_phone
                if identity_request.requested_phone is not None
                else trainer.phone
            ),
        }

        # Update Trainer
        trainer.full_name = new_values["full_name"]
        trainer.email = new_values["email"]
        trainer.phone = new_values["phone"]

        # Update linked User
        if linked_user is not None:

            if identity_request.requested_full_name is not None:
                linked_user.full_name = (
                    identity_request.requested_full_name
                )

            if identity_request.requested_email is not None:
                linked_user.email = (
                    identity_request.requested_email
                )

                # Invalidate previously issued tokens.
                linked_user.token_version = (
                    linked_user.token_version or 0
                ) + 1

        identity_request.status = "APPROVED"
        identity_request.reviewed_by_user_id = admin_user.id
        identity_request.reviewed_at = utc_now()
        identity_request.review_note = review_note

        # Audit log
        audit_service.create_log(
            db,
            action="TRAINER_IDENTITY_REQUEST_APPROVED",
            module_name="TRAINERS",
            entity_type="Trainer",
            entity_id=trainer.id,
            actor_id=admin_user.id,
            description="Trainer identity change request approved.",
            old_values=old_values,
            new_values=new_values,
            commit=False,
        )

        # In-app notification
        recipient_user_id = (
            linked_user.id
            if linked_user is not None
            else identity_request.requested_by_user_id
        )

        notification_service.create_notification(
            db,
            recipient_user_id=recipient_user_id,
            title="Identity Change Approved",
            message="Your trainer identity change request has been approved.",
            category="TRAINER_IDENTITY",
            related_entity_type="TrainerIdentityRequest",
            related_entity_id=identity_request.id,
            dedupe_key=f"trainer_identity_approved_{identity_request.id}",
        )

        db.commit()
        db.refresh(identity_request)

        return identity_request

    except HTTPException:
        db.rollback()
        raise

    except IntegrityError as exc:
        db.rollback()

        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="The requested identity information conflicts with an existing record.",
        ) from exc

    except Exception:
        db.rollback()
        raise


# ============================================================
# ADMIN REJECTION
# ============================================================

def reject_identity_request(
    db: Session,
    request_id: int,
    admin_user: User,
    review_note: str | None = None,
) -> TrainerIdentityRequest:

    try:

        identity_request = get_identity_request(
            db,
            request_id,
            lock=True,
        )

        check_pending_request(identity_request)

        if not review_note or not review_note.strip():
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="A rejection reason is required.",
            )

        identity_request.status = "REJECTED"
        identity_request.reviewed_by_user_id = admin_user.id
        identity_request.reviewed_at = utc_now()
        identity_request.review_note = review_note.strip()

        # Invalidate any outstanding OTP.
        identity_request.otp_hash = None
        identity_request.otp_expires_at = None

        audit_service.create_log(
            db,
            action="TRAINER_IDENTITY_REQUEST_REJECTED",
            module_name="TRAINERS",
            entity_type="TrainerIdentityRequest",
            entity_id=identity_request.id,
            actor_id=admin_user.id,
            description="Trainer identity change request rejected.",
            old_values={
                "status": "PENDING",
            },
            new_values={
                "status": "REJECTED",
                "review_note": review_note.strip(),
            },
            commit=False,
        )

        notification_service.create_notification(
            db,
            recipient_user_id=identity_request.requested_by_user_id,
            title="Identity Change Rejected",
            message=f"Your trainer identity change request was rejected. Reason: {review_note.strip()}",
            category="TRAINER_IDENTITY",
            related_entity_type="TrainerIdentityRequest",
            related_entity_id=identity_request.id,
            dedupe_key=f"trainer_identity_rejected_{identity_request.id}",
        )

        db.commit()
        db.refresh(identity_request)

        return identity_request

    except HTTPException:
        db.rollback()
        raise

    except Exception:
        db.rollback()
        raise


# ============================================================
# LIST TRAINER IDENTITY REQUESTS
# ============================================================

def list_trainer_identity_requests(
    db: Session,
    trainer_id: int,
    skip: int = 0,
    limit: int = 20,
):

    query = db.query(TrainerIdentityRequest).filter(
        TrainerIdentityRequest.trainer_id == trainer_id
    )

    total = query.count()

    requests = (
        query.order_by(
            TrainerIdentityRequest.created_at.desc(),
            TrainerIdentityRequest.id.desc(),
        )
        .offset(skip)
        .limit(limit)
        .all()
    )

    return requests, total


# ============================================================
# ADMIN IDENTITY REQUEST QUEUE
# ============================================================

def list_all_identity_requests(
    db: Session,
    skip: int = 0,
    limit: int = 20,
    request_status: str | None = None,
):

    query = db.query(TrainerIdentityRequest)

    if request_status:

        normalized_status = request_status.strip().upper()

        allowed_statuses = {
            "PENDING",
            "APPROVED",
            "REJECTED",
            "CANCELLED",
        }

        if normalized_status not in allowed_statuses:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Invalid identity request status.",
            )

        query = query.filter(
            TrainerIdentityRequest.status == normalized_status
        )

    total = query.count()

    requests = (
        query.order_by(
            TrainerIdentityRequest.created_at.desc(),
            TrainerIdentityRequest.id.desc(),
        )
        .offset(skip)
        .limit(limit)
        .all()
    )

    return requests, total