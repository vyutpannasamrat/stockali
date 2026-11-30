package com.stockali.graphx

import org.apache.spark.graphx._
import org.apache.spark.graphx.lib.LabelPropagation
import org.apache.spark.sql.{SparkSession, functions => F}
import org.apache.spark.storage.StorageLevel

case class CustomerInterestVertexRow(
  vertex_id: Long,
  entity_id: String,
  vertex_type: String,
  label: String,
  category: String,
  degree: Int,
  weighted_degree: Double,
  component_id: Long,
  community_id: Long,
  is_isolated: Boolean
)

case class CustomerInterestEdgeRow(
  src_vertex_id: Long,
  dst_vertex_id: Long,
  src_entity_id: String,
  dst_entity_id: String,
  src_label: String,
  dst_label: String,
  interaction_types: String,
  interaction_count: Long,
  signal_weight: Double,
  has_unmet_demand: Boolean
)

object CustomerInterestGraph {
  // Rationale for signal weights: escalating demand intent from passive view (1.0)
  // to active search (1.5) to explicit unmet demand signals (oos_search=2.5, restock/unavailable_pickup=3.0).
  private def weightForType(evType: String): Double = evType match {
    case "view"               => 1.0
    case "search"             => 1.5
    case "oos_search"         => 2.5
    case "notify_me"          => 3.0
    case "restock"            => 3.0
    case "unavailable_pickup" => 3.0
    case _                    => 1.0
  }

  private val UnmetTypes = Set("oos_search", "notify_me", "restock", "unavailable_pickup")
  private val NumPartitions = 8

