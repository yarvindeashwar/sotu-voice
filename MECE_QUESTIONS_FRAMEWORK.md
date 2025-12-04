# MECE Questions Framework - Voice AI Analytics

## Overview
This framework enables the voice AI to answer **ALL** possible user questions about restaurant performance using a MECE (Mutually Exclusive, Collectively Exhaustive) structure.

## Implementation Status
✅ **COMPLETE** - All data infrastructure is in place and tested

### What's Been Built:

1. **MECE Question Taxonomy** - 6 main categories covering every possible question
2. **4-Week Trend Data** - Historical weekly metrics for all 3 demo stores
3. **Metrics Service Integration** - `get_weekly_trends()` method loads trend data
4. **Synthetic Data Generation** - Realistic weekly variations showing clear patterns

---

## MECE Question Categories

### 1. PERFORMANCE (How am I doing?)

**1A. Overall Performance**
- "How's my store doing overall?"
- "What's my current performance?"
- "Give me the big picture"

**1B. Trending Performance**
- "Am I getting better or worse?"
- "Show me my 4-week trend"
- "How am I tracking week over week?"

**1C. Comparative Performance**
- "Where do I rank?"
- "How do I compare to other stores?"
- "Am I above or below average?"

### 2. VOLUME METRICS (Order activity)

**2A. Absolute Volume**
- "How many orders did I get?"
- "What's my order volume?"
- "Total orders for the week?"

**2B. Volume Trends**
- "Are orders going up or down?"
- "Order volume trend?"
- "4-week order pattern?"

**2C. Volume by Platform**
- "Which platform has most orders?"
- "DoorDash vs UberEats volume?"
- "Platform breakdown?"

### 3. REVENUE METRICS (Money)

**3A. Total Sales**
- "How much revenue did I make?"
- "What are my sales?"
- "Total money coming in?"

**3B. Sales Trends**
- "Are sales going up?"
- "Revenue trend over 4 weeks?"
- "Am I making more money?"

**3C. Sales by Platform**
- "Which platform makes the most money?"
- "Revenue breakdown by platform?"
- "Where's my highest revenue?"

### 4. ERROR METRICS (Problems)

**4A. Error Rate**
- "What's my error rate?"
- "How many orders have problems?"
- "Percentage of bad orders?"

**4B. Error Trends**
- "Are errors getting better?"
- "Error rate trend?"
- "4-week error pattern?"

**4C. Error Types/Themes**
- "What's my biggest problem?"
- "Top error categories?"
- "What errors am I making most?"
- "Missing items vs wrong items?"

**4D. Error Costs**
- "How much am I losing to errors?"
- "Cost of mistakes?"
- "Money lost to refunds?"

**4E. Error Items**
- "Which menu items have most errors?"
- "Problem items?"
- "What should I fix first?"

**4F. Error Platform Analysis**
- "Which platform has most errors?"
- "DoorDash vs UberEats error rate?"
- "Platform error comparison?"

### 5. OPERATIONAL METRICS (Efficiency)

**5A. Wait Times**
- "How long are customers waiting?"
- "Average wait time?"
- "Wait time trend?"

**5B. Downtime**
- "How much downtime do I have?"
- "System uptime percentage?"
- "Downtime trend?"

**5C. Ratings**
- "What's my rating?"
- "How many 1-star reviews?"
- "Rating trend?"

### 6. DIAGNOSTIC (Root cause & Action)

**6A. Specific Problem Deep Dive**
- "Why is my error rate high?"
- "What's causing missing items?"
- "Drill into wrong item errors"

**6B. Time-Based Patterns**
- "When do most errors happen?"
- "Weekend vs weekday performance?"
- "Peak hour issues?"

**6C. Action Items**
- "What should I focus on?"
- "Top 3 priorities?"
- "What can I fix quickly?"

---

## Data Structure

### File: `weekly_data_cache.json`

```json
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
        "metrics": {
          "total_orders": 6030,
          "total_sales": 450207.58,
          "aov": 74.66,
          "error_rate": 2.63,
          "inaccurate_orders": 95,
          "cancelled_orders": 47,
          "missed_orders": 15,
          "downtime_pct": 0.06,
          "avg_wait_time": 2.6,
          "one_star_pct": 0.3,
          "avg_rating": 4.89
        },
        "platform_breakdown": [
          {
            "platform": "DoorDash",
            "orders": 2713,
            "sales": 202593.41,
            "error_rate": 2.41
          },
          ...
        ]
      },
      ...  // Last Week, 2 Weeks Ago, 3 Weeks Ago
    ],

    "trend_summary": {
      "orders": {
        "direction": "stable",
        "pct_change": 1.3,
        "status": "neutral",
        "4week_pattern": "declining"
      },
      "sales": {...},
      "error_rate": {...},
      "wait_time": {...},
      "downtime": {...},
      "rating": {...}
    }
  }
}
```

