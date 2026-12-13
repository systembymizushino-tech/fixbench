# Reproducible task environment: the service, its tests and the harness.
#   docker build -t fixbench .
#   docker run --rm fixbench                                  # validate every task
#   docker run --rm -v "$PWD/work:/work" fixbench build T004 --out /work/T004
FROM python:3.11-slim
WORKDIR /fixbench
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY . .
ENTRYPOINT ["python", "-m", "harness"]
CMD ["validate"]
