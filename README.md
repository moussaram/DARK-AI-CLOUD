# DARK AI CLOUD

Plateforme SaaS de modèles d'IA (Text, Code, Image, Video).

- `frontend/` : application Next.js complète (voir [frontend/README.md](frontend/README.md)).
- Le backend FastAPI / PostgreSQL n'est pas inclus : le frontend fonctionne en mode démo (`NEXT_PUBLIC_USE_MOCKS=true`) en attendant.

```bash
cd frontend && cp .env.example .env.local && npm install && npm run dev
```
