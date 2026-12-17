FROM python:3.12-slim
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 PIP_NO_CACHE_DIR=1
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt && useradd --uid 10001 --no-create-home --shell /usr/sbin/nologin rag
COPY app.py .
COPY static ./static
USER 10001
EXPOSE 8095
HEALTHCHECK NONE
CMD ["python", "app.py"]
