# Apify base image ships Python 3.12 with the SDK; the collector itself is stdlib-only.
FROM apify/actor-python:3.12

COPY requirements.txt ./
RUN pip install --no-cache-dir -r requirements.txt

COPY . ./

RUN echo "Python version:" && python3 --version

CMD ["python3", "-m", "src.main"]
