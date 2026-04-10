"""
Holds and Approvals Service.

Manages revenue holds and approval workflows.
"""

from datetime import datetime
from decimal import Decimal
from typing import List, Dict, Any, Optional
from uuid import UUID, uuid4

from sqlalchemy import select, and_, or_
from sqlalchemy.ext.asyncio import AsyncSession

from ..models.contracts import RevenueContract, RevenueContractLine
from ..models.policy import RevenueHold, RevenueApprovalRule
from ..models.holds import (
    RCHold,
    RCApproval,
    RCAction,
    HoldLevel,
    HoldStatus,
    ApprovalStatus,
    ActionType,
    ApprovalType,
    ActionByType,
)


class HoldService:
    """Manages revenue holds."""

    def __init__(self, db: AsyncSession, tenant_id: UUID):
        self.db = db
        self.tenant_id = tenant_id

    async def apply_holds(
        self,
        contract: RevenueContract,
    ) -> List[Dict[str, Any]]:
        """
        Apply automatic holds to a contract based on rules.

        Checks:
        1. Contract amount thresholds
        2. Customer credit status
        3. POB validation
        4. SSP variance
        5. VC constraint
        """
        applied_holds = []

        # Get all active hold definitions
        hold_rules_result = await self.db.execute(
            select(RevenueHold)
            .where(RevenueHold.tenant_id == self.tenant_id)
            .where(RevenueHold.is_active == True)
            .where(RevenueHold.is_deleted == False)
        )
        hold_rules = list(hold_rules_result.scalars().all())

        for rule in hold_rules:
            if await self._should_apply_hold(contract, rule):
                hold = await self._create_hold(contract, rule)
                applied_holds.append({
                    "hold_id": str(hold.id),
                    "hold_code": rule.hold_code,
                    "hold_name": rule.hold_name,
                    "hold_level": rule.hold_level,
                })

        return applied_holds

    async def _should_apply_hold(
        self,
        contract: RevenueContract,
        rule: RevenueHold,
    ) -> bool:
        """Determine if a hold rule should be applied."""
        # Check amount threshold
        if rule.hold_reason == "AMOUNT_THRESHOLD":
            threshold_amount = Decimal(str(rule.threshold_amount or 0))
            if contract.total_transaction_price >= threshold_amount:
                return True

        # Check SSP variance
        if rule.hold_reason == "SSP_VARIANCE":
            # Get contract lines and check SSP variance
            # In production, would calculate actual variance
            pass

        # Check VC constraint
        if rule.hold_reason == "VC_CONSTRAINT":
            # Check if VC constraint was applied
            if contract.vc_constrained_amount and contract.vc_constrained_amount > 0:
                return True

        # Check customer credit
        if rule.hold_reason == "CUSTOMER_CREDIT":
            # In production, would check customer credit status
            pass

        # Check missing SSP
        if rule.hold_reason == "MISSING_SSP":
            # Check if any line is missing SSP
            lines_result = await self.db.execute(
                select(RevenueContractLine)
                .where(RevenueContractLine.rc_id == contract.id)
            )
            lines = list(lines_result.scalars().all())

            for line in lines:
                if not line.ssp_amount or line.ssp_amount == 0:
                    return True

        return False

    async def _create_hold(
        self,
        contract: RevenueContract,
        rule: RevenueHold,
    ) -> RCHold:
        """Create a hold record."""
        hold = RCHold(
            id=uuid4(),
            tenant_id=self.tenant_id,
            rc_id=contract.id,
            hold_definition_id=rule.id,
            hold_code=rule.hold_code,
            hold_name=rule.hold_name,
            hold_level=HoldLevel(rule.hold_level),
            hold_reason=rule.hold_reason,
            status=HoldStatus.ACTIVE,
            created_by="SYSTEM",  # In production, get from context
        )

        self.db.add(hold)
        await self.db.commit()

        return hold

    async def release_hold(
        self,
        hold_id: UUID,
        released_by: str,
        release_reason: str,
    ) -> Dict[str, Any]:
        """Release (remove) a hold."""
        result = await self.db.execute(
            select(RCHold).where(RCHold.id == hold_id)
        )
        hold = result.scalar_one_or_none()

        if not hold:
            return {
                "success": False,
                "error": "Hold not found",
            }

        if hold.status != HoldStatus.ACTIVE:
            return {
                "success": False,
                "error": f"Hold is in {hold.status} status",
            }

        # Update hold status
        hold.status = HoldStatus.RELEASED
        hold.released_at = datetime.utcnow()
        hold.released_by = released_by
        hold.release_reason = release_reason

        # Create action record
        action = RCAction(
            id=uuid4(),
            tenant_id=self.tenant_id,
            rc_id=hold.rc_id,
            action_type=ActionType.HOLD_RELEASED,
            action_reason=release_reason,
            performed_by=released_by,
        )
        self.db.add(action)

        await self.db.commit()

        return {
            "success": True,
            "hold_id": str(hold_id),
            "status": "RELEASED",
        }

    async def get_contract_holds(
        self,
        contract_id: UUID,
    ) -> List[Dict[str, Any]]:
        """Get all holds for a contract."""
        result = await self.db.execute(
            select(RCHold)
            .where(RCHold.rc_id == contract_id)
            .where(RCHold.is_deleted == False)
            .order_by(RCHold.created_at.desc())
        )
        holds = list(result.scalars().all())

        return [
            {
                "id": str(h.id),
                "hold_code": h.hold_code,
                "hold_name": h.hold_name,
                "hold_level": h.hold_level,
                "hold_reason": h.hold_reason,
                "status": h.status,
                "created_at": h.created_at.isoformat(),
                "released_at": h.released_at.isoformat() if h.released_at else None,
                "release_reason": h.release_reason,
            }
            for h in holds
        ]


