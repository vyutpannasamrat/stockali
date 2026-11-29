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

COPY jobs /opt/spark-jobs

CMD ["tail", "-f", "/dev/null"]