  def run(spark: SparkSession): GraphRunSummary = {
    val t0 = System.currentTimeMillis()
    val runId = GraphUtils.newRunId()
    import spark.implicits._

    val prodsDf = GraphUtils.readTable(spark, "(SELECT id::text AS product_id, name, category FROM products) p")
    val ceDf = GraphUtils.readTable(
      spark,
      "(SELECT session_id, product_id::text AS product_id, event_type, COUNT(*)::bigint AS cnt FROM customer_events WHERE product_id IS NOT NULL AND session_id IS NOT NULL GROUP BY 1, 2, 3) ce"
    )
    val rrDf = GraphUtils.readTable(
      spark,
      "(SELECT COALESCE(session_id, 'anon_' || id::text) AS session_id, product_id::text AS product_id, 'restock'::text AS event_type, COUNT(*)::bigint AS cnt FROM restock_requests GROUP BY 1, 2, 3) rr"
    )

    // Broadcast only the small product lookup map (~1.1K products) instead of collecting 80K+ edges to driver.
    val prodsMap = prodsDf.collect().map(r => r.getString(0) -> (r.getString(1), r.getString(2))).toMap
    val prodsNameBc = spark.sparkContext.broadcast(prodsMap.view.mapValues(_._1).toMap)

    // Aggregate by (pseudonymous session, product_id) distributedly without driver-side collect/parallelize.
    val groupedRdd = ceDf.unionByName(rrDf).rdd
      .map { r =>
        val sessHash = GraphUtils.pseudonymizeSession(r.getString(0))
        val pid = r.getString(1)
        val evType = r.getString(2)
        val cnt = r.getLong(3)
        val weight = weightForType(evType) * cnt.toDouble
        val unmet = UnmetTypes.contains(evType)
        ((sessHash, pid), (Set(evType), cnt, weight, unmet))
      }
      .reduceByKey(
        (a, b) => (a._1 ++ b._1, a._2 + b._2, a._3 + b._3, a._4 || b._4),
        NumPartitions
      )
      .persist(StorageLevel.MEMORY_AND_DISK)

    val sessVertsRdd = groupedRdd.keys.map(_._1).distinct(NumPartitions).map { sessHash =>
      (GraphUtils.vertexId("session", sessHash), (sessHash, "session", sessHash, "pseudonymous_session"))
    }
    val prodVertsRdd = prodsDf.rdd.map { r =>
      val pid = r.getString(0)
      (GraphUtils.vertexId("product", pid), (pid, "product", r.getString(1), r.getString(2)))
    }
    val verticesRdd = sessVertsRdd.union(prodVertsRdd).coalesce(NumPartitions)

    val edgesRdd = groupedRdd.map { case ((sessHash, pid), (types, cnt, weight, unmet)) =>
      val typesStr = types.toSeq.sorted.mkString(",")
      Edge(
        GraphUtils.vertexId("session", sessHash),
        GraphUtils.vertexId("product", pid),
        (sessHash, pid, typesStr, cnt, weight, unmet)
      )
    }

    val graph = Graph(
      verticesRdd,
      edgesRdd,
      ("", "unknown", "", ""),
      StorageLevel.MEMORY_AND_DISK,
      StorageLevel.MEMORY_AND_DISK
    ).partitionBy(PartitionStrategy.EdgePartition2D, NumPartitions).persist(StorageLevel.MEMORY_AND_DISK)

    val ccVertices = graph.connectedComponents().vertices
    val degVertices = graph.degrees
    val wDegVertices = graph.aggregateMessages[Double](
      ctx => {
        ctx.sendToSrc(ctx.attr._5)
        ctx.sendToDst(ctx.attr._5)
      },
      _ + _
    )
    val lpVertices = LabelPropagation.run(graph, 8).vertices

    // Join all computed vertex attributes distributedly (zero 80K-vertex collectAsMap on driver).
    val vertexRowsRdd = graph.vertices
      .leftOuterJoin(degVertices)
      .leftOuterJoin(wDegVertices)
      .leftOuterJoin(ccVertices)
      .leftOuterJoin(lpVertices)
      .map { case (vid, (((((eid, vtype, label, cat), degOpt), wDegOpt), ccOpt), lpOpt)) =>
        val d = degOpt.getOrElse(0)
        CustomerInterestVertexRow(
          vertex_id = vid,
          entity_id = eid,
          vertex_type = vtype,
          label = label,
          category = cat,
          degree = d,
          weighted_degree = wDegOpt.getOrElse(0.0),
          component_id = ccOpt.getOrElse(vid),
          community_id = lpOpt.getOrElse(vid),
          is_isolated = (d == 0)
        )
      }

    val edgeRowsRdd = graph.edges.map { e =>
      val (sessHash, pid, typesStr, cnt, weight, unmet) = e.attr
      val prodLabel = prodsNameBc.value.getOrElse(pid, pid)
      CustomerInterestEdgeRow(
        src_vertex_id = e.srcId,
        dst_vertex_id = e.dstId,
        src_entity_id = sessHash,
        dst_entity_id = pid,
        src_label = sessHash,
        dst_label = prodLabel,
        interaction_types = typesStr,
        interaction_count = cnt,
        signal_weight = weight,
        has_unmet_demand = unmet
      )
    }

    val base = s"s3a://${GraphUtils.GoldBucket}/graphx/customer-interest"
    val runPath = s"$base/runs/$runId"
    val latestPath = s"$base/latest"

    val vDf = vertexRowsRdd.toDF().persist(StorageLevel.MEMORY_AND_DISK)
    val eDf = edgeRowsRdd.toDF().persist(StorageLevel.MEMORY_AND_DISK)

    // Materialize vDf and eDf before releasing GraphX RDDs.
    val statsRow = vDf.agg(
      F.count("*").alias("v_count"),
      F.countDistinct("component_id").alias("comp_count"),
      F.sum(F.when(F.col("is_isolated"), 1L).otherwise(0L)).alias("iso_count"),
      F.countDistinct("community_id").alias("comm_count")
    ).first()
    val vCount = statsRow.getLong(0)
    val compCount = statsRow.getLong(1)
    val isoCount = if (statsRow.isNullAt(2)) 0L else statsRow.getLong(2)
    val commCount = statsRow.getLong(3)
    val eCount = eDf.count()

    graph.unpersist(blocking = false)
    groupedRdd.unpersist(blocking = false)

    val commDf = vDf.filter(F.col("vertex_type") === "product")
      .groupBy("community_id")
      .agg(
        F.count("*").alias("product_count"),
        F.collect_list("label").alias("products"),
        F.sum("weighted_degree").alias("total_interest_weight")
      )

    GraphUtils.writeDualParquet(vDf, s"$runPath/vertices", s"$latestPath/vertices")
    GraphUtils.writeDualParquet(eDf, s"$runPath/edges", s"$latestPath/edges")
    GraphUtils.writeDualParquet(commDf, s"$runPath/communities", s"$latestPath/communities")

    vDf.unpersist(blocking = false)
    eDf.unpersist(blocking = false)
    prodsNameBc.unpersist(blocking = false)

    val elapsed = System.currentTimeMillis() - t0
    val summary = GraphRunSummary(
      run_id = runId,
      graph_type = "customer-interest",
      status = "success",
      executed_at_utc = GraphUtils.nowUtcIso(),
      vertex_count = vCount,
      edge_count = eCount,
      component_count = compCount,
      isolated_vertex_count = isoCount,
      community_count = commCount,
      execution_ms = elapsed,
      algorithm_params = """{"weights":{"view":1.0,"search":1.5,"oos_search":2.5,"restock":3.0,"unavailable_pickup":3.0},"label_propagation_max_steps":8,"partitions":8}""",
      output_uri = latestPath,
      notes = "Privacy-preserving bipartite session-product interest graph. All session_ids are SHA-256 pseudonymized (sess_<12hex>); zero PII or user_ids stored."
    )
    GraphUtils.writeDualParquet(Seq(summary).toDF(), s"$runPath/summary", s"$latestPath/summary")
    GraphUtils.appendRunSummary(spark, summary)
    summary
  }
}
