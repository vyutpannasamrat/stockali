package com.stockali.graphx

object StockaliGraphXMain {
  def main(args: Array[String]): Unit = {
    val graphArg = args.sliding(2, 1).collectFirst {
      case Array("--graph", v) => v
    }.getOrElse("all")

    val spark = GraphUtils.buildSparkSession(s"stockali-graphx-$graphArg")
    try {
      val selfTestJson = GraphUtils.runDeterministicSelfTest(spark)
      println(s"SELF_TEST: $selfTestJson")

      if (graphArg == "self-test") {
        return
      }

      val summaries = graphArg match {
        case "product-association" => Seq(ProductAssociationGraph.run(spark))
        case "store-product"       => Seq(StoreProductGraph.run(spark))
        case "customer-interest"   => Seq(CustomerInterestGraph.run(spark))
        case "all" =>
          Seq(
            ProductAssociationGraph.run(spark),
            StoreProductGraph.run(spark),
            CustomerInterestGraph.run(spark)
          )
        case other =>
          throw new IllegalArgumentException(s"Unknown --graph '$other'. Expected all|product-association|store-product|customer-interest|self-test")
      }

      summaries.foreach { s =>
        println(
          s"""GRAPHX_RUN: {"run_id":"${s.run_id}","graph_type":"${s.graph_type}","status":"${s.status}","vertices":${s.vertex_count},"edges":${s.edge_count},"components":${s.component_count},"isolated":${s.isolated_vertex_count},"communities":${s.community_count},"execution_ms":${s.execution_ms},"output_uri":"${s.output_uri}"}"""
        )
      }
    } finally {
      spark.stop()
    }
  }
}
