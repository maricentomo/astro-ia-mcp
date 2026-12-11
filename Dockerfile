# Astro IA – servidor MCP de cálculo (Portal Urano) · GNU AGPL v3
# Rode com UMA réplica: o limite de 1 requisição/s ao Nominatim é controlado dentro do processo.
FROM python:3.13-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PORT=8000

WORKDIR /app

# gcc + g++ + libc6-dev (cabeçalhos da libc, como math.h) para compilar o pyswisseph,
# que tem partes em C e C++ e não tem wheel pronta para Python 3.13
RUN apt-get update && apt-get install -y --no-install-recommends gcc g++ libc6-dev \
    && rm -rf /var/lib/apt/lists/*

COPY requirements.txt constraints.txt ./
RUN pip install --no-cache-dir -r requirements.txt -c constraints.txt

COPY astro.py geocoder.py server.py ./
COPY ephemeris ./ephemeris
COPY LICENSE THIRD_PARTY_NOTICES.md ./
COPY licenses ./licenses

RUN useradd --create-home appuser
USER appuser

EXPOSE 8000
HEALTHCHECK --interval=30s --timeout=5s --start-period=20s \
    CMD python -c "import urllib.request,os; urllib.request.urlopen(f'http://127.0.0.1:{os.environ.get(\"PORT\",\"8000\")}/health', timeout=4)"

CMD ["python", "server.py"]
