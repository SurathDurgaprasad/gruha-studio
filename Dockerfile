# Gruha Studio web studio for a free Hugging Face Space (Docker SDK, CPU basic).
# Serves the studio form, POST /api/draft (Claude copy with the visitor's own key) and POST /api/publish
# (listing page, brochure PDF, reel video). No secrets live in this image; visitors bring their own key.
FROM python:3.12-slim
WORKDIR /app
RUN pip install --no-cache-dir reportlab==5.1.3 Pillow==13.0.0 imageio-ffmpeg==0.8.2 "anthropic>=0.40"
# Spaces run the container as uid 1000
RUN useradd --create-home --uid 1000 user && mkdir -p /tmp/work && chown user /tmp/work
COPY --chown=user realestate_studio ./realestate_studio
COPY --chown=user demo ./demo
USER user
ENV PORT=7860 PYTHONUNBUFFERED=1
EXPOSE 7860
CMD ["sh", "-c", "exec python -m realestate_studio serve --host 0.0.0.0 --port ${PORT:-7860} --work /tmp/work"]
