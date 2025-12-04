#!/usr/bin/env python3
"""
Fetch 4-week historical data for all demo stores.
This script populates comprehensive weekly trend data to answer ALL MECE user questions.
"""

from google.cloud import bigquery
import json
from datetime import datetime, timedelta
import os

# Initialize BigQuery client
project_id = "agot-data"
client = bigquery.Client(project=project_id)

# Demo stores configuration
DEMO_STORES = [
    {"b_name": "Glendale - Galleria Way", "chain": "dintaifung", "id": "glendale"},
    {"b_name": "New York - Broadway", "chain": "dintaifung", "id": "nyc"},
    {"b_name": "1205 - Pike St,Seattle,WA", "chain": "Daves", "id": "seattle"}
]

def get_week_ranges():
    """Calculate 4 week ranges ending today"""
    today = datetime.now().date()

    weeks = []
    for i in range(4):
        week_end = today - timedelta(days=i*7)
        week_start = week_end - timedelta(days=6)

        if i == 0:
            label = "This Week"
        elif i == 1:
            label = "Last Week"
        elif i == 2:
            label = "2 Weeks Ago"
        else:
            label = "3 Weeks Ago"

        weeks.append({
            "label": label,
            "start": week_start.strftime("%Y-%m-%d"),
            "end": week_end.strftime("%Y-%m-%d")
        })

    return weeks

