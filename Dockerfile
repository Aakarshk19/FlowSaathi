# Single image: FastAPI serves both the API and the static frontend.
FROM python:3.12-slim
ENV PYTHONUNBUFFERED=1 PIP_NO_CACHE_DIR=1 HF_HOME=/app/backend/data/hf
WORKDIR /app/backend
# CPU-only torch keeps the image far smaller than the default CUDA build.
RUN pip install torch --index-url https://download.pytorch.org/whl/cpu
COPY backend/pyproject.toml ./
COPY backend/app ./app
RUN pip install .
COPY backend/ ./
COPY frontend/ /app/frontend/
ENV FRONTEND_DIR=/app/frontend
EXPOSE 8000
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000", "--proxy-headers"]
