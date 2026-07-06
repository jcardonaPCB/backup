FROM spark:4.0.1-java21-python3
USER root
RUN pip install uv
COPY uv.lock .
COPY pyproject.toml .
RUN uv export --frozen --no-dev --no-hashes -o requirements.txt
RUN pip install -r requirements.txt
USER 185
WORKDIR /bloo
COPY ivy.xml /opt/spark/
RUN java -Divy.default.ivy.user.dir=/tmp/ivy2 -jar /opt/spark/jars/ivy-2.5.3.jar \
  -ivy /opt/spark/ivy.xml \
  -retrieve "/opt/spark/jars/[organisation]-[module]-[revision](-[classifier]).[ext]"
COPY main.py .
COPY app app


# NO CMD because the container is not for running directly but to be invoked by the spark runtime with all the deps if necessary
