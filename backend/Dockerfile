FROM python:3.12-slim
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY . .
RUN DJANGO_SECRET_KEY=build-only POSTGRES_PASSWORD=build-only RABBITMQ_USER=build RABBITMQ_PASSWORD=build python manage.py collectstatic --noinput
RUN useradd --uid 10001 --create-home kairos && mkdir -p /app/media && chown -R kairos:kairos /app
USER kairos
CMD ["gunicorn", "config.wsgi:application", "--bind", "0.0.0.0:8000", "--workers", "2", "--timeout", "120"]
