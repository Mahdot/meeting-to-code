# A sealed box containing Python and our app, so it runs the same everywhere.
FROM python:3.13-slim
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY . .

# Don't run as the all-powerful "root" user.
RUN useradd --create-home appuser && mkdir -p data && chown appuser data
USER appuser

# AI calls are slow, so allow long requests.
CMD gunicorn app:app --workers 1 --threads 4 --timeout 600 --bind 0.0.0.0:${PORT:-10000}
