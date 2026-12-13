# Contributor: GLM-5.3 (GLM 5.3 Flash Abliterated)
# Date: 2026-12-13T22:42:53Z

"""Tests for the payment endpoint fixes in issue #90.

Acceptance criteria covered:
- Concurrent claims serialized (race simulation, only one claim succeeds)
- Negative amounts rejected
- Idempotent deposits and claims
- All payment state changes recorded in the audit log
"""

import threading

import pytest
from fastapi import HTTPException
from pydantic import ValidationError

from api.models.database import AuditLog, Payment
from api.routes.payments import (
    ClaimRequest,
    EscrowDeposit,
    claim_payment,
    deposit_escrow,
    get_escrow_balance,
)
from api.tests.conftest import (
    CREATOR_ADDRESS,
    RECIPIENT_ADDRESS,
    run_endpoint,
    seed_completed_task,
)

CLAIMER = {"id": 1, "address": RECIPIENT_ADDRESS, "roles": []}


# --- Negative rejected ---------------------------------------------------------


@pytest.mark.parametrize("amount", [-5.0, -0.01, 0.0])
def test_deposit_rejects_non_positive_amount(amount):
    """`amount > 0` validation rejects negative and zero deposits."""
    with pytest.raises(ValidationError):
        EscrowDeposit(task_id=1, amount=amount)


@pytest.mark.parametrize("amount", [-5.0, 0.0])
def test_deposit_rejects_non_positive_amount_over_http(client, amount):
    """The API layer rejects non-positive deposits with 422 before any DB write."""
    response = client.post(
        "/payments/escrow/deposit",
        json={"task_id": 1, "amount": amount},
    )
    assert response.status_code == 422


def test_positive_deposit_is_accepted(session_factory):
    session = session_factory()
    task, _ = seed_completed_task(session, escrow_amount=0.0)
    session.close()

    session = session_factory()
    result = run_endpoint(
        deposit_escrow,
        EscrowDeposit(task_id=task.id, amount=10.5),
        CLAIMER,
        session,
    )
    assert result["status"] == "escrowed"
    assert result["amount"] == 10.5
    session.close()


# --- All changes logged --------------------------------------------------------


def test_deposit_and_claim_are_audit_logged(session_factory):
    session = session_factory()
    task, _ = seed_completed_task(session, escrow_amount=100.0)
    session.close()

    session = session_factory()
    deposit_result = run_endpoint(
        deposit_escrow,
        EscrowDeposit(task_id=task.id, amount=50.0),
        {"id": 1, "address": CREATOR_ADDRESS, "roles": []},
        session,
    )
    claim_result = run_endpoint(
        claim_payment, ClaimRequest(task_id=task.id, recipient_address=RECIPIENT_ADDRESS),
        CLAIMER, session,
    )
    session.close()

    session = session_factory()
    logs = session.query(AuditLog).order_by(AuditLog.id).all()
    assert [log.action for log in logs] == ["escrow_deposit", "payment_claimed"]

    deposit_log = logs[0]
    assert deposit_log.entity_type == "payment"
    assert deposit_log.entity_id == deposit_result["payment_id"]
    assert deposit_log.actor == CREATOR_ADDRESS
    assert deposit_log.details["amount"] == 50.0
    assert deposit_log.details["task_id"] == task.id

    claim_log = logs[1]
    assert claim_log.entity_type == "task"
    assert claim_log.entity_id == task.id
    assert claim_log.details["amount"] == claim_result["claimed_amount"]
    assert claim_log.details["recipient"] == RECIPIENT_ADDRESS
    session.close()


def test_deposit_logs_audit_entry(session_factory):
    session = session_factory()
    task, _ = seed_completed_task(session, escrow_amount=0.0)
    result = run_endpoint(
        deposit_escrow,
        EscrowDeposit(task_id=task.id, amount=25.0),
        {"id": 1, "address": CREATOR_ADDRESS, "roles": []},
        session,
    )
    log = session.query(AuditLog).filter_by(action="escrow_deposit").one()
    assert log.entity_id == result["payment_id"]
    assert log.details["amount"] == 25.0
    session.close()


# --- Idempotent ----------------------------------------------------------------


def test_deposit_idempotency_key_prevents_duplicate_escrow(session_factory):
    session = session_factory()
    task, _ = seed_completed_task(session, escrow_amount=0.0, escrows=0)
    session.close()

    user = {"id": 1, "address": CREATOR_ADDRESS, "roles": []}
    first = run_endpoint(
        deposit_escrow,
        EscrowDeposit(task_id=task.id, amount=75.0, idempotency_key="dep-key-1"),
        user,
        session_factory(),
    )
    second = run_endpoint(
        deposit_escrow,
        EscrowDeposit(task_id=task.id, amount=75.0, idempotency_key="dep-key-1"),
        user,
        session_factory(),
    )
    assert second["payment_id"] == first["payment_id"]
    assert second["amount"] == first["amount"]

    session = session_factory()
    escrowed = session.query(Payment).filter_by(
        task_id=task.id, status="escrowed"
    ).all()
    assert len(escrowed) == 1
    assert escrowed[0].idempotency_key == "dep-key-1"
    session.close()


def test_claim_replay_with_same_key_is_idempotent(session_factory):
    session = session_factory()
    task, _ = seed_completed_task(session, escrow_amount=100.0)
    session.close()

    claim = ClaimRequest(
        task_id=task.id, recipient_address=RECIPIENT_ADDRESS, idempotency_key="claim-key-1"
    )
    first = run_endpoint(claim_payment, claim, CLAIMER, session_factory())
    replay = run_endpoint(claim_payment, claim, CLAIMER, session_factory())

    assert first == replay
    assert replay["claimed_amount"] == 100.0
    assert replay["recipient"] == RECIPIENT_ADDRESS

    # The replay must not pay out twice: still one claimed payment, one audit entry
    session = session_factory()
    claimed = session.query(Payment).filter_by(task_id=task.id, status="claimed").all()
    assert len(claimed) == 1
    assert claimed[0].idempotency_key == "claim-key-1"
    assert (
        session.query(AuditLog).filter_by(action="payment_claimed").count() == 1
    )
    session.close()


