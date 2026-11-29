FROM eclipse-temurin:21-jre-noble

ENV DEBIAN_FRONTEND=noninteractive \
    PYSPARK_PYTHON=python3 \
    PYSPARK_DRIVER_PYTHON=python3 \
    SPARK_HOME=/usr/local/lib/python3.12/dist-packages/pyspark \
    PATH="/usr/local/bin:${PATH}"

RUN apt-get update && apt-get install -y --no-install-recommends \
    python3 \
    python3-pip \
    procps \
    curl \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /opt/spark-jobs

COPY requirements.txt /tmp/requirements.txt
RUN pip3 install --no-cache-dir --break-system-packages -r /tmp/requirements.txt \
    && rm -f /tmp/requirements.txt

# Pre-resolve Spark 4.3.0 Kafka connector + Hadoop 3.5.0 S3A with modular AWS SDK v2 S3 JARs
# (avoids the 654 MB monolithic bundle jar while providing all S3A/STS/HTTP classes)
RUN mkdir -p /opt/spark-jars /opt/spark-checkpoints /tmp/ivy && \
    spark-submit \
      --master "local[1]" \
      --conf spark.jars.ivy=/tmp/ivy \
      --packages org.apache.spark:spark-sql-kafka-0-10_2.13:4.3.0,org.apache.hadoop:hadoop-aws:3.5.0,software.amazon.awssdk:s3:2.35.4,software.amazon.awssdk:sts:2.35.4,software.amazon.awssdk:s3-transfer-manager:2.35.4,software.amazon.awssdk:apache-client:2.35.4,software.amazon.awssdk:url-connection-client:2.35.4,software.amazon.awssdk:netty-nio-client:2.35.4 \
      --exclude-packages software.amazon.awssdk:bundle \
      -c spark.driver.memory=512m \
      --driver-memory 512m \
      /usr/local/lib/python3.12/dist-packages/pyspark/examples/src/main/python/pi.py 1 && \
    cp /tmp/ivy/jars/*.jar /opt/spark-jars/ && \
    rm -rf /tmp/ivy /root/.ivy2

# Add PostgreSQL JDBC driver + compile Scala 2.13 GraphX engine against Spark 4.3.0 JARs
RUN curl -fL --retry 5 --retry-delay 3 -o /opt/spark-jars/postgresql-42.7.4.jar \
      https://repo1.maven.org/maven2/org/postgresql/postgresql/42.7.4/postgresql-42.7.4.jar

RUN mkdir -p /tmp/scalac && \
    curl -fL --retry 5 --retry-delay 3 -o /tmp/scalac/scala-compiler-2.13.18.jar \
      https://repo1.maven.org/maven2/org/scala-lang/scala-compiler/2.13.18/scala-compiler-2.13.18.jar && \
    curl -fL --retry 5 --retry-delay 3 -o /tmp/scalac/scala-reflect-2.13.18.jar \
      https://repo1.maven.org/maven2/org/scala-lang/scala-reflect/2.13.18/scala-reflect-2.13.18.jar

COPY graphx /opt/graphx-src
RUN java -cp "/usr/local/lib/python3.12/dist-packages/pyspark/jars/*:/tmp/scalac/*" \
      scala.tools.nsc.Main \
      -usejavacp \
      -d /opt/spark-jars/stockali-graphx_2.13-0.1.0.jar \
      /opt/graphx-src/src/main/scala/com/stockali/graphx/*.scala

COPY jobs /opt/spark-jobs

CMD ["tail", "-f", "/dev/null"]
