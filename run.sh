#!/usr/bin/env bash
# Spark builds the tables as Parquet, Quack on Demand serves them.
#   ./run.sh        build, serve, query
#   ./run.sh stop   stop the recipe's gateway
set -euo pipefail
cd "$(dirname "$0")"

RECIPE_TOOL=spark
RECIPE_LABEL="Spark"
SERVE_TARGET=out/parquet

# Spark 4.0 runs on Java 17 or 21. QoD finds its own Java, so this JDK is used
# for the Spark job only.
java_major() {
  local line
  line=$("$1" -version 2>&1 | head -n 1) || return 1
  line=${line#*\"}
  line=${line%%\"*}
  case "$line" in
    1.*) line=${line#1.} ;;
  esac
  printf '%s\n' "${line%%[!0-9]*}"
}

spark_java_home() {
  local candidate home major v mac_homes=""
  # On macOS /usr/bin/java is a stub: ask java_home for an installed JDK instead.
  if [ "${RECIPE_OS:-$(uname -s)}" = Darwin ]; then
    for v in 21 17; do
      home=$("${JAVA_HOME_TOOL:-/usr/libexec/java_home}" -v "$v" 2>/dev/null) || continue
      mac_homes="$mac_homes $home/bin/java"
    done
  fi
  for candidate in "${JAVA_HOME:+$JAVA_HOME/bin/java}" $mac_homes "$(command -v java 2>/dev/null || true)"; do
    [ -n "$candidate" ] && [ -x "$candidate" ] || continue
    major=$(java_major "$candidate") || continue
    if [ "$major" = 17 ] || [ "$major" = 21 ]; then
      home=$(cd "$(dirname "$candidate")/.." && pwd)
      printf '%s\n' "$home"
      return 0
    fi
  done
  return 1
}

build_pipeline() {
  local home
  home=$(spark_java_home) || die 2 "Spark needs a JDK 17 or 21. Install one (for example Temurin 21) and point JAVA_HOME at it."
  JAVA_HOME="$home" uv run --quiet python pipeline/job.py >out/spark.log 2>&1 \
    || { tail -n 30 out/spark.log >&2; die 1 "the Spark job failed (full log: out/spark.log)"; }
}

recipe_extra_preflight() {
  spark_java_home >/dev/null || die 2 "Spark needs a JDK 17 or 21. Install one (for example Temurin 21) and point JAVA_HOME at it."
}

# shellcheck source=lib/recipe.sh
source lib/recipe.sh
recipe_main "$@"
