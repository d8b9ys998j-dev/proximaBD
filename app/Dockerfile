FROM python:3.12-slim
WORKDIR /opt/app
RUN pip install --no-cache-dir flask==3.0.3
COPY app.py .
VOLUME ["/data"]
EXPOSE 8080
CMD ["python", "app.py"]
