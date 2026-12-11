FROM python:3.11-slim
WORKDIR /opt/chemrail
COPY src ./src
ENV PYTHONPATH=/opt/chemrail/src PYTHONDONTWRITEBYTECODE=1 CHEMRAIL_LEDGER=/counter/chemrail.sqlite3
RUN mkdir /counter
EXPOSE 23551
CMD ["python3", "-m", "chemrail", "serve", "--host", "0.0.0.0", "--port", "23551"]