class ApprovalService:
    """Manages approval workflows."""

    def __init__(self, db: AsyncSession, tenant_id: UUID):
        self.db = db
        self.tenant_id = tenant_id

    async def check_approval_required(
        self,
        contract: RevenueContract,
        action_type: str,
    ) -> Optional[Dict[str, Any]]:
        """
        Check if approval is required for an action.

        Returns approval requirement details or None if not required.
        """
        # Get applicable approval rules
        rules_result = await self.db.execute(
            select(RevenueApprovalRule)
            .where(RevenueApprovalRule.tenant_id == self.tenant_id)
            .where(RevenueApprovalRule.is_active == True)
            .where(RevenueApprovalRule.is_deleted == False)
            .where(RevenueApprovalRule.approval_type == action_type)
        )
        rules = list(rules_result.scalars().all())

        for rule in rules:
            # Check threshold
            threshold = Decimal(str(rule.threshold_amount or 0))
            if contract.total_transaction_price >= threshold:
                return {
                    "approval_required": True,
                    "rule_id": str(rule.id),
                    "rule_name": rule.rule_name,
                    "approval_type": rule.approval_type,
                    "threshold_amount": str(threshold),
                    "threshold_currency": rule.threshold_currency,
                    "approver_role": rule.approver_role,
                    "approval_levels": rule.approval_levels,
                    "escalation_days": rule.escalation_days,
                }

        return None

    async def create_approval_request(
        self,
        contract_id: UUID,
        approval_type: str,
        requested_by: str,
        details: Dict[str, Any],
    ) -> RCApproval:
        """Create an approval request."""
        approval = RCApproval(
            id=uuid4(),
            tenant_id=self.tenant_id,
            rc_id=contract_id,
            approval_type=approval_type,
            status=ApprovalStatus.PENDING,
            requested_by=requested_by,
            current_level=1,
            total_levels=details.get("approval_levels", 1),
            details=details,
        )

        self.db.add(approval)
        await self.db.commit()

        return approval

    async def approve(
        self,
        approval_id: UUID,
        approved_by: str,
        comments: Optional[str] = None,
    ) -> Dict[str, Any]:
        """Approve an approval request at the current level."""
        result = await self.db.execute(
            select(RCApproval).where(RCApproval.id == approval_id)
        )
        approval = result.scalar_one_or_none()

        if not approval:
            return {
                "success": False,
                "error": "Approval request not found",
            }

        if approval.status != ApprovalStatus.PENDING:
            return {
                "success": False,
                "error": f"Approval is in {approval.status} status",
            }

        # Move to next level or complete
        if approval.current_level >= approval.total_levels:
            # Final approval
            approval.status = ApprovalStatus.APPROVED
            approval.approved_at = datetime.utcnow()
            approval.approved_by = approved_by
            approval.approval_comments = comments

            # Create action record
            action = RCAction(
                id=uuid4(),
                tenant_id=self.tenant_id,
                rc_id=approval.rc_id,
                action_type=ActionType.APPROVED,
                action_reason=comments,
                performed_by=approved_by,
            )
            self.db.add(action)
        else:
            # Move to next level
            approval.current_level += 1
            # In production, would notify next level approver

        await self.db.commit()

        return {
            "success": True,
            "approval_id": str(approval_id),
            "status": approval.status,
            "current_level": approval.current_level,
        }

    async def reject(
        self,
        approval_id: UUID,
        rejected_by: str,
        rejection_reason: str,
    ) -> Dict[str, Any]:
        """Reject an approval request."""
        result = await self.db.execute(
            select(RCApproval).where(RCApproval.id == approval_id)
        )
        approval = result.scalar_one_or_none()

        if not approval:
            return {
                "success": False,
                "error": "Approval request not found",
            }

        if approval.status != ApprovalStatus.PENDING:
            return {
                "success": False,
                "error": f"Approval is in {approval.status} status",
            }

        # Reject the approval
        approval.status = ApprovalStatus.REJECTED
        approval.rejected_at = datetime.utcnow()
        approval.rejected_by = rejected_by
        approval.rejection_reason = rejection_reason

        # Create action record
        action = RCAction(
            id=uuid4(),
            tenant_id=self.tenant_id,
            rc_id=approval.rc_id,
            action_type=ActionType.REJECTED,
            action_reason=rejection_reason,
            performed_by=rejected_by,
        )
        self.db.add(action)

        await self.db.commit()

        return {
            "success": True,
            "approval_id": str(approval_id),
            "status": "REJECTED",
        }

    async def get_pending_approvals(
        self,
        approver_role: Optional[str] = None,
    ) -> List[Dict[str, Any]]:
        """Get all pending approvals, optionally filtered by approver role."""
        query = select(RCApproval).where(
            and_(
                RCApproval.tenant_id == self.tenant_id,
                RCApproval.status == ApprovalStatus.PENDING,
                RCApproval.is_deleted == False,
            )
        )

        # In production, would filter by approver_role from approval rules

        result = await self.db.execute(query.order_by(RCApproval.created_at))
        approvals = list(result.scalars().all())

        return [
            {
                "id": str(a.id),
                "rc_id": str(a.rc_id),
                "approval_type": a.approval_type,
                "status": a.status,
                "current_level": a.current_level,
                "total_levels": a.total_levels,
                "requested_by": a.requested_by,
                "created_at": a.created_at.isoformat(),
            }
            for a in approvals
        ]

    async def escalate_expired_approvals(self) -> int:
        """Escalate approvals that have been pending too long."""
        # In production, would check escalation_days from approval rules
        # and escalate to next level or manager
        return 0  # Placeholder