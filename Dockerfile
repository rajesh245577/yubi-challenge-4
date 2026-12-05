FROM python:3.12.8-slim
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 PYTHONPATH=/app/src
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY . .
# Default: audit 100,000 synthetic calls, evaluate vs ground truth, print report (well under 3 min).
CMD ["python", "-m", "voiceaudit", "run", "--calls", "100000", "--out", "/app/out"]
