"""
Policy API Routes.

Provides endpoints for:
- RC Grouping Templates
- POB Templates and Assignment Rules
- SSP Catalog
- VC Rules
- Modification Rules
- Holds and Approvals
"""

from datetime import date
from decimal import Decimal
from typing import List, Optional
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import select, and_, or_
from sqlalchemy.ext.asyncio import AsyncSession

from ..database import get_session
from ..models.policy import (
    RCGroupingTemplate,
    POBTemplate,
    POBAssignmentRule,
    SSPCatalog,
    SSPConfiguration,
    VCRule,
    ContractModificationRule,
    RevenueHold,
    RevenueApprovalRule,
    ForecastTemplate,
)

router = APIRouter(tags=["Policy Configuration"])


# ============================================================================
# RC GROUPING TEMPLATES
# ============================================================================

@router.get("/rc-grouping", response_model=List[dict])
async def list_rc_grouping_templates(
    is_active: Optional[bool] = Query(default=None),
    contract_type: Optional[str] = Query(default=None),
    db: AsyncSession = Depends(get_session),
):
    """List RC grouping templates."""
    query = select(RCGroupingTemplate).where(RCGroupingTemplate.is_deleted == False)

    if is_active is not None:
        query = query.where(RCGroupingTemplate.is_active == is_active)
    if contract_type:
        query = query.where(RCGroupingTemplate.contract_type == contract_type)

    query = query.order_by(RCGroupingTemplate.priority_order)

    result = await db.execute(query)
    templates = list(result.scalars().all())

    return [
        {
            "id": str(t.id),
            "template_name": t.template_name,
            "grouping_keys": t.grouping_keys,
            "grouping_logic": t.grouping_logic,
            "include_amendments": t.include_amendments,
            "include_credit_memos": t.include_credit_memos,
            "contract_type": t.contract_type,
            "is_default": t.is_default,
            "priority_order": t.priority_order,
            "is_active": t.is_active,
        }
        for t in templates
    ]


@router.post("/rc-grouping", status_code=status.HTTP_201_CREATED)
async def create_rc_grouping_template(
    template_data: dict,
    db: AsyncSession = Depends(get_session),
):
    """Create a new RC grouping template."""
    from uuid import uuid4

    template = RCGroupingTemplate(
        id=uuid4(),
        tenant_id=UUID("00000000-0000-0000-0000-000000000001"),
        template_name=template_data["template_name"],
        grouping_keys=template_data["grouping_keys"],
        grouping_logic=template_data.get("grouping_logic", "EXACT_MATCH"),
        include_amendments=template_data.get("include_amendments", True),
        include_credit_memos=template_data.get("include_credit_memos", True),
        contract_type=template_data.get("contract_type", "SUBSCRIPTION"),
        is_default=template_data.get("is_default", False),
        priority_order=template_data.get("priority_order", 0),
        description=template_data.get("description"),
    )

    db.add(template)
    await db.commit()

    return {"id": str(template.id), "message": "RC grouping template created successfully"}


@router.put("/rc-grouping/{template_id}")
async def update_rc_grouping_template(
    template_id: UUID,
    template_data: dict,
    db: AsyncSession = Depends(get_session),
):
    """Update an RC grouping template."""
    result = await db.execute(
        select(RCGroupingTemplate).where(RCGroupingTemplate.id == template_id)
    )
    template = result.scalar_one_or_none()

    if not template:
        raise HTTPException(status_code=404, detail="Template not found")

    for field in ["template_name", "grouping_keys", "grouping_logic", "include_amendments",
                  "include_credit_memos", "contract_type", "is_default", "priority_order",
                  "is_active", "description"]:
        if field in template_data:
            setattr(template, field, template_data[field])

    await db.commit()
    return {"message": "Template updated successfully"}


# ============================================================================
# POB TEMPLATES
# ============================================================================

@router.get("/pob-templates", response_model=List[dict])
async def list_pob_templates(
    pob_type: Optional[str] = Query(default=None),
    is_active: Optional[bool] = Query(default=None),
    db: AsyncSession = Depends(get_session),
):
    """List POB templates."""
    query = select(POBTemplate).where(POBTemplate.is_deleted == False)

    if pob_type:
        query = query.where(POBTemplate.pob_type == pob_type)
    if is_active is not None:
        query = query.where(POBTemplate.is_active == is_active)

    result = await db.execute(query)
    templates = list(result.scalars().all())

    return [
        {
            "id": str(t.id),
            "template_code": t.template_code,
            "template_name": t.template_name,
            "pob_type": t.pob_type,
            "recognition_method": t.recognition_method,
            "recognition_basis": t.recognition_basis,
            "term_source": t.term_source,
            "is_allocatable": t.is_allocatable,
            "is_seed_pob": t.is_seed_pob,
            "vc_types_enabled": t.vc_types_enabled,
            "is_active": t.is_active,
        }
        for t in templates
    ]


