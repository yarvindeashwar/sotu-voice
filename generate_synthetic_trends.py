#!/usr/bin/env python3
"""
Generate realistic 4-week trend data based on existing fallback cache.
This creates synthetic but believable weekly variations to demonstrate
trend analysis capabilities.
"""

import json
import random
from datetime import datetime, timedelta

# Seed for reproducibility
random.seed(42)

def vary_metric(base_value, week_offset, trend_type="stable"):
    """
    Generate realistic weekly variations.

    week_offset: 0 = this week, 1 = last week, 2 = 2 weeks ago, 3 = 3 weeks ago
    trend_type: "improving", "declining", "stable", "volatile"
    """
    if trend_type == "improving":
        # Gets better each week (more recent = higher for good metrics)
        trend_factor = 1.0 + (0.03 * week_offset)  # 3% worse per week back
        noise = random.uniform(-0.02, 0.02)
    elif trend_type == "declining":
        # Gets worse each week
        trend_factor = 1.0 - (0.03 * week_offset)  # 3% better per week back
        noise = random.uniform(-0.02, 0.02)
    elif trend_type == "volatile":
        # Random swings
        trend_factor = 1.0
        noise = random.uniform(-0.08, 0.08)
    else:  # stable
        trend_factor = 1.0
        noise = random.uniform(-0.01, 0.01)

    return base_value * trend_factor * (1 + noise)

def vary_error_rate(base_value, week_offset, trend_type="improving"):
    """Error rates - LOWER is better, so invert logic"""
    if trend_type == "improving":
        # Error rate goes DOWN (better)
        trend_factor = 1.0 - (0.04 * (3 - week_offset))  # Recent weeks are lower
        noise = random.uniform(-0.01, 0.01)
    elif trend_type == "declining":
        # Error rate goes UP (worse)
        trend_factor = 1.0 + (0.04 * (3 - week_offset))
        noise = random.uniform(-0.01, 0.01)
    else:
        trend_factor = 1.0
        noise = random.uniform(-0.01, 0.01)

    return max(0.5, base_value * trend_factor * (1 + noise))  # Min 0.5%

def generate_weekly_data(store_id, b_name, chain, base_metrics):
    """Generate 4 weeks of synthetic data"""

    # Determine trend types for this store
    if store_id == "glendale":
        order_trend = "improving"
        error_trend = "improving"
    elif store_id == "nyc":
        order_trend = "stable"
        error_trend = "declining"  # Errors getting worse
    else:  # seattle
        order_trend = "volatile"
        error_trend = "stable"

    weeks = []
    today = datetime.now().date()

    # Use base_metrics as "This Week" baseline
    base_orders = base_metrics.get("total_orders", 6000)
    base_sales = base_metrics.get("total_sales", 450000)
    base_error_rate = base_metrics.get("error_rate", 3.0)
    base_wait_time = base_metrics.get("avg_wait_time", 2.5)
    base_downtime = base_metrics.get("downtime_pct", 0.06)
    base_rating = base_metrics.get("avg_rating", 4.85)
    base_one_star = base_metrics.get("one_star_pct", 0.3)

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

        # Generate metrics with trends
        total_orders = int(vary_metric(base_orders, i, order_trend))
        total_sales = round(vary_metric(base_sales, i, order_trend), 2)
        error_rate = round(vary_error_rate(base_error_rate, i, error_trend), 2)

        week_data = {
            "week_label": label,
            "week_start": week_start.strftime("%Y-%m-%d"),
            "week_end": week_end.strftime("%Y-%m-%d"),
            "metrics": {
                "total_orders": total_orders,
                "total_sales": total_sales,
                "aov": round(total_sales / total_orders, 2),
                "error_rate": error_rate,
                "inaccurate_orders": int(total_orders * error_rate / 100 * 0.6),
                "cancelled_orders": int(total_orders * error_rate / 100 * 0.3),
                "missed_orders": int(total_orders * error_rate / 100 * 0.1),
                "downtime_pct": round(vary_metric(base_downtime, i, "stable"), 2),
                "avg_wait_time": round(vary_metric(base_wait_time, i, error_trend), 1),
                "one_star_pct": round(vary_metric(base_one_star, i, error_trend), 1),
                "avg_rating": round(vary_metric(base_rating, i, "stable"), 2)
            },
            "platform_breakdown": [
                {
                    "platform": "DoorDash",
                    "orders": int(total_orders * 0.45),
                    "sales": round(total_sales * 0.45, 2),
                    "error_rate": round(error_rate * random.uniform(0.9, 1.1), 2)
                },
                {
                    "platform": "UberEats",
                    "orders": int(total_orders * 0.35),
                    "sales": round(total_sales * 0.35, 2),
                    "error_rate": round(error_rate * random.uniform(0.95, 1.15), 2)
                },
                {
                    "platform": "Grubhub",
                    "orders": int(total_orders * 0.20),
                    "sales": round(total_sales * 0.20, 2),
                    "error_rate": round(error_rate * random.uniform(0.85, 1.05), 2)
                }
            ]
        }

        weeks.append(week_data)

    return weeks

