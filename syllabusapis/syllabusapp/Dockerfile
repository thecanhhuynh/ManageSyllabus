FROM python:3.11-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

WORKDIR /app

RUN apt-get update && apt-get install -y --no-install-recommends \
    curl \
    && rm -rf /var/lib/apt/lists/*

COPY requirements.txt /app/
RUN pip install --no-cache-dir -r requirements.txt

COPY . /app/
RUN mkdir -p /app/media && python manage.py collectstatic --noinput

EXPOSE 8000

CMD ["uvicorn", "syllabusapp.asgi:application", "--host", "0.0.0.0", "--port", "8000"]
