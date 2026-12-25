FROM python:3.12-slim
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
WORKDIR /app
COPY energyforecast/ /app/energyforecast/
RUN python -m energyforecast.demo /opt/energy-demo \
    && chmod -R a-w /opt/energy-demo
USER 10001:10001
EXPOSE 8765
HEALTHCHECK --interval=5s --timeout=3s --start-period=10s --retries=3 CMD ["python", "-c", "from urllib.request import urlopen; urlopen('http://127.0.0.1:8765/api/health', timeout=2).close()"]
CMD ["python", "-m", "energyforecast.container"]