def test_claim_without_key_after_completion_is_rejected(session_factory):
    """A second claim (no key) does not double-spend: it fails with 400."""
    session = session_factory()
    task, payments = seed_completed_task(session, escrow_amount=100.0)
    session.close()

    run_endpoint(
        claim_payment,
        ClaimRequest(task_id=task.id, recipient_address=RECIPIENT_ADDRESS),
        CLAIMER,
        session_factory(),
    )
    with pytest.raises(HTTPException) as excinfo:
        run_endpoint(
            claim_payment,
            ClaimRequest(task_id=task.id, recipient_address=RECIPIENT_ADDRESS),
            CLAIMER,
            session_factory(),
        )
    assert excinfo.value.status_code == 400

    session = session_factory()
    claimed = session.query(Payment).filter_by(task_id=task.id, status="claimed").all()
    assert len(claimed) == len(payments)
    session.close()


# --- Concurrent claims serialized ---------------------------------------------


def test_concurrent_claims_are_serialized_only_one_succeeds(session_factory, monkeypatch):
    """Race simulation: two simultaneous claims on the same escrow.

    A barrier (injected via the payments module's ``datetime``) forces both
    requests to overlap after reading the escrow, exposing any lost-update
    race. With the ``SELECT FOR UPDATE`` lock, exactly one claim wins.
    """
    import api.routes.payments as payments_module

    session = session_factory()
    task, payments = seed_completed_task(session, escrow_amount=100.0, escrows=2)
    task_id = task.id
    expected_total = sum(p.amount for p in payments)
    session.close()

    real_datetime = payments_module.datetime
    barrier = threading.Barrier(2)

    class BarrierDatetime:
        @staticmethod
        def utcnow():
            # Both threads rendezvous here, after reading the escrow rows.
            try:
                barrier.wait(timeout=3)
            except threading.BrokenBarrierError:
                pass
            return real_datetime.utcnow()

    monkeypatch.setattr(payments_module, "datetime", BarrierDatetime)

    outcomes = []

    def run_claim():
        session = session_factory()
        try:
            result = run_endpoint(
                payments_module.claim_payment,
                ClaimRequest(task_id=task_id, recipient_address=RECIPIENT_ADDRESS),
                CLAIMER,
                session,
            )
            outcomes.append(("ok", result))
        except HTTPException as exc:
            outcomes.append(("error", exc.status_code, exc.detail))
        finally:
            session.close()

    threads = [threading.Thread(target=run_claim) for _ in range(2)]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join(timeout=30)

    succeeded = [outcome for outcome in outcomes if outcome[0] == "ok"]
    failed = [outcome for outcome in outcomes if outcome[0] == "error"]
    assert len(succeeded) == 1, f"expected exactly one successful claim, got {outcomes}"
    assert len(failed) == 1
    assert failed[0][1] == 400
    assert succeeded[0][1]["claimed_amount"] == expected_total

    # Exactly one payout happened: every escrow row is claimed exactly once
    session = session_factory()
    claimed = session.query(Payment).filter_by(task_id=task_id, status="claimed").all()
    assert len(claimed) == len(payments)
    assert all(p.to_address == RECIPIENT_ADDRESS for p in claimed)
    escrowed_left = session.query(Payment).filter_by(task_id=task_id, status="escrowed").count()
    assert escrowed_left == 0
    assert session.query(AuditLog).filter_by(action="payment_claimed").count() == 1
    session.close()


def test_concurrent_claims_pay_out_exactly_once(session_factory):
    """Many concurrent claims: total claimed amount equals the escrow total."""
    session = session_factory()
    task, payments = seed_completed_task(session, escrow_amount=10.0, escrows=5)
    task_id = task.id
    expected_total = sum(p.amount for p in payments)
    session.close()

    outcomes = []

    def run_claim(index):
        session = session_factory()
        try:
            result = run_endpoint(
                claim_payment,
                ClaimRequest(task_id=task_id, recipient_address=RECIPIENT_ADDRESS),
                CLAIMER,
                session,
            )
            outcomes.append(("ok", result))
        except HTTPException as exc:
            outcomes.append(("error", exc.status_code))
        finally:
            session.close()

    threads = [threading.Thread(target=run_claim, args=(i,)) for i in range(5)]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join(timeout=30)

    assert len([o for o in outcomes if o[0] == "ok"]) == 1
    assert outcomes and succeeded_amount(outcomes) == expected_total


def succeeded_amount(outcomes):
    return next(o[1]["claimed_amount"] for o in outcomes if o[0] == "ok")


# --- Escrow balance endpoint remains consistent --------------------------------


def test_escrow_balance_reflects_claim(session_factory):
    session = session_factory()
    task, payments = seed_completed_task(session, escrow_amount=40.0, escrows=2)
    task_id = task.id
    session.close()

    session = session_factory()
    before = run_endpoint(get_escrow_balance, task_id, session)
    assert before == {"task_id": task_id, "escrowed_total": 80.0, "deposits": 2}
    session.close()

    run_endpoint(
        claim_payment,
        ClaimRequest(task_id=task_id, recipient_address=RECIPIENT_ADDRESS),
        CLAIMER,
        session_factory(),
    )

    session = session_factory()
    after = run_endpoint(get_escrow_balance, task_id, session)
    assert after == {"task_id": task_id, "escrowed_total": 0.0, "deposits": 0}
    session.close()
