# Apify base image ships Python 3.12 with the SDK; the collector needs only requests (stdlib + requests).
FROM apify/actor-python:3.12

COPY requirements.txt ./
RUN pip install --no-cache-dir -r requirements.txt

COPY . ./

# The vendored collector lives in ./src/b2b_feed, so src/ must be importable
# from the CMD below (`python3 -m src.main`).
ENV PYTHONPATH=/usr/src/app/src

RUN echo "Python version:" && python3 --version

CMD ["python3", "-m", "src.main"]
