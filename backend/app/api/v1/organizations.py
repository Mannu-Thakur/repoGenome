from fastapi import APIRouter, Depends
from pydantic import BaseModel
from app.core.dependencies import get_current_active_user, User

router = APIRouter()

class OrgCreate(BaseModel):
    name: str

class OrgUpdate(BaseModel):
    name: str | None = None

class MemberInvite(BaseModel):
    email: str
    role: str

class MemberUpdate(BaseModel):
    role: str

@router.post("")
async def create_org(org_in: OrgCreate, current_user: User = Depends(get_current_active_user)):
    return {"id": "org-uuid", "name": org_in.name}

@router.get("")
async def list_orgs(current_user: User = Depends(get_current_active_user)):
    return [{"id": "org-uuid", "name": "Test Org"}]

@router.get("/{org_id}")
async def get_org(org_id: str, current_user: User = Depends(get_current_active_user)):
    return {"id": org_id, "name": "Test Org"}

@router.patch("/{org_id}")
async def update_org(org_id: str, org_in: OrgUpdate, current_user: User = Depends(get_current_active_user)):
    return {"id": org_id, "name": org_in.name or "Test Org"}

@router.post("/{org_id}/members")
async def invite_member(org_id: str, member_in: MemberInvite, current_user: User = Depends(get_current_active_user)):
    return {"message": f"Invited {member_in.email} as {member_in.role}"}

@router.delete("/{org_id}/members/{user_id}")
async def remove_member(org_id: str, user_id: str, current_user: User = Depends(get_current_active_user)):
    return {"message": "Member removed"}

@router.patch("/{org_id}/members/{user_id}")
async def change_role(org_id: str, user_id: str, update_in: MemberUpdate, current_user: User = Depends(get_current_active_user)):
    return {"message": f"Role updated to {update_in.role}"}
