# AgriLens demo image: stdlib server + SQLite, data on a volume.
#   docker build -t agrilens .
#   docker run -p 8000:8000 -v agrilens-data:/app/data agrilens
FROM python:3.12-slim
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY app.py .
COPY agrilens ./agrilens
ENV AGRILENS_DB=/app/data/agrilens.db AGRILENS_DATA=/app/data
VOLUME ["/app/data"]
EXPOSE 8000
HEALTHCHECK --interval=30s --timeout=3s \
  CMD python -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/health')"
CMD ["python", "app.py", "--host", "0.0.0.0", "--port", "8000"]
