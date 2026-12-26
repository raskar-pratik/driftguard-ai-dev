FROM python:3.12-slim
WORKDIR /app
COPY requirements.lock.txt .
RUN pip install --no-cache-dir -r requirements.lock.txt streamlit
COPY src ./src
COPY dashboard ./dashboard
ENV PYTHONPATH=/app/src DRIFTGUARD_DB=/data/driftguard.db
RUN useradd -m app && mkdir -p /data && chown app /data
USER app
EXPOSE 8000 8501
HEALTHCHECK CMD python -c "import urllib.request;urllib.request.urlopen('http://localhost:8000/health')"
CMD ["uvicorn","driftguard.serve.app:app","--host","0.0.0.0","--port","8000"]
