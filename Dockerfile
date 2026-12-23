ARG PYTHON_IMAGE=python:3.14.2-alpine3.23

FROM ${PYTHON_IMAGE} AS dependencies
WORKDIR /build
COPY requirements.txt .
RUN python -m venv --without-pip /opt/venv \
    && python -m pip --python /opt/venv install --no-cache-dir --no-compile -r requirements.txt

FROM ${PYTHON_IMAGE}
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1
WORKDIR /app
RUN addgroup -S app \
    && adduser -S -G app app \
    && mkdir /data \
    && touch /data/.keep \
    && chown -R app:app /data
COPY --from=dependencies /opt/venv /opt/venv
COPY app.py .
USER app
EXPOSE 8080
CMD ["/opt/venv/bin/python", "app.py"]