@router.post("/pob-templates", status_code=status.HTTP_201_CREATED)
async def create_pob_template(
    template_data: dict,
    db: AsyncSession = Depends(get_session),
):
    """Create a new POB template."""
    from uuid import uuid4

    template = POBTemplate(
        id=uuid4(),
        tenant_id=UUID("00000000-0000-0000-0000-000000000001"),
        template_code=template_data["template_code"],
        template_name=template_data["template_name"],
        pob_type=template_data["pob_type"],
        recognition_method=template_data["recognition_method"],
        recognition_basis=template_data.get("recognition_basis", "OVER_TIME"),
        term_source=template_data.get("term_source", "CONTRACT_LINE"),
        is_allocatable=template_data.get("is_allocatable", True),
        is_seed_pob=template_data.get("is_seed_pob", False),
        vc_types_enabled=template_data.get("vc_types_enabled"),
        offset_accounting_enabled=template_data.get("offset_accounting_enabled", False),
        second_level_allocation_enabled=template_data.get("second_level_allocation_enabled", False),
        description=template_data.get("description"),
    )

    db.add(template)
    await db.commit()

    return {"id": str(template.id), "message": "POB template created successfully"}


# ============================================================================
# POB ASSIGNMENT RULES
# ============================================================================

@router.get("/pob-rules", response_model=List[dict])
async def list_pob_assignment_rules(
    db: AsyncSession = Depends(get_session),
):
    """List POB assignment rules."""
    result = await db.execute(
        select(POBAssignmentRule)
        .where(POBAssignmentRule.is_deleted == False)
        .order_by(POBAssignmentRule.priority_order)
    )
    rules = list(result.scalars().all())

    return [
        {
            "id": str(r.id),
            "rule_name": r.rule_name,
            "priority_order": r.priority_order,
            "condition_field": r.condition_field,
            "condition_operator": r.condition_operator,
            "condition_value": r.condition_value,
            "pob_template_id": str(r.pob_template_id),
            "is_active": r.is_active,
        }
        for r in rules
    ]


@router.post("/pob-rules", status_code=status.HTTP_201_CREATED)
async def create_pob_assignment_rule(
    rule_data: dict,
    db: AsyncSession = Depends(get_session),
):
    """Create a new POB assignment rule."""
    from uuid import uuid4

    rule = POBAssignmentRule(
        id=uuid4(),
        tenant_id=UUID("00000000-0000-0000-0000-000000000001"),
        rule_name=rule_data["rule_name"],
        priority_order=rule_data.get("priority_order", 0),
        condition_field=rule_data["condition_field"],
        condition_operator=rule_data["condition_operator"],
        condition_value=rule_data["condition_value"],
        pob_template_id=UUID(rule_data["pob_template_id"]),
        description=rule_data.get("description"),
    )

    db.add(rule)
    await db.commit()

    return {"id": str(rule.id), "message": "POB assignment rule created successfully"}


# ============================================================================
# SSP CATALOG
# ============================================================================

@router.get("/ssp/catalog", response_model=List[dict])
async def list_ssp_catalog(
    item_identifier: Optional[str] = Query(default=None),
    obligation_type: Optional[str] = Query(default=None),
    currency: Optional[str] = Query(default=None),
    effective_date: Optional[str] = Query(default=None),
    db: AsyncSession = Depends(get_session),
):
    """List SSP catalog entries."""
    query = select(SSPCatalog).where(SSPCatalog.is_deleted == False)

    if item_identifier:
        query = query.where(SSPCatalog.item_identifier.ilike(f"%{item_identifier}%"))
    if obligation_type:
        query = query.where(SSPCatalog.obligation_type == obligation_type)
    if currency:
        query = query.where(SSPCatalog.currency_code == currency)
    if effective_date:
        eff_date = date.fromisoformat(effective_date)
        query = query.where(
            and_(
                SSPCatalog.effective_start_date <= eff_date,
                or_(SSPCatalog.effective_end_date >= eff_date, SSPCatalog.effective_end_date.is_(None))
            )
        )

    query = query.order_by(SSPCatalog.item_identifier)

    result = await db.execute(query)
    items = list(result.scalars().all())

    return [
        {
            "id": str(i.id),
            "item_identifier": i.item_identifier,
            "item_name": i.item_name,
            "obligation_type": i.obligation_type,
            "currency_code": i.currency_code,
            "effective_start_date": i.effective_start_date.isoformat(),
            "effective_end_date": i.effective_end_date.isoformat() if i.effective_end_date else None,
            "ssp_floor": float(i.ssp_floor),
            "ssp_midpoint": float(i.ssp_midpoint),
            "ssp_ceiling": float(i.ssp_ceiling),
            "ssp_method": i.ssp_method,
            "confidence_score": float(i.confidence_score) if i.confidence_score else None,
            "sample_size": i.sample_size,
            "version": i.version,
        }
        for i in items
    ]


