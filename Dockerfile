# Dockerfile racine : permet à Render (ou docker build .) de construire le backend sans configuration spéciale.
# Le contexte est la racine du dépôt ; seul backend/ est copié (le frontend n'est pas inclus).
# Équivalent : docker build -f backend/Dockerfile backend
FROM python:3.12-slim
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
WORKDIR /srv
COPY backend/requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
RUN useradd --create-home --uid 10001 app
COPY --chown=app:app backend/ .
RUN mkdir -p /srv/storage && chown app:app /srv/storage
USER app
EXPOSE 8000
CMD ["sh", "scripts/start.sh"]
