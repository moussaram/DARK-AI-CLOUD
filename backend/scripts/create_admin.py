"""Crée (ou promeut) un administrateur : python scripts/create_admin.py email@exemple.com "Nom"
Le mot de passe est saisi de façon masquée (ou fourni par ADMIN_PASSWORD pour l'automatisation)."""
import getpass
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from app.core.security import hash_password  # noqa: E402
from app.database.session import get_session_factory  # noqa: E402
from app.schemas.auth import RegisterRequest  # noqa: E402
from app.services import audit_service, auth_service  # noqa: E402


def main() -> int:
    if len(sys.argv) < 2:
        print(__doc__)
        return 2
    email = sys.argv[1]
    name = sys.argv[2] if len(sys.argv) > 2 else "Administrateur"
    password = os.environ.get("ADMIN_PASSWORD") or getpass.getpass("Mot de passe : ")
    data = RegisterRequest(name=name, email=email, password=password)  # mêmes règles de validation que l'API
    with get_session_factory()() as db:
        user = auth_service.get_user_by_email(db, data.email)
        if user:
            user.role = "admin"
            user.password_hash = hash_password(data.password)
            user.is_active = True
        else:
            user = auth_service.register_user(db, name=data.name, email=data.email, password=data.password)
            user.role = "admin"
        audit_service.record(db, "admin.bootstrap", actor_id=user.id, target_type="user", target_id=str(user.id))
        db.commit()
    print(f"Administrateur prêt : {data.email}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
