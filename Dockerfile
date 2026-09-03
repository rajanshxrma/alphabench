FROM python:3.12-slim

WORKDIR /app

# System deps for pyarrow/duckdb wheels build cleanly on slim images.
RUN apt-get update && apt-get install -y --no-install-recommends \
    build-essential \
    && rm -rf /var/lib/apt/lists/*

COPY pyproject.toml requirements.txt ./
RUN pip install --no-cache-dir -r requirements.txt

COPY . .
RUN pip install --no-cache-dir -e .

# Default: run the full test suite (unit + integration + property) against
# the committed fixture data -- no network access required.
CMD ["pytest", "-v"]
