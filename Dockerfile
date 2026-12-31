# The recipe for the image: Python, the libraries and the service in one package that runs on any host.
# It has three parts. A release only builds "libraries" and "service", so nothing from "test" ends up in it.

# Same Python version as the CI. "slim" leaves out compilers and other tools we don't need.
# The sha256 is the fingerprint of the image: a name can point to another image tomorrow, a fingerprint can't.
# Dependabot tells us when there is a newer one. Keep all three numbers (3.14.11): it may not notice with only 3.14.
FROM python:3.14.11-slim@sha256:6d1ef73b35eb9aa9e2e268517bc82e2e8ec7a74dbac397b46c70b020331084d0 AS libraries
WORKDIR /service

# Print log lines right away instead of keeping them in a buffer, and write no .pyc cache files.
ENV PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1

# Let all threads share one block of memory. Otherwise each thread keeps its own, and several large requests at once
# need more than the 3 GB from the README.
ENV MALLOC_ARENA_MAX=1

# Libraries first: Docker caches each step, so they are only downloaded again when requirements.txt changes.
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Only for running the tests: compose.yaml adds the code and the tests themselves.
FROM libraries AS test
COPY requirements-test.txt .
RUN pip install --no-cache-dir -r requirements-test.txt

# The image we release. Keep it last: that is the part Docker builds if you don't name one.
FROM libraries AS service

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
