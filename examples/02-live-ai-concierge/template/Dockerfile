FROM python:3.13-slim
WORKDIR /app
ENV PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=0 SESSIONS_DB=/tmp/sessions.db
COPY pyproject.toml README.md ./
COPY src ./src
COPY spec ./spec
RUN pip install --no-cache-dir . && python -m compileall -q /usr/local/lib/python3.13/site-packages src
CMD ["sh", "-c", "exec concierge --host 0.0.0.0 --port ${PORT:-8080}"]
