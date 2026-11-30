# FastAPI backend (CPU-only). NOTE: written but NOT built in the authoring sandbox (no Docker, no network).
FROM python:3.12-slim
ENV PYTHONUNBUFFERED=1 PIP_NO_CACHE_DIR=1
WORKDIR /app
COPY requirements.txt requirements-api.txt ./
RUN pip install -r requirements-api.txt
COPY . .
RUN python -m smell_lab.cli verify
ENV SMELL_LAB_CORS_ORIGINS=http://localhost:3000,http://127.0.0.1:3000
EXPOSE 8000
HEALTHCHECK CMD python -c "import urllib.request;urllib.request.urlopen('http://127.0.0.1:8000/api/v1/health')"
CMD ["python", "-m", "api", "--host", "0.0.0.0", "--port", "8000"]
