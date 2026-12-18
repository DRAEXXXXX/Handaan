from __future__ import annotations

import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query, status

from app.api.dependencies import (
    get_ai_discovery_service,
    get_optional_current_user,
    get_workflow_service,
)
from app.models.base import PricingMethod
from app.models.identity import User
from app.schemas.ai_discovery import (
    AiCriteriaRefineRequest,
    AiDiscoverRequest,
    AiDiscoverResponse,
)
from app.schemas.milestone3 import (
    MarketplaceServiceDetailRead,
    ServiceCategoryDetailRead,
)
from app.services.ai_discovery_service import AiDiscoveryService
from app.services.errors import ValidationError
from app.services.marketplace_workflow_service import MarketplaceWorkflowService
from app.services.slm_adapter import SlmProviderUnavailableError

router = APIRouter(prefix="/api/marketplace", tags=["Marketplace"])

WorkflowDependency = Annotated[
    MarketplaceWorkflowService,
    Depends(get_workflow_service),
]
AiDiscoveryDependency = Annotated[
    AiDiscoveryService,
    Depends(get_ai_discovery_service),
]
OptionalUserDependency = Annotated[
    User | None,
    Depends(get_optional_current_user),
]


@router.get("/categories", response_model=list[ServiceCategoryDetailRead])
def list_categories(service: WorkflowDependency) -> list[ServiceCategoryDetailRead]:
    return service.list_categories()


@router.get("/services", response_model=list[MarketplaceServiceDetailRead])
def list_services(
    service: WorkflowDependency,
    category_slug: str | None = Query(default=None),
    pricing_method: PricingMethod | None = Query(default=None),
    q: str | None = Query(default=None),
) -> list[MarketplaceServiceDetailRead]:
    return service.list_public_services(
        category_slug=category_slug,
        pricing_method=pricing_method,
        query=q,
    )


@router.get("/services/{service_id}", response_model=MarketplaceServiceDetailRead)
def get_service(
    service_id: uuid.UUID,
    service: WorkflowDependency,
) -> MarketplaceServiceDetailRead:
    return service.get_public_service(service_id)


@router.post("/ai-discover", response_model=AiDiscoverResponse)
def ai_discover_services(
    payload: AiDiscoverRequest,
    discovery_service: AiDiscoveryDependency,
    current_user: OptionalUserDependency,
) -> AiDiscoverResponse:
    try:
        return discovery_service.discover(payload, actor=current_user)
    except SlmProviderUnavailableError as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=str(exc),
        ) from exc
    except ValidationError as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=str(exc),
        ) from exc


@router.post("/ai-discover/refine", response_model=AiDiscoverResponse)
def ai_discover_refine(
    payload: AiCriteriaRefineRequest,
    discovery_service: AiDiscoveryDependency,
    current_user: OptionalUserDependency,
) -> AiDiscoverResponse:
    try:
        return discovery_service.refine(payload, actor=current_user)
    except ValidationError as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=str(exc),
        ) from exc
