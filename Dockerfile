FROM python:3.12-slim
ENV PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1 QUANTLAB_ROOT=/var/lib/quantlab
WORKDIR /app
RUN useradd --system --uid 10001 --create-home quantlab && mkdir -p /var/lib/quantlab && chown quantlab:quantlab /var/lib/quantlab
COPY quantlab/ /app/quantlab/
COPY examples/ /app/examples/
COPY tests/ /app/tests/
USER quantlab
EXPOSE 8765
HEALTHCHECK --interval=15s --timeout=3s --start-period=5s --retries=3 CMD ["python","-c","import urllib.request; urllib.request.urlopen('http://127.0.0.1:8765/api/health',timeout=2).read()"]
ENTRYPOINT ["python","-m","quantlab.platform"]
CMD ["serve","--bind","0.0.0.0"]
