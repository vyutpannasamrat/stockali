package com.stockali.graphx

import org.apache.spark.graphx._
import org.apache.spark.graphx.lib.LabelPropagation
import org.apache.spark.sql.{SparkSession, functions => F}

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

  def run(spark: SparkSession): GraphRunSummary = {
    val t0 = System.currentTimeMillis()
    val runId = GraphUtils.newRunId()
    import spark.implicits._

    val prodsDf = GraphUtils.readTable(spark, "(SELECT id::text AS product_id, name, category FROM products) p").cache()
    val ceDf = GraphUtils.readTable(
      spark,
      "(SELECT session_id, product_id::text AS product_id, event_type, COUNT(*)::bigint AS cnt FROM customer_events WHERE product_id IS NOT NULL AND session_id IS NOT NULL GROUP BY 1, 2, 3) ce"
    )
    val rrDf = GraphUtils.readTable(
      spark,
      "(SELECT COALESCE(session_id, 'anon_' || id::text) AS session_id, product_id::text AS product_id, 'restock'::text AS event_type, COUNT(*)::bigint AS cnt FROM restock_requests GROUP BY 1, 2, 3) rr"
    )

    val allInteractions = ceDf.unionByName(rrDf).collect()
    val prodsMap = prodsDf.collect().map(r => r.getString(0) -> (r.getString(1), r.getString(2))).toMap

    // Aggregate by (pseudonymous session, product_id) without ever exposing raw session_id or user_id
    val grouped = allInteractions.groupBy { r =>
      (GraphUtils.pseudonymizeSession(r.getString(0)), r.getString(1))
    }

    val sessionSet = grouped.keys.map(_._1).toSet
    val sc = spark.sparkContext

    val sessVerts = sessionSet.toSeq.map { sessHash =>
      (GraphUtils.vertexId("session", sessHash), (sessHash, "session", sessHash, "pseudonymous_session"))
    }
    val prodVerts = prodsMap.toSeq.map { case (pid, (name, cat)) =>
      (GraphUtils.vertexId("product", pid), (pid, "product", name, cat))
    }
    val verticesRdd = sc.parallelize(sessVerts ++ prodVerts)

    val edgeObjs = grouped.toSeq.map { case ((sessHash, pid), rows) =>
      val types = rows.map(_.getString(2)).distinct.sorted.mkString(",")
      val cnt = rows.map(_.getLong(3)).sum
      val weight = rows.map(r => weightForType(r.getString(2)) * r.getLong(3).toDouble).sum
      val unmet = rows.exists(r => Set("oos_search", "notify_me", "restock", "unavailable_pickup").contains(r.getString(2)))
      Edge(
        GraphUtils.vertexId("session", sessHash),
        GraphUtils.vertexId("product", pid),
        (sessHash, pid, types, cnt, weight, unmet)
      )
    }
    val edgesRdd = sc.parallelize(edgeObjs)
    val graph = Graph(verticesRdd, edgesRdd).cache()

    val cc = graph.connectedComponents().vertices.collectAsMap()
    val deg = graph.degrees.collectAsMap()
    val wDeg = graph.aggregateMessages[Double](
      ctx => {
        ctx.sendToSrc(ctx.attr._5)
        ctx.sendToDst(ctx.attr._5)
      },
      _ + _
    ).collectAsMap()
    val lp = LabelPropagation.run(graph, 8).vertices.collectAsMap()

    val vertexRows = (sessVerts ++ prodVerts).map { case (vid, (eid, vtype, label, cat)) =>
      val d = deg.getOrElse(vid, 0)
      CustomerInterestVertexRow(
        vertex_id = vid,
        entity_id = eid,
        vertex_type = vtype,
        label = label,
        category = cat,
        degree = d,
        weighted_degree = wDeg.getOrElse(vid, 0.0),
        component_id = cc.getOrElse(vid, vid),
        community_id = lp.getOrElse(vid, vid),
        is_isolated = (d == 0)
      )
    }

    val edgeRows = edgeObjs.map { e =>
      val (sessHash, pid, types, cnt, weight, unmet) = e.attr
      CustomerInterestEdgeRow(
        src_vertex_id = e.srcId,
        dst_vertex_id = e.dstId,
        src_entity_id = sessHash,
        dst_entity_id = pid,
        src_label = sessHash,
        dst_label = prodsMap.get(pid).map(_._1).getOrElse(pid),
        interaction_types = types,
        interaction_count = cnt,
        signal_weight = weight,
        has_unmet_demand = unmet
      )
    }

    val base = s"s3a://${GraphUtils.GoldBucket}/graphx/customer-interest"
    val runPath = s"$base/runs/$runId"
    val latestPath = s"$base/latest"

    val vDf = vertexRows.toDF()
    val eDf = edgeRows.toDF()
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

    val vCount = vertexRows.size.toLong
    val eCount = edgeRows.size.toLong
    val compCount = vertexRows.map(_.component_id).distinct.size.toLong
    val isoCount = vertexRows.count(_.is_isolated).toLong
    val commCount = vertexRows.map(_.community_id).distinct.size.toLong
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
      algorithm_params = """{"weights":{"view":1.0,"search":1.5,"oos_search":2.5,"restock":3.0,"unavailable_pickup":3.0},"label_propagation_max_steps":8}""",
      output_uri = latestPath,
      notes = "Privacy-preserving bipartite session-product interest graph. All session_ids are SHA-256 pseudonymized (sess_<12hex>); zero PII or user_ids stored."
    )
    GraphUtils.writeDualParquet(Seq(summary).toDF(), s"$runPath/summary", s"$latestPath/summary")
    GraphUtils.appendRunSummary(spark, summary)
    prodsDf.unpersist()
    graph.unpersist()
    summary
  }
}