@router.post("/ssp/catalog", status_code=status.HTTP_201_CREATED)
async def create_ssp_catalog_entry(
    ssp_data: dict,
    db: AsyncSession = Depends(get_session),
):
    """Create a new SSP catalog entry."""
    from uuid import uuid4

    entry = SSPCatalog(
        id=uuid4(),
        tenant_id=UUID("00000000-0000-0000-0000-000000000001"),
        item_identifier=ssp_data["item_identifier"],
        item_name=ssp_data["item_name"],
        obligation_type=ssp_data["obligation_type"],
        currency_code=ssp_data.get("currency_code", "USD"),
        effective_start_date=date.fromisoformat(ssp_data["effective_start_date"]),
        effective_end_date=date.fromisoformat(ssp_data["effective_end_date"]) if ssp_data.get("effective_end_date") else None,
        ssp_floor=Decimal(str(ssp_data["ssp_floor"])),
        ssp_midpoint=Decimal(str(ssp_data["ssp_midpoint"])),
        ssp_ceiling=Decimal(str(ssp_data["ssp_ceiling"])),
        ssp_method=ssp_data.get("ssp_method", "MANUAL"),
        confidence_score=Decimal(str(ssp_data["confidence_score"])) if ssp_data.get("confidence_score") else None,
        sample_size=ssp_data.get("sample_size"),
        version=1,
    )

    db.add(entry)
    await db.commit()

    return {"id": str(entry.id), "message": "SSP catalog entry created successfully"}


@router.post("/ssp/catalog/bulk", status_code=status.HTTP_201_CREATED)
async def bulk_upload_ssp_catalog(
    items: List[dict],
    db: AsyncSession = Depends(get_session),
):
    """Bulk upload SSP catalog entries."""
    from ..services.ssp_catalog import SSPCatalogService

    tenant_id = UUID("00000000-0000-0000-0000-000000000001")
    service = SSPCatalogService(db, tenant_id)

    success_count, errors = await service.bulk_upload(items)

    return {
        "success_count": success_count,
        "error_count": len(errors),
        "errors": errors[:10] if errors else [],  # Return first 10 errors
    }


# ============================================================================
# VC RULES
# ============================================================================

@router.get("/vc-rules", response_model=List[dict])
async def list_vc_rules(
    db: AsyncSession = Depends(get_session),
):
    """List variable consideration rules."""
    result = await db.execute(
        select(VCRule).where(VCRule.is_deleted == False)
    )
    rules = list(result.scalars().all())

    return [
        {
            "id": str(r.id),
            "rule_name": r.rule_name,
            "vc_type": r.vc_type,
            "estimation_method": r.estimation_method,
            "constraint_method": r.constraint_method,
            "formula_expression": r.formula_expression,
            "pob_template_ids": r.pob_template_ids,
            "applies_to": r.applies_to,
            "timing": r.timing,
            "is_active": r.is_active,
        }
        for r in rules
    ]


# ============================================================================
# HOLDS
# ============================================================================

@router.get("/holds", response_model=List[dict])
async def list_revenue_holds(
    db: AsyncSession = Depends(get_session),
):
    """List revenue hold definitions."""
    result = await db.execute(
        select(RevenueHold).where(RevenueHold.is_deleted == False)
    )
    holds = list(result.scalars().all())

    return [
        {
            "id": str(h.id),
            "hold_name": h.hold_name,
            "hold_code": h.hold_code,
            "hold_level": h.hold_level,
            "hold_reason": h.hold_reason,
            "auto_release_condition": h.auto_release_condition,
            "requires_approval": h.requires_approval,
            "is_system_hold": h.is_system_hold,
            "is_active": h.is_active,
        }
        for h in holds
    ]


# ============================================================================
# APPROVAL RULES
# ============================================================================

@router.get("/approval-rules", response_model=List[dict])
async def list_approval_rules(
    db: AsyncSession = Depends(get_session),
):
    """List revenue approval rules."""
    result = await db.execute(
        select(RevenueApprovalRule).where(RevenueApprovalRule.is_deleted == False)
    )
    rules = list(result.scalars().all())

    return [
        {
            "id": str(r.id),
            "rule_name": r.rule_name,
            "approval_type": r.approval_type,
            "threshold_amount": float(r.threshold_amount),
            "threshold_currency": r.threshold_currency,
            "approver_role": r.approver_role,
            "approval_levels": r.approval_levels,
            "escalation_days": r.escalation_days,
            "is_active": r.is_active,
        }
        for r in rules
    ]