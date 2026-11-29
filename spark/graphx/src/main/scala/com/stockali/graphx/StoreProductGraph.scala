package com.stockali.graphx

import org.apache.spark.graphx._
import org.apache.spark.graphx.lib.LabelPropagation
import org.apache.spark.sql.{SparkSession, functions => F}

case class StoreProductVertexRow(
  vertex_id: Long,
  entity_id: String,
  vertex_type: String,
  label: String,
  category_or_region: String,
  degree: Int,
  in_degree: Int,
  out_degree: Int,
  weighted_degree: Double,
  component_id: Long,
  community_id: Long,
  coverage_ratio: Double,
  is_isolated: Boolean
)

case class StoreProductEdgeRow(
  src_vertex_id: Long,
  dst_vertex_id: Long,
  src_entity_id: String,
  dst_entity_id: String,
  src_label: String,
  dst_label: String,
  product_category: String,
  is_active: Boolean,
  current_stock: Int,
  reorder_point: Int,
  stock_status: String,
  historical_units_sold: Long,
  updated_at_utc: String
)

object StoreProductGraph {
  def run(spark: SparkSession): GraphRunSummary = {
    val t0 = System.currentTimeMillis()
    val runId = GraphUtils.newRunId()
    import spark.implicits._

    val storesDf = GraphUtils.readTable(spark, "(SELECT id::text AS store_id, name, region FROM stores) s").cache()
    val prodsDf = GraphUtils.readTable(spark, "(SELECT id::text AS product_id, name, category FROM products) p").cache()
    val spDf = GraphUtils.readTable(
      spark,
      "(SELECT store_id::text AS store_id, product_id::text AS product_id, is_active, current_stock, reorder_point, updated_at::text AS updated_at FROM store_products) sp"
    )
    val salesAggDf = GraphUtils.readTable(
      spark,
      "(SELECT store_id::text AS store_id, product_id::text AS product_id, COALESCE(SUM(units_sold), 0)::bigint AS hist_units FROM sales GROUP BY 1, 2) sa"
    )

    val storesMap = storesDf.collect().map(r => r.getString(0) -> (r.getString(1), r.getString(2))).toMap
    val prodsMap = prodsDf.collect().map(r => r.getString(0) -> (r.getString(1), r.getString(2))).toMap
    val totalStores = math.max(1, storesMap.size)
    val totalProducts = math.max(1, prodsMap.size)

    val joinedEdges = spDf.join(salesAggDf, Seq("store_id", "product_id"), "left")
      .na.fill(0L, Seq("hist_units"))
      .collect()

    val sc = spark.sparkContext
    val storeVerts = storesMap.toSeq.map { case (sid, (name, region)) =>
      (GraphUtils.vertexId("store", sid), (sid, "store", name, region))
    }
    val prodVerts = prodsMap.toSeq.map { case (pid, (name, cat)) =>
      (GraphUtils.vertexId("product", pid), (pid, "product", name, cat))
    }
    val verticesRdd = sc.parallelize(storeVerts ++ prodVerts)

    val edgeObjs = joinedEdges.map { r =>
      val sid = r.getString(0)
      val pid = r.getString(1)
      val active = r.getBoolean(2)
      val stock = r.getInt(3)
      val rop = r.getInt(4)
      val upd = Option(r.getString(5)).getOrElse("")
      val hist = r.getLong(6)
      val status =
        if (!active) "inactive"
        else if (stock == 0) "out_of_stock"
        else if (stock <= rop) "low_stock"
        else "in_stock"
      Edge(
        GraphUtils.vertexId("store", sid),
        GraphUtils.vertexId("product", pid),
        (sid, pid, active, stock, rop, status, hist, upd)
      )
    }.toSeq

    val edgesRdd = sc.parallelize(edgeObjs)
    val graph = Graph(verticesRdd, edgesRdd).cache()

    val cc = graph.connectedComponents().vertices.collectAsMap()
    val deg = graph.degrees.collectAsMap()
    val inDeg = graph.inDegrees.collectAsMap()
    val outDeg = graph.outDegrees.collectAsMap()
    val wDeg = graph.aggregateMessages[Double](
      ctx => {
        val w = ctx.attr._4.toDouble + ctx.attr._7.toDouble
        ctx.sendToSrc(w)
        ctx.sendToDst(w)
      },
      _ + _
    ).collectAsMap()
    val lp = LabelPropagation.run(graph, 8).vertices.collectAsMap()

    val vertexRows = (storeVerts ++ prodVerts).map { case (vid, (eid, vtype, label, cr)) =>
      val d = deg.getOrElse(vid, 0)
      val ind = inDeg.getOrElse(vid, 0)
      val outd = outDeg.getOrElse(vid, 0)
      val cov = if (vtype == "store") outd.toDouble / totalProducts.toDouble else ind.toDouble / totalStores.toDouble
      StoreProductVertexRow(
        vertex_id = vid,
        entity_id = eid,
        vertex_type = vtype,
        label = label,
        category_or_region = cr,
        degree = d,
        in_degree = ind,
        out_degree = outd,
        weighted_degree = wDeg.getOrElse(vid, 0.0),
        component_id = cc.getOrElse(vid, vid),
        community_id = lp.getOrElse(vid, vid),
        coverage_ratio = cov,
        is_isolated = (d == 0)
      )
    }

    val edgeRows = edgeObjs.map { e =>
      val (sid, pid, active, stock, rop, status, hist, upd) = e.attr
      StoreProductEdgeRow(
        src_vertex_id = e.srcId,
        dst_vertex_id = e.dstId,
        src_entity_id = sid,
        dst_entity_id = pid,
        src_label = storesMap.get(sid).map(_._1).getOrElse(sid),
        dst_label = prodsMap.get(pid).map(_._1).getOrElse(pid),
        product_category = prodsMap.get(pid).map(_._2).getOrElse(""),
        is_active = active,
        current_stock = stock,
        reorder_point = rop,
        stock_status = status,
        historical_units_sold = hist,
        updated_at_utc = upd
      )
    }

    val base = s"s3a://${GraphUtils.GoldBucket}/graphx/store-product"
    val runPath = s"$base/runs/$runId"
    val latestPath = s"$base/latest"

    val vDf = vertexRows.toDF()
    val eDf = edgeRows.toDF()
    val commDf = eDf.groupBy("src_entity_id", "src_label", "product_category").agg(
      F.count("*").alias("listed_products"),
      F.sum(F.when(F.col("stock_status") === "in_stock", 1).otherwise(0)).alias("in_stock_count"),
      F.sum(F.when(F.col("stock_status") === "out_of_stock", 1).otherwise(0)).alias("oos_count"),
      F.sum("historical_units_sold").alias("category_units_sold")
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
      graph_type = "store-product",
      status = "success",
      executed_at_utc = GraphUtils.nowUtcIso(),
      vertex_count = vCount,
      edge_count = eCount,
      component_count = compCount,
      isolated_vertex_count = isoCount,
      community_count = commCount,
      execution_ms = elapsed,
      algorithm_params = s"""{"label_propagation_max_steps":8,"stores":$totalStores,"products":$totalProducts}""",
      output_uri = latestPath,
      notes = "Bipartite store-product network from verified store_products listings + historical sales. Missing inventory is not treated as confirmed OOS."
    )
    GraphUtils.writeDualParquet(Seq(summary).toDF(), s"$runPath/summary", s"$latestPath/summary")
    GraphUtils.appendRunSummary(spark, summary)
    storesDf.unpersist()
    prodsDf.unpersist()
    graph.unpersist()
    summary
  }
}
