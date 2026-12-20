FROM python:3.11-slim
ENV PYTHONUNBUFFERED=1 TZ=Asia/Baku
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY bot ./bot
RUN useradd -m botuser && mkdir /data && chown botuser /data
USER botuser
VOLUME /data
CMD ["python", "-m", "bot.main"]
