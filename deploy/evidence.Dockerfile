FROM python:3.11-slim
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 PORT=8000
WORKDIR /app
COPY enterprise-requirements.lock .
RUN pip install --no-cache-dir --disable-pip-version-check -r enterprise-requirements.lock
COPY enterprise_core ./enterprise_core
COPY audit_reporting.py audit_verification.py risk_intelligence.py ./
USER 65532:65532
EXPOSE 8000
CMD ["sh", "-ec", "exec python -m uvicorn enterprise_core.api:create_hosted_app --factory --host 0.0.0.0 --port \"$PORT\" --no-access-log"]
