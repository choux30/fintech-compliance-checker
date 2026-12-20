FROM python:3.12-slim
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
WORKDIR /srv/checker
COPY pyproject.toml alembic.ini ./
COPY app app
COPY scripts scripts
COPY generator generator
RUN pip install --no-cache-dir . && useradd --create-home checker
COPY alembic alembic
COPY fixtures fixtures
COPY docs docs
COPY web web
USER checker
EXPOSE 8000
CMD ["uvicorn","app.main:app","--host","0.0.0.0","--port","8000"]
