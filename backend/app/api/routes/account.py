from fastapi import APIRouter, Depends, Request, Response
from sqlalchemy.orm import Session

from app.api.dependencies import get_current_user, session_token
from app.core.config import get_settings
from app.database.models import User
from app.database.session import get_db
from app.schemas.auth import PasswordChangeRequest, ProfileUpdateRequest, UserOut
from app.services import auth_service

router = APIRouter(prefix="/api/v1/account", tags=["compte"])


@router.put("/profile", response_model=UserOut, response_model_by_alias=True)
def update_profile(body: ProfileUpdateRequest, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    return auth_service.update_profile(db, user, body.name, body.email)


@router.put("/password", status_code=204)
def change_password(body: PasswordChangeRequest, request: Request, user: User = Depends(get_current_user),
                    db: Session = Depends(get_db)):
    auth_service.change_password(db, user, body.current_password, body.new_password, session_token(request))
    return Response(status_code=204)


@router.delete("", status_code=204)
def delete_account(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    """Désactive le compte, révoque sessions et clés. Les données comptables sont conservées."""
    auth_service.deactivate_account(db, user)
    response = Response(status_code=204)
    response.delete_cookie(get_settings().session_cookie_name, path="/")
    return response
