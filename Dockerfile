# Studio pipeline (draft, approve, publish: listing page, brochure PDF, reel video).
# Runs behind the Cloudflare Worker in deploy/worker.js, which is the only thing that can reach it.
FROM python:3.12-slim
WORKDIR /app
RUN pip install --no-cache-dir reportlab==5.1.3 Pillow==13.0.0 qrcode==8.3.1 imageio-ffmpeg==0.8.2
COPY realestate_studio ./realestate_studio
COPY demo ./demo
RUN useradd --create-home studio && mkdir -p /tmp/work && chown studio /tmp/work
USER studio
EXPOSE 8080
CMD ["python", "-m", "realestate_studio", "serve", "--host", "0.0.0.0", "--port", "8080", "--work", "/tmp/work"]