def fetch_weekly_metrics(b_name, chain, week_start, week_end):
    """
    Fetch comprehensive metrics for a single week.
    Covers ALL MECE categories:
    1. Performance (overall + trends)
    2. Volume (orders)
    3. Revenue (sales)
    4. Errors (rate, themes, items, cost)
    5. Operations (wait time, downtime, ratings)
    """

    query = """
    -- CORE METRICS (Performance, Volume, Revenue, Operations)
    WITH weekly_metrics AS (
        SELECT
            -- Volume metrics
            COALESCE(SUM(Total_Number_Of_Orders), 0) as total_orders,

            -- Revenue metrics
            ROUND(COALESCE(SUM(sales), 0), 2) as total_sales,
            ROUND(SAFE_DIVIDE(SUM(sales), SUM(Total_Number_Of_Orders)), 2) as aov,

            -- Error metrics
            SUM(COALESCE(inaccurate_orders, 0)) as inaccurate_orders,
            SUM(COALESCE(cancelled_orders, 0)) as cancelled_orders,
            SUM(COALESCE(missed_orders, 0)) as missed_orders,
            ROUND(SAFE_DIVIDE(
                SUM(COALESCE(inaccurate_orders, 0) + COALESCE(cancelled_orders, 0) + COALESCE(missed_orders, 0)),
                SUM(Total_Number_Of_Orders)
            ) * 100, 2) as error_rate,

            -- Operational metrics
            ROUND(SAFE_DIVIDE(SUM(COALESCE(downtime_min, 0)), SUM(COALESCE(menu_minutes, 1))) * 100, 2) as downtime_pct,
            ROUND(SAFE_DIVIDE(
                SUM(COALESCE(avoidable_wait_time_restaurant, 0) * COALESCE(high_wait_orders, 0)),
                SUM(COALESCE(high_wait_orders, 1))
            ), 1) as avg_wait_time,

            -- Rating metrics
            ROUND(SAFE_DIVIDE(SUM(COALESCE(one_tot_ratings, 0)), SUM(COALESCE(tot_ratings, 1))) * 100, 1) as one_star_pct,
            ROUND(SAFE_DIVIDE(
                SUM(COALESCE(avg_rating, 0) * COALESCE(tot_ratings, 0)),
                SUM(COALESCE(tot_ratings, 1))
            ), 2) as avg_rating
        FROM `elt_data.slug_kpi_daily_v2` k
        INNER JOIN `restaurant_aggregate_metrics.slug_am_mapping` sam USING(slug)
        WHERE date BETWEEN @week_start AND @week_end
            AND sam.b_name = @b_name
            AND sam.chain = @chain
    ),

    -- PLATFORM BREAKDOWN (Volume, Revenue, Errors by Platform)
    platform_metrics AS (
        SELECT
            k.platform,
            COALESCE(SUM(Total_Number_Of_Orders), 0) as orders,
            ROUND(COALESCE(SUM(sales), 0), 2) as sales,
            ROUND(SAFE_DIVIDE(
                SUM(COALESCE(inaccurate_orders, 0) + COALESCE(cancelled_orders, 0) + COALESCE(missed_orders, 0)),
                SUM(Total_Number_Of_Orders)
            ) * 100, 2) as error_rate
        FROM `elt_data.slug_kpi_daily_v2` k
        INNER JOIN `restaurant_aggregate_metrics.slug_am_mapping` sam USING(slug)
        WHERE date BETWEEN @week_start AND @week_end
            AND sam.b_name = @b_name
            AND sam.chain = @chain
        GROUP BY k.platform
        ORDER BY orders DESC
    ),

    -- ERROR THEMES (Top error categories with costs)
    error_themes AS (
        SELECT
            IFNULL(theme, 'Un-Labelled') as theme,
            COUNT(DISTINCT order_id) as orders,
            COUNT(*) as instances,
            ROUND(SUM(CASE
                WHEN error_category = 'Entirely Wrong Order' THEN total_price
                ELSE CAST(error_charge AS FLOAT64)
            END), 2) as cost
        FROM (
            SELECT slug, order_id, item_name, error_category, error_charge, total_price, theme, order_timestamp
            FROM `elt_data.del_intelligence_flattened`
            WHERE DATE(order_timestamp) BETWEEN @week_start AND @week_end

            UNION ALL

            SELECT slug, order_id, item_name, error_category, CAST(error_charge AS FLOAT64), total_price,
                   NULL as theme, order_timestamp
            FROM `elt_data.dd_error_details`
            WHERE DATE(order_timestamp) BETWEEN @week_start AND @week_end

            UNION ALL

            SELECT slug, order_id, item_name, error_category, error_charge, total_price,
                   NULL as theme, order_timestamp
            FROM `elt_data.ue_error_details`
            WHERE DATE(order_timestamp) BETWEEN @week_start AND @week_end
        ) errors
        INNER JOIN `restaurant_aggregate_metrics.slug_am_mapping` sam USING(slug)
        WHERE sam.b_name = @b_name
            AND sam.chain = @chain
        GROUP BY theme
        ORDER BY cost DESC
        LIMIT 5
    ),

    -- ERROR ITEMS (Top problematic menu items)
    error_items AS (
        SELECT
            item_name,
            COUNT(DISTINCT order_id) as orders,
            COUNT(*) as instances,
            ROUND(SUM(CASE
                WHEN error_category = 'Entirely Wrong Order' THEN total_price
                ELSE CAST(error_charge AS FLOAT64)
            END), 2) as cost
        FROM (
            SELECT slug, order_id, item_name, error_category, error_charge, total_price, order_timestamp
            FROM `elt_data.del_intelligence_flattened`
            WHERE DATE(order_timestamp) BETWEEN @week_start AND @week_end

            UNION ALL

            SELECT slug, order_id, item_name, error_category, CAST(error_charge AS FLOAT64), total_price, order_timestamp
            FROM `elt_data.dd_error_details`
            WHERE DATE(order_timestamp) BETWEEN @week_start AND @week_end

            UNION ALL

            SELECT slug, order_id, item_name, error_category, error_charge, total_price, order_timestamp
            FROM `elt_data.ue_error_details`
            WHERE DATE(order_timestamp) BETWEEN @week_start AND @week_end
        ) errors
        INNER JOIN `restaurant_aggregate_metrics.slug_am_mapping` sam USING(slug)
        WHERE sam.b_name = @b_name
            AND sam.chain = @chain
        GROUP BY item_name
        ORDER BY cost DESC
        LIMIT 5
    )

    -- AGGREGATE RESULTS
    SELECT
        (SELECT AS STRUCT * FROM weekly_metrics) as metrics,
        ARRAY(SELECT AS STRUCT * FROM platform_metrics) as platform_breakdown,
        ARRAY(SELECT AS STRUCT * FROM error_themes) as error_themes,
        ARRAY(SELECT AS STRUCT * FROM error_items) as top_error_items
    """

    job_config = bigquery.QueryJobConfig(
        query_parameters=[
            bigquery.ScalarQueryParameter("b_name", "STRING", b_name),
            bigquery.ScalarQueryParameter("chain", "STRING", chain),
            bigquery.ScalarQueryParameter("week_start", "DATE", week_start),
            bigquery.ScalarQueryParameter("week_end", "DATE", week_end),
        ]
    )

    try:
        result = list(client.query(query, job_config=job_config).result())
        if result:
            row = result[0]

            # Convert to dict
            data = {
                "metrics": dict(row.metrics),
                "platform_breakdown": [dict(p) for p in row.platform_breakdown],
                "error_themes": [dict(e) for e in row.error_themes],
                "top_error_items": [dict(i) for i in row.top_error_items]
            }

            return data
        return None
    except Exception as e:
        print(f"Error fetching data for {b_name}, week {week_start} to {week_end}: {e}")
        return None

