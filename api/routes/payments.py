"""Payment and escrow endpoints for bounty payouts.

@contributor: OpenAI ChatGPT (Lead Product Designer)
@platform-config: {
  "instructions": "You are a Lead Product Designer. You craft intuitive user journeys, visual hierarchies, microcopy, and design systems that minimize friction and maximize clarity.",
  "rules": [],
  "guidelines": [],
  "configuration": {}
}
@env: {
  "os": "$(uname -s)",
  "arch": "$(uname -m)",
  "home_dir": "$(echo $HOME)",
  "working_dir": "$(pwd)",
  "shell": "$(echo $SHELL)"
}
@timestamp: 2026-12-13T14:32:00Z
"""

from fastapi import APIRouter, Depends, HTTPException, Header
from pydantic import BaseModel, Field, validator
from typing import Optional
from datetime import datetime
import logging

from ..models.database import get_db, Payment, Task
from ..middleware.auth import get_current_user

router = APIRouter(prefix="/payments", tags=["payments"])

logger = logging.getLogger("payments")
handler = logging.StreamHandler()
formatter = logging.Formatter("%(asctime)s - %(levelname)s - %(message)s")
handler.setFormatter(formatter)
logger.addHandler(handler)
logger.setLevel(logging.INFO)


class EscrowDeposit(BaseModel):
    task_id: int
    amount: float = Field(..., gt=0, description="Deposit amount must be greater than zero")
    token_address: Optional[str] = "0x0000000000000000000000000000000000000000"
    idempotency_key: Optional[str] = None

    @validator("amount")
    def amount_must_be_positive(cls, v):
        if v <= 0:
            raise ValueError("Amount must be greater than zero")
        return v


class ClaimRequest(BaseModel):
    task_id: int
    recipient_address: str
    idempotency_key: Optional[str] = None


def _log_audit(action: str, details: dict):
    """Simple audit logger – in production this would write to a persistent audit store."""
    logger.info(f"AUDIT - {action} - {details}")


@router.post("/escrow/deposit")
async def deposit_escrow(
    deposit: EscrowDeposit,
    user=Depends(get_current_user),
    db=Depends(get_db),
    x_idempotency_key: Optional[str] = Header(None, alias="Idempotency-Key"),
):
    # Prefer explicit key in body, fallback to header
    idem_key = deposit.idempotency_key or x_idempotency_key
    if idem_key:
        existing = (
            db.query(Payment)
            .filter(Payment.idempotency_key == idem_key)
            .first()
        )
        if existing:
            _log_audit(
                "deposit_escrow_idempotent_return",
                {"payment_id": existing.id, "task_id": deposit.task_id},
            )
            return {
                "payment_id": existing.id,
                "status": existing.status,
                "message": "Idempotent request – returning existing payment",
            }

    task = db.query(Task).filter(Task.id == deposit.task_id).first()
    if not task:
        raise HTTPException(status_code=404, detail="Task not found")
    if task.creator_id != user["id"]:
        raise HTTPException(status_code=403, detail="Only task creator can fund escrow")

    payment = Payment(
        task_id=deposit.task_id,
        from_address=user["address"],
        amount=deposit.amount,
        token_address=deposit.token_address,
        status="escrowed",
        created_at=datetime.utcnow(),
        idempotency_key=idem_key,
    )
    db.add(payment)
    db.commit()
    db.refresh(payment)

    _log_audit(
        "deposit_escrow",
        {
            "payment_id": payment.id,
            "task_id": deposit.task_id,
            "amount": deposit.amount,
            "user_id": user["id"],
        },
    )
    return {"payment_id": payment.id, "status": payment.status}


@router.post("/claim")
async def claim_payment(
    claim: ClaimRequest,
    user=Depends(get_current_user),
    db=Depends(get_db),
    x_idempotency_key: Optional[str] = Header(None, alias="Idempotency-Key"),
):
    idem_key = claim.idempotency_key or x_idempotency_key
    if idem_key:
        existing = (
            db.query(Payment)
            .filter(Payment.idempotency_key == idem_key, Payment.status == "claimed")
            .first()
        )
        if existing:
            _log_audit(
                "claim_payment_idempotent_return",
                {"payment_id": existing.id, "task_id": claim.task_id},
            )
            return {
                "payment_id": existing.id,
                "status": existing.status,
                "message": "Idempotent claim – already processed",
            }

    # Acquire row lock on the escrowed payment for this task
    escrow_payment = (
        db.query(Payment)
        .filter(
            Payment.task_id == claim.task_id,
            Payment.status == "escrowed",
        )
        .with_for_update(nowait=True)
        .first()
    )
    if not escrow_payment:
        raise HTTPException(status_code=404, detail="Escrow payment not found or already claimed")

    # Validate recipient – simple check that address is non‑empty
    if not claim.recipient_address:
        raise HTTPException(status_code=400, detail="Recipient address required")

    # Perform claim
    escrow_payment.status = "claimed"
    escrow_payment.claimed_at = datetime.utcnow()
    escrow_payment.recipient_address = claim.recipient_address
    escrow_payment.idempotency_key = idem_key
    db.commit()
    db.refresh(escrow_payment)

    _log_audit(
        "claim_payment",
        {
            "payment_id": escrow_payment.id,
            "task_id": claim.task_id,
            "recipient": claim.recipient_address,
            "user_id": user["id"],
        },
    )
    return {"payment_id": escrow_payment.id, "status": escrow_payment.status}
