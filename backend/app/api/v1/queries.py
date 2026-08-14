from fastapi import APIRouter, Depends, HTTPException
import uuid
from pydantic import BaseModel, ConfigDict
from app.application.services.ai_service import AIService, FinalResponse

router = APIRouter(prefix="/repositories/{repository_id}/query", tags=["queries"])

class QueryRequest(BaseModel):
    model_config = ConfigDict(frozen=True)
    query: str

@router.post("", response_model=FinalResponse)
async def execute_query(
    repository_id: uuid.UUID,
    request: QueryRequest,
    # In a real app we'd inject this via Fastapi Depends
    ai_service: AIService = Depends()
) -> FinalResponse:
    try:
        response = await ai_service.process_query(request.query, repository_id)
        return response
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))