### Trend Patterns

- **"improving"** - Performance getting better over 4 weeks
- **"declining"** - Performance getting worse over 4 weeks
- **"stable"** - Consistent performance (< 5% variation)
- **"volatile"** - Significant swings (> 15% variation)

---

## Usage in Code

### MetricsService Integration

```python
from services.metrics import MetricsService

service = MetricsService()

# Get 4-week trend data
trends = service.get_weekly_trends("Glendale - Galleria Way", "dintaifung")

# Access weekly data
this_week = trends["weekly_trends"][0]
print(f"This week orders: {this_week['metrics']['total_orders']}")

# Access trend summaries
order_trend = trends["trend_summary"]["orders"]
print(f"Order pattern: {order_trend['4week_pattern']}")  # "declining"
print(f"Week-over-week: {order_trend['direction']} {order_trend['pct_change']}%")
```

### Example AI Responses

**User: "How are my orders trending?"**
```
AI: "Your orders are DOWN 1.3% week-over-week.
Looking at the 4-week pattern, you're in a declining trend.
This week you did 6,030 orders compared to 6,107 last week."
```

**User: "What's getting better and what's getting worse?"**
```
AI: "Good news on errors - you're STABLE at 2.6%, which is excellent.
Orders are DOWN slightly in a declining pattern.
Sales are holding STABLE. Your ratings remain strong at 4.89 stars."
```

**User: "Which platform should I focus on?"**
```
AI: "DoorDash is your volume leader with 2,713 orders and the LOWEST error rate at 2.4%.
UberEats has 2,110 orders but a slightly higher 2.7% error rate.
I'd focus on UberEats to bring that error rate down."
```

---

## Demo Store Characteristics

### Glendale (Din Tai Fung)
- **Order Trend**: Declining (slightly down over 4 weeks)
- **Error Trend**: Stable (low and consistent)
- **Character**: High performer with recent volume dip

### NYC (Din Tai Fung)
- **Order Trend**: Stable
- **Error Trend**: Stable but HIGH (8.15%)
- **Character**: Consistent volume but quality issues

### Seattle (Dave's Hot Chicken)
- **Order Trend**: Volatile (big swings week to week)
- **Error Trend**: Stable (moderate 4.78%)
- **Character**: Unpredictable volume, decent quality

---

## Regenerating Data

To update with fresh weekly trends:

```bash
cd ~/projects/sotu-voice
/Users/arvindeashwar/pptx-env/bin/python3 generate_synthetic_trends.py
```

This will regenerate `weekly_data_cache.json` with new random variations (seeded for reproducibility).

---

##  Implementation Checklist

✅ MECE framework documented (6 categories, 60+ question types)
✅ Weekly data structure designed
✅ Synthetic data generator created
✅ 4 weeks of data for 3 stores generated
✅ MetricsService.get_weekly_trends() implemented
✅ Data loading tested and verified

### Still To Do (Optional):

- [ ] Update main.py to pass trend data to AI context
- [ ] Add trend analysis prompts to AI instructions
- [ ] Test voice AI with trend questions
- [ ] Replace synthetic data with real BigQuery data

---

## Key Files

| File | Purpose |
|------|---------|
| `weekly_data_cache.json` | 4-week trend data for all stores |
| `generate_synthetic_trends.py` | Script to regenerate trend data |
| `services/metrics.py` | MetricsService with `get_weekly_trends()` |
| `fetch_weekly_data.py` | BigQuery query templates (for future real data) |
| `MECE_QUESTIONS_FRAMEWORK.md` | This documentation |

---

## Analyst Notes

This framework follows McKinsey-style MECE principles:

1. **Mutually Exclusive** - Each question type falls into exactly ONE category
2. **Collectively Exhaustive** - ALL possible questions are covered
3. **Action-Oriented** - Questions lead to specific, quantifiable insights
4. **Pyramid Structure** - Answers lead with conclusion, support with data

The voice AI should:
- Lead with the ANSWER first ("Orders are DOWN 5%")
- Support with specific data ("6,030 this week vs 6,350 last week")
- Add context ("This is part of a 4-week declining trend")
- Suggest action when appropriate ("Focus on UberEats to reduce errors")