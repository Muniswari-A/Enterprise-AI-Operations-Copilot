from typing import Optional, List
from pydantic import BaseModel, ConfigDict
from app.schemas.permission import PermissionRead


class RoleBase(BaseModel):
    name: str
    description: Optional[str] = None


class RoleCreate(RoleBase):
    pass


class RoleUpdate(BaseModel):
    name: Optional[str] = None
    description: Optional[str] = None


class RoleRead(RoleBase):
    id: int
    permissions: List[PermissionRead] = []

    model_config = ConfigDict(from_attributes=True)
