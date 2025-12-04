#!/usr/bin/env python3
"""
Fetch 4-week historical data using MCP BigQuery directly.
This bypasses authentication issues.
"""

import json
from datetime import datetime, timedelta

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

def build_query(b_name, chain, week_start, week_end):
    """Build the comprehensive weekly metrics query"""

    return f"""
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
        WHERE date BETWEEN '{week_start}' AND '{week_end}'
            AND sam.b_name = '{b_name}'
            AND sam.chain = '{chain}'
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
        WHERE date BETWEEN '{week_start}' AND '{week_end}'
            AND sam.b_name = '{b_name}'
            AND sam.chain = '{chain}'
        GROUP BY k.platform
        ORDER BY orders DESC
    )

    -- AGGREGATE RESULTS (simplified - just metrics and platform)
    SELECT
        (SELECT AS STRUCT * FROM weekly_metrics) as metrics,
        ARRAY(SELECT AS STRUCT * FROM platform_metrics) as platform_breakdown
    """

# Print instructions for using MCP
print("=" * 70)
print("WEEKLY DATA FETCH - USING MCP BIGQUERY TOOL")
print("=" * 70)
print()
print("To fetch data for each store/week combination, run these MCP queries:")
print()

weeks = get_week_ranges()

for store in DEMO_STORES:
    print(f"\n{'='*70}")
    print(f"STORE: {store['b_name']} ({store['chain']})")
    print('='*70)

    for week in weeks:
        print(f"\n-- {week['label']}: {week['start']} to {week['end']}")
        print(f"# Save output to: {store['id']}_{week['label'].replace(' ', '_').lower()}.json")
        print()
        query = build_query(store['b_name'], store['chain'], week['start'], week['end'])
        print(query)
        print()

print("\n" + "=" * 70)
print("AFTER RUNNING ALL QUERIES:")
print("=" * 70)
print("""
Combine all results into this structure in weekly_data_cache.json:

{
  "('Glendale - Galleria Way', 'dintaifung')": {
    "store_id": "glendale",
    "b_name": "Glendale - Galleria Way",
    "chain": "dintaifung",
    "weekly_trends": [
      {
        "week_label": "This Week",
        "week_start": "2025-11-23",
        "week_end": "2025-11-29",
        "metrics": {...},  # From MCP query result
        "platform_breakdown": [...],  # From MCP query result
        "error_themes": [...],  # Manually copy from existing fallback_data
        "top_error_items": [...]  # Manually copy from existing fallback_data
      },
      ... (repeat for Last Week, 2 Weeks Ago, 3 Weeks Ago)
    ],
    "trend_summary": {
      # Calculate after getting all weeks
      "orders": {"direction": "up", "pct_change": 5.2, "4week_pattern": "improving"},
      "sales": {...},
      "error_rate": {...}
    }
  },
  ... (repeat for NYC and Seattle stores)
}
""")
