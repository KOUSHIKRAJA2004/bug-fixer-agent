FROM python:3.12-slim

WORKDIR /sandbox

RUN apt-get update && apt-get install -y docker.io && rm -rf /var/lib/apt/lists/*

COPY app/sandbox/requirements_sandbox.txt .
RUN pip install --no-cache-dir -r requirements_sandbox.txt

CMD ["tail", "-f", "/dev/null"]
