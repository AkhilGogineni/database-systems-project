FROM python:3.12-slim
WORKDIR /app
ENV PYTHONUNBUFFERED=1
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY app ./app
COPY run.py .
# Cloud Run sets $PORT; 3 workers so several users can log workouts at once
CMD exec gunicorn -w 3 -b :$PORT --timeout 60 run:app
