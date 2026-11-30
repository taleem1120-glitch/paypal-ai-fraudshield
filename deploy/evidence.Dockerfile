FROM python:3.11-alpine3.24
RUN apk upgrade --no-cache && apk add --no-cache libstdc++
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 PORT=8000
WORKDIR /app
COPY enterprise-requirements.lock .
RUN python -m pip install --no-cache-dir --disable-pip-version-check --upgrade pip 'setuptools>=78.1.1' 'wheel>=0.46.2' 'jaraco.context>=6.1.0' \
    && python -m pip install --no-cache-dir --disable-pip-version-check --only-binary=:all: -c enterprise-requirements.lock \
        auth0-api-python fastapi uvicorn sqlalchemy 'psycopg[binary]' 'PyJWT[crypto]' \
    && python -m pip uninstall -y setuptools wheel jaraco.context backports.tarfile \
    && python -m pip check \
    && rm -rf /usr/local/lib/python3.11/ensurepip \
    && python -m pip uninstall -y pip \
    && python -c 'import importlib.util; assert all(importlib.util.find_spec(p) is None for p in ("pip", "setuptools", "wheel", "ensurepip"))'
COPY enterprise_core ./enterprise_core
COPY audit_reporting.py audit_verification.py risk_intelligence.py ./
USER 65532:65532
EXPOSE 8000
CMD ["sh", "-ec", "exec python -m uvicorn enterprise_core.api:create_hosted_app --factory --host 0.0.0.0 --port \"$PORT\" --no-access-log"]
