FROM python:3.12-slim
WORKDIR /app
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 SHOPMATE_PRODUCTION=1
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt && python -m spacy download en_core_web_sm
RUN useradd --create-home shopmate
COPY *.py ./
COPY templates/ ./templates/
USER shopmate
CMD ["gunicorn", "-c", "gunicorn.conf.py", "app:app"]
