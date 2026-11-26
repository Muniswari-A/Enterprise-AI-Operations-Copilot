from datetime import datetime, timezone
from typing import Optional, List
from sqlalchemy import select, update
from sqlalchemy.orm import Session

from app.models.refresh_token import RefreshToken
from app.repositories.base import BaseRepository
from pydantic import BaseModel


class RefreshTokenCreate(BaseModel):
    user_id: int
    jti: str
    token_hash: str
    expires_at: datetime


class RefreshTokenUpdate(BaseModel):
    is_revoked: Optional[bool] = None
    revoked_at: Optional[datetime] = None


class RefreshTokenRepository(BaseRepository[RefreshToken, RefreshTokenCreate, RefreshTokenUpdate]):
    def __init__(self):
        super().__init__(RefreshToken)

    def get_by_jti(self, db: Session, jti: str) -> Optional[RefreshToken]:
        stmt = select(RefreshToken).where(RefreshToken.jti == jti)
        return db.scalar(stmt)

    def create_token(
        self,
        db: Session,
        *,
        user_id: int,
        jti: str,
        token_hash: str,
        expires_at: datetime
    ) -> RefreshToken:
        token_obj = RefreshToken(
            user_id=user_id,
            jti=jti,
            token_hash=token_hash,
            expires_at=expires_at,
            is_revoked=False,
        )
        db.add(token_obj)
        try:
            db.commit()
            db.refresh(token_obj)
            return token_obj
        except Exception:
            db.rollback()
            raise

    def atomic_claim_and_revoke(self, db: Session, jti: str) -> bool:
        """
        Atomically revoke an active token if and only if it is currently unrevoked.
        Returns True if this operation successfully transitioned the token to revoked.
        Returns False if the token was already revoked (indicating concurrent rotation or reuse).
        """
        now = datetime.now(timezone.utc)
        stmt = (
            update(RefreshToken)
            .where(RefreshToken.jti == jti, RefreshToken.is_revoked == False)
            .values(is_revoked=True, revoked_at=now)
        )
        result = db.execute(stmt)
        try:
            db.commit()
            return result.rowcount > 0
        except Exception:
            db.rollback()
            raise

    def revoke_by_jti(self, db: Session, jti: str) -> Optional[RefreshToken]:
        token_obj = self.get_by_jti(db, jti)
        if token_obj and not token_obj.is_revoked:
            token_obj.is_revoked = True
            token_obj.revoked_at = datetime.now(timezone.utc)
            db.add(token_obj)
            try:
                db.commit()
                db.refresh(token_obj)
            except Exception:
                db.rollback()
                raise
        return token_obj

    def revoke_all_for_user(self, db: Session, user_id: int) -> int:
        now = datetime.now(timezone.utc)
        stmt = (
            update(RefreshToken)
            .where(RefreshToken.user_id == user_id, RefreshToken.is_revoked == False)
            .values(is_revoked=True, revoked_at=now)
        )
        result = db.execute(stmt)
        try:
            db.commit()
            return result.rowcount
        except Exception:
            db.rollback()
            raise


refresh_token_repository = RefreshTokenRepository()
