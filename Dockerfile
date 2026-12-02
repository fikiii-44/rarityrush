FROM python:3.12-slim
ENV PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1
WORKDIR /app
COPY requirements.txt ./
RUN pip install --no-cache-dir -r requirements.txt
COPY server.py database.py competitive.py staff.py staff.js expansion.py expansion.js build.py template.html themes.json ./
RUN python build.py && useradd --create-home --uid 10001 appuser
USER appuser
CMD ["python", "server.py"]
