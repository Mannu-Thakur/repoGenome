from fastapi import APIRouter, Depends, HTTPException
import uuid
from pydantic import BaseModel, ConfigDict
from app.application.services.ai_service import AIService, FinalResponse, get_ai_service

router = APIRouter(prefix="/repositories/{repository_id}/query", tags=["queries"])

class QueryRequest(BaseModel):
    model_config = ConfigDict(frozen=True)
    query: str

@router.post("", response_model=FinalResponse)
async def execute_query(
    repository_id: uuid.UUID,
    request: QueryRequest,
    ai_service: AIService = Depends(get_ai_service)
) -> FinalResponse:
    try:
        response = await ai_service.process_query(request.query, repository_id)
        return response
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))
