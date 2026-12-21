from fastapi import APIRouter, Depends, Request, Response
from sqlalchemy.orm import Session

from app.api.dependencies import auth_rate_limit, get_current_user, session_token, verify_origin
from app.core.config import get_settings
from app.core.email import EmailSender, get_email_sender
from app.database.models import User
from app.database.session import get_db
from app.schemas.auth import ForgotPasswordRequest, LoginRequest, RegisterRequest, ResetPasswordRequest, UserOut
from app.services import auth_service

router = APIRouter(prefix="/api/v1/auth", tags=["authentification"])


def _set_cookie(response: Response, token: str) -> None:
    s = get_settings()
    response.set_cookie(
        s.session_cookie_name, token, max_age=s.session_ttl_hours * 3600,
        httponly=True, secure=s.cookie_secure, samesite="lax", path="/",
    )


@router.post("/register", response_model=UserOut, status_code=201, response_model_by_alias=True,
             dependencies=[Depends(auth_rate_limit), Depends(verify_origin)])
def register(body: RegisterRequest, request: Request, response: Response, db: Session = Depends(get_db)):
    user = auth_service.register_user(db, name=body.name, email=body.email, password=body.password)
    _set_cookie(response, auth_service.create_session(db, user, request.headers.get("user-agent")))
    return user


@router.post("/login", response_model=UserOut, response_model_by_alias=True,
             dependencies=[Depends(auth_rate_limit), Depends(verify_origin)])
def login(body: LoginRequest, request: Request, response: Response, db: Session = Depends(get_db)):
    user = auth_service.authenticate(db, email=body.email, password=body.password)
    _set_cookie(response, auth_service.create_session(db, user, request.headers.get("user-agent")))
    return user


@router.post("/logout", status_code=204, dependencies=[Depends(verify_origin)])
def logout(request: Request, db: Session = Depends(get_db)):
    token = session_token(request)
    if token:
        auth_service.revoke_session(db, token)
    response = Response(status_code=204)
    response.delete_cookie(get_settings().session_cookie_name, path="/")
    return response


@router.get("/me", response_model=UserOut, response_model_by_alias=True)
def me(user: User = Depends(get_current_user)):
    return user


@router.post("/forgot-password", status_code=202, dependencies=[Depends(auth_rate_limit), Depends(verify_origin)])
def forgot_password(body: ForgotPasswordRequest, db: Session = Depends(get_db),
                    sender: EmailSender = Depends(get_email_sender)):
    auth_service.request_password_reset(db, body.email, sender)
    return {"message": "Si un compte existe avec cette adresse, un lien de réinitialisation a été envoyé."}


@router.post("/reset-password", status_code=204, dependencies=[Depends(auth_rate_limit), Depends(verify_origin)])
def reset_password(body: ResetPasswordRequest, db: Session = Depends(get_db)):
    auth_service.reset_password(db, body.token, body.password)
    return Response(status_code=204)
