FROM python:3.12-slim

# create a non-root to run the app
RUN groupadd -r -g 1001 appgroup && useradd -r -m -l -u 1001 -g appgroup appuser

# create a directory to store the source code
WORKDIR /app

# copy over the requirements.txt file
COPY requirements.txt .

# copy the entrypoint.sh that sets up the multiprocess dir for prometheus and gunicorn
COPY entrypoint.sh /usr/local/bin/
RUN chmod +x /usr/local/bin/entrypoint.sh

# install the required packages with pip. No cache to keep the image small
RUN pip install --no-cache-dir -r requirements.txt

# copy over the source code
COPY app.py gunicorn_config.py ./

# switch to the non-root user
USER appuser

EXPOSE 5000

# set up the necessary directories and env variables for prometheus to work with gunicorn.
ENV PROMETHEUS_MULTIPROC_DIR=/tmp/prom_multiproc
ENTRYPOINT ["/usr/local/bin/entrypoint.sh"]
CMD ["gunicorn", "-c", "gunicorn_config.py", "--bind", "0.0.0.0:5000", "--workers", "4", "app:app"]