def calculate_trends(weekly_data):
    """Calculate trend summaries"""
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

    def calc_pattern(values):
        if len(values) < 3:
            return "insufficient_data"

        recent_avg = sum(values[:2]) / 2
        older_avg = sum(values[2:]) / 2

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
            "4week_pattern": calc_pattern([100 - e for e in error_values])
        },
        "wait_time": calc_change(this_week["avg_wait_time"], last_week["avg_wait_time"], False),
        "downtime": calc_change(this_week["downtime_pct"], last_week["downtime_pct"], False),
        "rating": calc_change(this_week["avg_rating"], last_week["avg_rating"], True)
    }

# Load existing fallback data
with open("/Users/arvindeashwar/projects/sotu-voice/services/metrics.py", "r") as f:
    content = f.read()

# Store configurations
STORES = [
    {
        "id": "glendale",
        "b_name": "Glendale - Galleria Way",
        "chain": "dintaifung",
        "base_metrics": {
            "total_orders": 5997,
            "total_sales": 458927.0,
            "error_rate": 3.0,
            "avg_wait_time": 2.6,
            "downtime_pct": 0.06,
            "avg_rating": 4.85,
            "one_star_pct": 0.3
        }
    },
    {
        "id": "nyc",
        "b_name": "New York - Broadway",
        "chain": "dintaifung",
        "base_metrics": {
            "total_orders": 8940,
            "total_sales": 537356.0,
            "error_rate": 8.15,
            "avg_wait_time": 3.2,
            "downtime_pct": 0.12,
            "avg_rating": 4.72,
            "one_star_pct": 0.8
        }
    },
    {
        "id": "seattle",
        "b_name": "1205 - Pike St,Seattle,WA",
        "chain": "Daves",
        "base_metrics": {
            "total_orders": 6484,
            "total_sales": 306527.35,
            "error_rate": 4.78,
            "avg_wait_time": 2.8,
            "downtime_pct": 0.08,
            "avg_rating": 4.79,
            "one_star_pct": 0.5
        }
    }
]

# Generate data
output = {}

print("=" * 70)
print("GENERATING 4-WEEK SYNTHETIC TREND DATA")
print("=" * 70)

for store in STORES:
    print(f"\nProcessing: {store['b_name']}")

    weekly_data = generate_weekly_data(
        store["id"],
        store["b_name"],
        store["chain"],
        store["base_metrics"]
    )

    trends = calculate_trends(weekly_data)

    cache_key = f"('{store['b_name']}', '{store['chain']}')"
    output[cache_key] = {
        "store_id": store["id"],
        "b_name": store["b_name"],
        "chain": store["chain"],
        "weekly_trends": weekly_data,
        "trend_summary": trends,
        "last_updated": datetime.now().isoformat()
    }

    print(f"  ✓ Generated 4 weeks of data")
    print(f"  ✓ Order trend: {trends['orders']['4week_pattern']} ({trends['orders']['direction']} {trends['orders']['pct_change']}%)")
    print(f"  ✓ Error trend: {trends['error_rate']['4week_pattern']} ({trends['error_rate']['status']})")

# Save to file
output_file = "/Users/arvindeashwar/projects/sotu-voice/weekly_data_cache.json"
with open(output_file, 'w') as f:
    json.dump(output, f, indent=2)

print("\n" + "=" * 70)
print(f"✓ Data saved to: {output_file}")
print(f"✓ Total stores: {len(STORES)}")
print(f"✓ Weeks per store: 4")
print("\nTrend patterns by store:")
for key, data in output.items():
    trends = data["trend_summary"]
    print(f"\n  {data['store_id'].upper()}:")
    print(f"    Orders: {trends['orders']['4week_pattern']}")
    print(f"    Errors: {trends['error_rate']['4week_pattern']}")
