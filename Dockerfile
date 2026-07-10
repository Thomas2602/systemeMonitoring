FROM python:3.12-slim

# Utilisateur non-root : réduit l'impact si le conteneur est compromis
RUN useradd --create-home --shell /bin/false appuser

WORKDIR /app

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY app ./app
COPY scripts ./scripts

RUN chown -R appuser:appuser /app
USER appuser

EXPOSE 8000

# En production, faire tourner derrière un reverse proxy TLS (Nginx/Traefik/Caddy),
# ne jamais exposer directement le port 8000 en HTTP sur Internet.
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
