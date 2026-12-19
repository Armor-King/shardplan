FROM python:3.12-slim
COPY . /opt/shard
RUN pip install /opt/shard
WORKDIR /tmp
ENV PYTHONDONTWRITEBYTECODE=1
USER 65532:65532
CMD ["uvicorn","fleet.server:app","--host","0.0.0.0","--port","8000"]
