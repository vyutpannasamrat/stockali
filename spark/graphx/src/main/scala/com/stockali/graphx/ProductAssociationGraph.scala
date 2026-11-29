package com.stockali.graphx

import org.apache.spark.graphx._
import org.apache.spark.graphx.lib.LabelPropagation
import org.apache.spark.sql.{SparkSession, functions => F}

case class ProductAssocVertexRow(
  vertex_id: Long,
  entity_id: String,
  vertex_type: String,
  label: String,
  category: String,
  degree: Int,
  weighted_degree: Double,
  pagerank: Double,
  component_id: Long,
  community_id: Long,
  is_isolated: Boolean
)

case class ProductAssocEdgeRow(
  src_vertex_id: Long,
  dst_vertex_id: Long,
  src_entity_id: String,
  dst_entity_id: String,
  src_label: String,
  dst_label: String,
  co_occurrence_count: Long,
  support: Double,
  confidence: Double,
  lift: Double
)

object ProductAssociationGraph {
  def run(spark: SparkSession): GraphRunSummary = {
    val t0 = System.currentTimeMillis()
    val runId = GraphUtils.newRunId()
    import spark.implicits._

    val productsDf = GraphUtils.readTable(spark, "(SELECT id::text AS product_id, name, category FROM products) p")
      .cache()
    val eventsDf = GraphUtils.readTable(
      spark,
      "(SELECT session_id, product_id::text AS product_id FROM customer_events WHERE product_id IS NOT NULL) ce"
    )

    // Session-level product sets (strictly valid multi-product sessions, never same-day unrelated sales)
    val sessProdDf = eventsDf.distinct().cache()
    val multiSessDf = sessProdDf.groupBy("session_id").agg(F.countDistinct("product_id").alias("n"))
      .filter(F.col("n") >= 2)
      .select("session_id")
      .cache()

    val totalMultiSessions = math.max(1L, multiSessDf.count())
    val validSessProd = sessProdDf.join(multiSessDf, Seq("session_id"), "inner")

    val prodSessCounts = validSessProd.groupBy("product_id").agg(F.countDistinct("session_id").alias("sess_cnt"))
      .collect().map(r => r.getString(0) -> r.getLong(1)).toMap

    val pairsDf = validSessProd.as("a")
      .join(validSessProd.as("b"), F.col("a.session_id") === F.col("b.session_id") && F.col("a.product_id") < F.col("b.product_id"))
      .groupBy(F.col("a.product_id").alias("src_pid"), F.col("b.product_id").alias("dst_pid"))
      .agg(F.countDistinct("a.session_id").alias("co_count"))
      .collect()

    val prodInfo = productsDf.collect().map { r =>
      val pid = r.getString(0)
      pid -> (r.getString(1), r.getString(2))
    }.toMap

    val sc = spark.sparkContext
    val verticesRdd = sc.parallelize(prodInfo.toSeq.map { case (pid, (name, cat)) =>
      (GraphUtils.vertexId("product", pid), (pid, name, cat))
    })

    // Directed edges in both directions for GraphX PageRank + confidence, storing directional confidence
    val edgeList = pairsDf.flatMap { r =>
      val srcPid = r.getString(0)
      val dstPid = r.getString(1)
      val co = r.getLong(2)
      val sup = co.toDouble / totalMultiSessions.toDouble
      val supA = prodSessCounts.getOrElse(srcPid, 1L).toDouble / totalMultiSessions.toDouble
      val supB = prodSessCounts.getOrElse(dstPid, 1L).toDouble / totalMultiSessions.toDouble
      val lift = if (supA > 0 && supB > 0) sup / (supA * supB) else 0.0
      val confAB = co.toDouble / prodSessCounts.getOrElse(srcPid, 1L).toDouble
      val confBA = co.toDouble / prodSessCounts.getOrElse(dstPid, 1L).toDouble
      val vidA = GraphUtils.vertexId("product", srcPid)
      val vidB = GraphUtils.vertexId("product", dstPid)
      Seq(
        Edge(vidA, vidB, (co, sup, confAB, lift, srcPid, dstPid)),
        Edge(vidB, vidA, (co, sup, confBA, lift, dstPid, srcPid))
      )
    }
    val edgesRdd = sc.parallelize(edgeList.toSeq)
    val graph = Graph(verticesRdd, edgesRdd).cache()

    val cc = graph.connectedComponents().vertices.collectAsMap()
    val deg = graph.degrees.collectAsMap()
    val wDeg = graph.aggregateMessages[Double](
      ctx => ctx.sendToSrc(ctx.attr._1.toDouble),
      _ + _
    ).collectAsMap()
    val pr = graph.pageRank(0.001).vertices.collectAsMap()
    val lp = LabelPropagation.run(graph, 10).vertices.collectAsMap()

    val vertexRows = verticesRdd.collect().map { case (vid, (pid, name, cat)) =>
      val d = deg.getOrElse(vid, 0)
      ProductAssocVertexRow(
        vertex_id = vid,
        entity_id = pid,
        vertex_type = "product",
        label = name,
        category = cat,
        degree = d,
        weighted_degree = wDeg.getOrElse(vid, 0.0),
        pagerank = pr.getOrElse(vid, 0.0),
        component_id = cc.getOrElse(vid, vid),
        community_id = lp.getOrElse(vid, vid),
        is_isolated = (d == 0)
      )
    }.toSeq

    val edgeRows = edgeList.map { e =>
      val (co, sup, conf, lift, sPid, dPid) = e.attr
      ProductAssocEdgeRow(
        src_vertex_id = e.srcId,
        dst_vertex_id = e.dstId,
        src_entity_id = sPid,
        dst_entity_id = dPid,
        src_label = prodInfo.get(sPid).map(_._1).getOrElse(sPid),
        dst_label = prodInfo.get(dPid).map(_._1).getOrElse(dPid),
        co_occurrence_count = co,
        support = sup,
        confidence = conf,
        lift = lift
      )
    }.toSeq

    val base = s"s3a://${GraphUtils.GoldBucket}/graphx/product-association"
    val runPath = s"$base/runs/$runId"
    val latestPath = s"$base/latest"

    val vDf = vertexRows.toDF()
    val eDf = edgeRows.toDF()
    val commDf = vDf.groupBy("community_id").agg(
      F.count("*").alias("member_count"),
      F.collect_list("label").alias("members"),
      F.avg("pagerank").alias("avg_pagerank")
    )

    GraphUtils.writeDualParquet(vDf, s"$runPath/vertices", s"$latestPath/vertices")
    GraphUtils.writeDualParquet(eDf, s"$runPath/edges", s"$latestPath/edges")
    GraphUtils.writeDualParquet(commDf, s"$runPath/communities", s"$latestPath/communities")

    val vCount = vertexRows.size.toLong
    val eCount = edgeRows.size.toLong
    val compCount = vertexRows.map(_.component_id).distinct.size.toLong
    val isoCount = vertexRows.count(_.is_isolated).toLong
    val commCount = vertexRows.map(_.community_id).distinct.size.toLong
    val elapsed = System.currentTimeMillis() - t0

    val summary = GraphRunSummary(
      run_id = runId,
      graph_type = "product-association",
      status = "success",
      executed_at_utc = GraphUtils.nowUtcIso(),
      vertex_count = vCount,
      edge_count = eCount,
      component_count = compCount,
      isolated_vertex_count = isoCount,
      community_count = commCount,
      execution_ms = elapsed,
      algorithm_params = s"""{"pagerank_tol":0.001,"label_propagation_max_steps":10,"multi_product_sessions":$totalMultiSessions}""",
      output_uri = latestPath,
      notes = "Constructed strictly from multi-product session_id co-occurrence in customer_events. Public sales table has no transaction_id (uq_sales_store_prod_date), so same-day sales are not treated as baskets."
    )
    GraphUtils.writeDualParquet(Seq(summary).toDF(), s"$runPath/summary", s"$latestPath/summary")
    GraphUtils.appendRunSummary(spark, summary)
    productsDf.unpersist()
    sessProdDf.unpersist()
    multiSessDf.unpersist()
    graph.unpersist()
    summary
  }
}
