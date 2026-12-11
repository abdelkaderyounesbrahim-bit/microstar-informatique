from fastapi import Depends, HTTPException, Request
from sqlalchemy.orm import Session

from database.session import get_db
from database.models import AdminUser
from backend.app.core.security import get_admin


def require_admin(request: Request, db: Session = Depends(get_db)) -> AdminUser:
    admin = get_admin(request, db)
    if not admin:
        raise HTTPException(status_code=401, detail="admin_required")
    request.state.admin_user_id = admin.id
    return admin

