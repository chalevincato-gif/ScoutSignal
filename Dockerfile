FROM python:3.12-slim
WORKDIR /app
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
COPY requirements-bootstrap.txt requirements.txt ./
RUN python -m pip --disable-pip-version-check install --no-cache-dir --only-binary=:all: --require-hashes -r requirements-bootstrap.txt \
    && python -m pip --disable-pip-version-check install --no-cache-dir -r requirements.txt
COPY scoutsignal ./scoutsignal
COPY migrations ./migrations
COPY alembic.ini .
EXPOSE 8000
CMD ["sh", "-c", "alembic upgrade head && exec uvicorn scoutsignal.api:app --host 0.0.0.0 --port 8000"]

