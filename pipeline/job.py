"""Spark job: read the three CSVs in data/, build the two models with the
DataFrame API, and write each one as a Parquet folder under out/parquet/.

    python pipeline/job.py
"""

from pathlib import Path

from pyspark.sql import SparkSession
from pyspark.sql import functions as F
from pyspark.sql.types import (DateType, DecimalType, IntegerType, StringType, StructField,
                               StructType)

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "data"
OUT = ROOT / "out" / "parquet"
MONEY = DecimalType(12, 2)


def schema(*fields):
    return StructType([StructField(name, kind, nullable=False) for name, kind in fields])


def main() -> None:
    spark = (
        SparkSession.builder.master("local[2]")
        .appName("qod-recipe")
        .config("spark.ui.enabled", "false")
        .config("spark.local.dir", (ROOT / "out" / ".spark").as_posix())
        .config("spark.sql.session.timeZone", "UTC")
        .getOrCreate()
    )
    spark.sparkContext.setLogLevel("ERROR")

    def read(name, struct):
        return spark.read.csv((DATA / f"{name}.csv").as_posix(), header=True, schema=struct)

    customers = read("customers", schema(("customer_id", IntegerType()), ("name", StringType()),
                                         ("country", StringType()), ("signup_date", DateType())))
    orders = read("orders", schema(("order_id", IntegerType()), ("customer_id", IntegerType()),
                                   ("order_date", DateType())))
    items = read("order_items", schema(("order_id", IntegerType()), ("product", StringType()),
                                       ("quantity", IntegerType()), ("unit_price", DecimalType(10, 2))))

    order_totals = (
        orders.join(items, "order_id")
        .groupBy("order_id", "customer_id", "order_date")
        .agg(F.sum(F.col("quantity") * F.col("unit_price")).cast(MONEY).alias("order_total"))
    )

    # One row per customer, customers without orders included with 0.
    customers_enriched = (
        customers.join(order_totals, "customer_id", "left")
        .groupBy("customer_id", "name", "country")
        .agg(
            F.count("order_id").alias("order_count"),
            F.coalesce(F.sum("order_total"), F.lit(0)).cast(MONEY).alias("lifetime_value"),
        )
    )

    # Revenue per day.
    daily_revenue = order_totals.groupBy("order_date").agg(
        F.sum("order_total").cast(MONEY).alias("revenue")
    )

    customers_enriched.write.mode("overwrite").parquet((OUT / "customers_enriched").as_posix())
    daily_revenue.write.mode("overwrite").parquet((OUT / "daily_revenue").as_posix())
    spark.stop()


if __name__ == "__main__":
    main()