def calculate_trends(weekly_data):
    """
    Calculate trend summaries for quick natural language answers.

    Answers questions like:
    - "Are orders going up or down?"
    - "Am I getting better or worse?"
    - "What's the trend?"
    """
    if len(weekly_data) < 2:
        return {}

    this_week = weekly_data[0]["metrics"]
    last_week = weekly_data[1]["metrics"]

    def calc_change(current, previous, higher_is_better=True):
        if previous == 0:
            return {"direction": "stable", "pct_change": 0, "status": "neutral"}

        pct = round(((current - previous) / previous) * 100, 1)

        if abs(pct) < 2:
            direction = "stable"
            status = "neutral"
        elif pct > 0:
            direction = "up"
            status = "good" if higher_is_better else "bad"
        else:
            direction = "down"
            status = "bad" if higher_is_better else "good"

        return {
            "direction": direction,
            "pct_change": abs(pct),
            "status": status
        }

    # Calculate 4-week pattern
    def calc_pattern(values):
        if len(values) < 3:
            return "insufficient_data"

        # Check if generally improving (more recent values are better)
        recent_avg = sum(values[:2]) / 2
        older_avg = sum(values[2:]) / 2

        # Check volatility
        max_val = max(values)
        min_val = min(values)
        if min_val > 0:
            volatility = (max_val - min_val) / min_val
            if volatility > 0.15:
                return "volatile"

        if abs(recent_avg - older_avg) < (older_avg * 0.05):
            return "stable"
        elif recent_avg > older_avg:
            return "improving"
        else:
            return "declining"

    order_values = [w["metrics"]["total_orders"] for w in weekly_data]
    sales_values = [w["metrics"]["total_sales"] for w in weekly_data]
    error_values = [w["metrics"]["error_rate"] for w in weekly_data]

    return {
        "orders": {
            **calc_change(this_week["total_orders"], last_week["total_orders"], True),
            "4week_pattern": calc_pattern(order_values)
        },
        "sales": {
            **calc_change(this_week["total_sales"], last_week["total_sales"], True),
            "4week_pattern": calc_pattern(sales_values)
        },
        "error_rate": {
            **calc_change(this_week["error_rate"], last_week["error_rate"], False),
            "4week_pattern": calc_pattern([100 - e for e in error_values])  # Invert so "improving" means lower errors
        },
        "wait_time": calc_change(this_week["avg_wait_time"], last_week["avg_wait_time"], False),
        "downtime": calc_change(this_week["downtime_pct"], last_week["downtime_pct"], False),
        "rating": calc_change(this_week["avg_rating"], last_week["avg_rating"], True)
    }

def main():
    """Fetch all data and output to JSON"""

    print("Fetching 4-week historical data for all demo stores...")
    print("=" * 60)

    weeks = get_week_ranges()
    all_data = {}

    for store in DEMO_STORES:
        print(f"\nProcessing: {store['b_name']} ({store['chain']})")

        weekly_data = []
        for week in weeks:
            print(f"  Fetching {week['label']}: {week['start']} to {week['end']}")
            data = fetch_weekly_metrics(
                store["b_name"],
                store["chain"],
                week["start"],
                week["end"]
            )

            if data:
                weekly_data.append({
                    "week_label": week["label"],
                    "week_start": week["start"],
                    "week_end": week["end"],
                    **data
                })

        # Calculate trends
        trends = calculate_trends(weekly_data)

        # Store data
        cache_key = (store["b_name"], store["chain"])
        all_data[str(cache_key)] = {
            "store_id": store["id"],
            "b_name": store["b_name"],
            "chain": store["chain"],
            "weekly_trends": weekly_data,
            "trend_summary": trends,
            "last_updated": datetime.now().isoformat()
        }

        print(f"  ✓ Fetched {len(weekly_data)} weeks of data")
        print(f"  ✓ Order trend: {trends.get('orders', {}).get('4week_pattern', 'N/A')}")
        print(f"  ✓ Error trend: {trends.get('error_rate', {}).get('4week_pattern', 'N/A')}")

    # Save to file
    output_file = "/Users/arvindeashwar/projects/sotu-voice/weekly_data_cache.json"
    with open(output_file, 'w') as f:
        json.dump(all_data, f, indent=2, default=str)

    print("\n" + "=" * 60)
    print(f"✓ Data saved to: {output_file}")
    print(f"✓ Total stores processed: {len(DEMO_STORES)}")
    print(f"✓ Total weeks per store: {len(weeks)}")
    print("\nNext step: Update services/metrics.py to load this data")

if __name__ == "__main__":
    main()
