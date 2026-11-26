# Quack on Demand + Spark

A PySpark job builds two tables and writes them as Parquet, and [Quack on Demand](https://github.com/starlake-ai/quack-on-demand) (QoD) serves the Parquet folders over Arrow Flight SQL, with authentication and access control in front.

Your Spark job does not change: QoD reads the files Spark writes.

## Prerequisites

- [uv](https://docs.astral.sh/uv/getting-started/installation/)
- qod 0.15.1 or later: `./run.sh` runs it with `uvx qod@latest` and checks the version before doing anything
- A JDK 17 or 21 for Spark, with `JAVA_HOME` pointing at it (QoD brings its own Java and does not use this one)
- macOS or Linux (on Windows, use WSL2)
- Ports 20900, 20901, 21900, 31338, 9494 and 25432 free on your machine

## Run it

```bash
git clone https://github.com/starlake-ai/qod-recipe-spark
cd qod-recipe-spark
./run.sh
```

The first run downloads QoD and its runtime, which takes a few minutes. Later runs take seconds. You should see:

```
Spark built customers_enriched and daily_revenue into out/parquet
starting Quack on Demand on out/parquet (state in out/.qod, log in out/qod.log)...
QoD serving default_recipe_spark on 127.0.0.1:31338 (tenant=default, pool=bi)
top 5 customers by lifetime value (via FlightSQL):
  customer_id | name         | order_count | lifetime_value
  ------------+--------------+-------------+---------------
  43          | Jun Nguyen   | 12          | 1741.00
  16          | Ben Martin   | 8           | 976.45
  3           | Ines Okafor  | 6           | 952.20
  7           | Ines Rossi   | 6           | 764.95
  42          | Ben Kowalski | 5           | 761.50
check OK: top 5 matches expected/, daily_revenue has 82 rows totalling 20662.20
```

followed by connection strings for your own tools.

## What just happened

1. `pipeline/job.py` ran Spark in local mode: it read the three CSVs in `data/` with explicit schemas, built `customers_enriched` (one row per customer, with order count and lifetime value) and `daily_revenue` (revenue per day) with the DataFrame API, and wrote each as a Parquet folder under `out/parquet/`.
2. `uvx qod@latest serve out/parquet` started a gateway in front of that file. It created a tenant `default`, a database `default_recipe_spark` and a pool `bi`.
3. `query.py` connected over Arrow Flight SQL, as any client would, ran the top 5 query and checked the result against `expected/`.
4. The gateway is still running, so you can connect to it.

Nothing was copied or converted: QoD turned each folder under `out/parquet/` into a view over its Parquet files (`read_parquet('<folder>/**/*.parquet')`), so the next Spark run is visible as soon as it lands. Spark's `_SUCCESS` and `.crc` files are ignored.

## Connect your own tool

The gateway listens on 127.0.0.1 only, so use that address rather than `localhost`, which some clients resolve to IPv6 first. Log in as `admin` with the password `recipe-admin`, with tenant `default` and pool `bi`:

```
JDBC   jdbc:arrow-flight-sql://127.0.0.1:31338/?tenant=default&pool=bi&user=admin&superuser=true&useEncryption=true&disableCertificateVerification=true
DuckDB ATTACH 'quack:127.0.0.1:9494' AS qod (TYPE quack, TOKEN 'tenant=default&pool=bi&user=admin&password=recipe-admin&superuser=true');
```

The admin UI is at http://127.0.0.1:20900/ui/. More clients (DBeaver, Power BI, Tableau, ADBC, ODBC) are covered in [Connecting clients](https://docs.starlake.ai/qod/connecting/clients).

The password is published here on purpose: this gateway is a throwaway that only accepts connections from your own machine. Never reuse it for a gateway you keep.

## Stop and clean up

```bash
./run.sh stop   # stop the gateway
rm -rf out      # remove everything the recipe created
```

The recipe keeps all of its state in `out/`, including its own QoD control plane, so your own QoD install, its password and your `qod` CLI login are never touched. Running `./run.sh` again stops the previous gateway, rebuilds from scratch and serves again.

## Next steps

- Serve your own Parquet the same way: `uvx qod@latest serve ./your-parquet-dir/` or `uvx qod@latest serve s3://bucket/prefix/`
- Add users, roles, and row and column policies: [QoD documentation](https://docs.starlake.ai/qod/)
- The same recipe with another tool: [plain SQL](https://github.com/starlake-ai/qod-recipe-sql), [dbt](https://github.com/starlake-ai/qod-recipe-dbt), [Dagster](https://github.com/starlake-ai/qod-recipe-dagster), [dlt](https://github.com/starlake-ai/qod-recipe-dlt), [SQLMesh](https://github.com/starlake-ai/qod-recipe-sqlmesh)

## License

Apache 2.0
