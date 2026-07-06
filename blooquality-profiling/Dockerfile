FROM gradle:9.2.0-jdk17 as builder
WORKDIR /deps
COPY deps/build.gradle.kts .
COPY deps/settings.gradle.kts .
RUN gradle bundleJars

FROM spark:3.5.7-java17-python3
USER root
RUN apt-get update && apt-get install -y --no-install-recommends ninja-build && rm -rf /var/lib/apt/lists/*
RUN pip install uv
COPY uv.lock .
COPY pyproject.toml .
RUN uv pip compile pyproject.toml > requirement.txt
RUN pip install -r requirement.txt
USER 185
WORKDIR /bloo
COPY --from=builder /deps/jars/* /opt/spark/jars/
COPY main.py .
COPY analyze.py .
COPY banco_reglas.json .
COPY app app