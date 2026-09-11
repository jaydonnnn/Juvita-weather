FROM python:3.12-slim
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt && useradd --system --uid 10001 rain && mkdir /data && chown rain /data
COPY knmi.py service.py ./
USER rain
ENV RAIN_DATA_DIR=/data
EXPOSE 8787
CMD ["uvicorn", "service:app", "--host", "0.0.0.0", "--port", "8787", "--workers", "1", "--no-access-log"]
