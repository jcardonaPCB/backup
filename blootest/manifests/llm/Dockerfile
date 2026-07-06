FROM ollama/ollama:latest

ENV OLLAMA_HOST=0.0.0.0:11434
ENV OLLAMA_MODELS=/models
ENV OLLAMA_KEEP_ALIVE=-1
ENV OLLAMA_NUM_PARALLEL=1

# Pre-bake the model into the image
RUN ollama serve & until ollama list >/dev/null 2>&1; do sleep 2; done && ollama pull gemma4:e2b
ENTRYPOINT ["ollama", "serve"]

