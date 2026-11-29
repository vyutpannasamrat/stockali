package com.stockali.graphx

import java.nio.ByteBuffer
import java.nio.charset.StandardCharsets
import java.security.MessageDigest
import java.time.{Instant, ZoneOffset}
import java.time.format.DateTimeFormatter
import java.util.{Properties, UUID}

import org.apache.spark.graphx._
import org.apache.spark.graphx.lib.LabelPropagation
import org.apache.spark.sql.{DataFrame, SaveMode, SparkSession}

case class GraphRunSummary(
  run_id: String,
  graph_type: String,
  status: String,
  executed_at_utc: String,
  vertex_count: Long,
  edge_count: Long,
  component_count: Long,
  isolated_vertex_count: Long,
  community_count: Long,
  execution_ms: Long,
  algorithm_params: String,
  output_uri: String,
  notes: String
)

object GraphUtils {
  val GoldBucket = "stockali-gold"

  def newRunId(): String = UUID.randomUUID().toString

  def nowUtcIso(): String =
    DateTimeFormatter.ISO_INSTANT.format(Instant.now().atOffset(ZoneOffset.UTC))

  /** Deterministic collision-safe 63-bit positive VertexId from namespace + raw key. */
  def vertexId(namespace: String, rawId: String): VertexId = {
    val digest = MessageDigest.getInstance("SHA-256")
      .digest(s"$namespace:$rawId".getBytes(StandardCharsets.UTF_8))
    val rawLong = ByteBuffer.wrap(digest.slice(0, 8)).getLong
    rawLong & 0x7fffffffffffffffL
  }

  /** Pseudonymous session identifier (SHA-256 prefix, zero PII). */
  def pseudonymizeSession(sessionId: String): String = {
    val digest = MessageDigest.getInstance("SHA-256")
      .digest(sessionId.getBytes(StandardCharsets.UTF_8))
    val hex = digest.slice(0, 6).map("%02x".format(_)).mkString
    s"sess_$hex"
  }

  def buildSparkSession(appName: String): SparkSession = {
    val builder = SparkSession.builder()
      .appName(appName)
      .master(sys.env.getOrElse("SPARK_MASTER", "local[2]"))
      .config("spark.driver.memory", sys.env.getOrElse("SPARK_DRIVER_MEMORY", "640m"))
      .config("spark.sql.shuffle.partitions", sys.env.getOrElse("SPARK_SHUFFLE_PARTITIONS", "4"))
      .config("spark.sql.session.timeZone", "UTC")
      .config("spark.ui.enabled", "false")
      .config("spark.hadoop.fs.s3a.endpoint", sys.env.getOrElse("MINIO_ENDPOINT", "http://minio:9000"))
      .config("spark.hadoop.fs.s3a.access.key", sys.env.getOrElse("MINIO_ROOT_USER", "stockali_minio"))
      .config("spark.hadoop.fs.s3a.secret.key", sys.env.getOrElse("MINIO_ROOT_PASSWORD", "stockali_minio_secret"))
      .config("spark.hadoop.fs.s3a.path.style.access", "true")
      .config("spark.hadoop.fs.s3a.connection.ssl.enabled", "false")
      .config("spark.hadoop.fs.s3a.impl", "org.apache.hadoop.fs.s3a.S3AFileSystem")
      .config(
        "spark.hadoop.fs.s3a.aws.credentials.provider",
        "org.apache.hadoop.fs.s3a.SimpleAWSCredentialsProvider"
      )
      .config("spark.hadoop.mapreduce.fileoutputcommitter.algorithm.version", "2")
      .config("spark.hadoop.fs.s3a.directory.marker.retention", "keep")
    val spark = builder.getOrCreate()
    spark.sparkContext.setLogLevel("WARN")
    spark
  }

  def jdbcUrl(): String = {
    val host = sys.env.getOrElse("POSTGRES_HOST", "db")
    val port = sys.env.getOrElse("POSTGRES_PORT", "5432")
    val db   = sys.env.getOrElse("POSTGRES_DB", "stockali")
    s"jdbc:postgresql://$host:$port/$db"
  }

  def jdbcProps(): Properties = {
    val props = new Properties()
    props.setProperty("user", sys.env.getOrElse("POSTGRES_USER", "stockali"))
    props.setProperty("password", sys.env.getOrElse("POSTGRES_PASSWORD", "stockali_secret"))
    props.setProperty("driver", "org.postgresql.Driver")
    props
  }

  def readTable(spark: SparkSession, tableOrQuery: String): DataFrame =
    spark.read.jdbc(jdbcUrl(), tableOrQuery, jdbcProps())

  def writeDualParquet(df: DataFrame, runPath: String, latestPath: String): Unit = {
    df.coalesce(1).write.mode(SaveMode.Overwrite).parquet(runPath)
    df.coalesce(1).write.mode(SaveMode.Overwrite).parquet(latestPath)
  }

  def appendRunSummary(spark: SparkSession, summary: GraphRunSummary): Unit = {
    import spark.implicits._
    val df = Seq(summary).toDF()
    df.coalesce(1).write.mode(SaveMode.Append).parquet(s"s3a://$GoldBucket/graphx/runs/")
  }

  /** Deterministic GraphX algorithm verification on a known 5-vertex, 2-component test graph. */
  def runDeterministicSelfTest(spark: SparkSession): String = {
    val sc = spark.sparkContext
    // Triangle (1-2-3) + isolated pair (4-5) + isolated node (6) -> 3 components
    val verts = sc.parallelize(Seq(
      (1L, "n1"), (2L, "n2"), (3L, "n3"),
      (4L, "n4"), (5L, "n5"), (6L, "n6")
    ))
    val edges = sc.parallelize(Seq(
      Edge(1L, 2L, 2.0), Edge(2L, 1L, 2.0),
      Edge(2L, 3L, 3.0), Edge(3L, 2L, 3.0),
      Edge(1L, 3L, 1.0), Edge(3L, 1L, 1.0),
      Edge(4L, 5L, 4.0), Edge(5L, 4L, 4.0)
    ))
    val g = Graph(verts, edges)

    val cc = g.connectedComponents().vertices.map(_._2).distinct().collect().toSet
    require(cc.size == 3, s"Expected 3 connected components, got ${cc.size}")

    val degMap = g.degrees.collectAsMap()
    require(degMap(1L) == 4 && degMap.getOrElse(6L, 0) == 0, s"Unexpected degrees: $degMap")

    val wDegMap = g.aggregateMessages[Double](
      ctx => ctx.sendToSrc(ctx.attr),
      _ + _
    ).collectAsMap()
    require(math.abs(wDegMap(2L) - 5.0) < 1e-6, s"Expected weighted degree 5.0 for node 2, got ${wDegMap(2L)}")

    val pr = g.pageRank(0.001).vertices.collectAsMap()
    require(pr(1L) > 0.0 && pr(6L) > 0.0, "PageRank values must be positive")

    val lp = LabelPropagation.run(g, 5).vertices.collectAsMap()
    require(lp(1L) == lp(2L) && lp(2L) == lp(3L), "Triangle nodes must share a LabelPropagation community")
    require(lp(4L) != lp(1L) && lp(5L) != lp(1L) && Set(lp(4L), lp(5L)).subsetOf(Set(4L, 5L)), "Disjoint pair must stay isolated from triangle")

    s"""{"self_test":"passed","vertices":6,"edges":8,"components":${cc.size},"triangle_community":${lp(1L)},"pair_community":${lp(4L)}}"""
  }
}
