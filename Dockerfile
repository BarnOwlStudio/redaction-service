# The recipe for the image: Python, the libraries and the service in one package that runs on any host.

# Same Python version as the CI. "slim" leaves out compilers and other tools we don't need.
FROM python:3.14-slim
WORKDIR /service

# Print log lines right away instead of keeping them in a buffer, and write no .pyc cache files.
ENV PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1

# Let all threads share one block of memory. Otherwise each thread keeps its own, and several large requests at once
# need more than the 3 GB from the README.
ENV MALLOC_ARENA_MAX=1

# Libraries first: Docker caches each step, so they are only downloaded again when requirements.txt changes.
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Whoever gets the image must also get the license.
COPY LICENSE .
COPY app app

# Not root: if someone breaks into the service, they are not root in the container.
RUN useradd --system --no-create-home app
USER app

# Documentation only. A host such as Railway passes the port in PORT; it is 8000 everywhere else.
EXPOSE 8000

# --host '' listens on IPv4 and IPv6: some private networks use only IPv6.
# "exec" makes uvicorn the main process, so it receives the stop signal and finishes running requests first.
CMD ["sh", "-c", "exec uvicorn app.main:app --host '' --port ${PORT:-8000}"]
