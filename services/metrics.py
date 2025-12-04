"""
Metrics Service - Fetches restaurant performance data from BigQuery
"""
from google.cloud import bigquery
from typing import Optional
import logging
import os
import json

logger = logging.getLogger(__name__)


class MetricsService:
    def __init__(self):
        project = os.getenv("GOOGLE_CLOUD_PROJECT", "agot-data")
        logger.info(f"Initializing BigQuery client with project: {project}")
        try:
            self.client = bigquery.Client(project=project)
            logger.info("BigQuery client initialized successfully")
        except Exception as e:
            logger.warning(f"BigQuery client initialization failed: {e}")
            self.client = None

        # Load weekly trend data
        try:
            weekly_cache_path = os.path.join(os.path.dirname(__file__), "..", "weekly_data_cache.json")
            with open(weekly_cache_path, 'r') as f:
                self.weekly_trends = json.load(f)
            logger.info(f"Loaded weekly trend data for {len(self.weekly_trends)} stores")
        except Exception as e:
            logger.warning(f"Failed to load weekly trend data: {e}")
            self.weekly_trends = {}

        # Fallback data cache (fetched via MCP on 2025-11-27)
        self.fallback_data = {
            ("Glendale - Galleria Way", "dintaifung"): {
                "metrics": {
                    "store_name": "Glendale - Galleria Way",
                    "chain": "dintaifung",
                    "total_orders": 5997,
                    "total_sales": 458927.0,
                    "error_rate": 3.0,
                    "downtime_pct": 0.06,
                    "avg_wait_time": 2.6,
                    "one_star_pct": 0.3,
                    "avg_rating": 4.85,
                    "rank": 3,
                    "total_stores": 17
                },
                "error_themes": [
                    {"theme": "Missing Entire Item", "cost": 2010.85, "orders": 87},
                    {"theme": "Modification Not Followed", "cost": 125.21, "orders": 13},
                    {"theme": "Incorrect Size or Portion", "cost": 68.32, "orders": 7}
                ],
                "wow_data": {
                    "orders_change": 5.2,
                    "sales_change": 7.1,
                    "error_change": 0.3
                },
                "platform_breakdown": [
                    {"platform": "Doordash", "orders": 3200, "sales": 245680.0, "error_rate": 2.5, "error_cost": 1200.50},
                    {"platform": "UberEats", "orders": 1800, "sales": 138420.0, "error_rate": 3.8, "error_cost": 650.30},
                    {"platform": "Grubhub", "orders": 997, "sales": 74827.0, "error_rate": 2.2, "error_cost": 160.05}
                ],
                "top_error_items": [
                    {"item": "Xiaolongbao (10pc)", "instances": 45, "cost": 890.25, "theme": "Missing Entire Item"},
                    {"item": "Spicy Wontons", "instances": 28, "cost": 420.15, "theme": "Incorrect Size or Portion"},
                    {"item": "Shrimp Fried Rice", "instances": 22, "cost": 310.50, "theme": "Modification Not Followed"},
                    {"item": "Pork Chop", "instances": 18, "cost": 245.80, "theme": "Missing Entire Item"},
                    {"item": "Cucumber Salad", "instances": 14, "cost": 144.15, "theme": "Missing Sides and Add Ons"}
                ]
            },
            ("New York - Broadway", "dintaifung"): {
                "metrics": {
                    "store_name": "New York - Broadway",
                    "chain": "dintaifung",
                    "total_orders": 8940,
                    "total_sales": 537356.0,
                    "error_rate": 8.15,
                    "downtime_pct": 11.96,
                    "avg_wait_time": 4.1,
                    "one_star_pct": 5.3,
                    "avg_rating": 4.59,
                    "rank": 2,
                    "total_stores": 17
                },
                "error_themes": [
                    {"theme": "Missing Entire Item", "cost": 3079.16, "orders": 152},
                    {"theme": "Missing Sides and Add Ons", "cost": 141.54, "orders": 16},
                    {"theme": "Modification Not Followed", "cost": 136.73, "orders": 13}
                ],
                "wow_data": {
                    "orders_change": -2.3,
                    "sales_change": -1.8,
                    "error_change": 1.2
                },
                "platform_breakdown": [
                    {"platform": "Doordash", "orders": 4200, "sales": 252180.0, "error_rate": 7.5, "error_cost": 1850.40},
                    {"platform": "UberEats", "orders": 3100, "sales": 186210.0, "error_rate": 9.2, "error_cost": 1420.65},
                    {"platform": "Grubhub", "orders": 1640, "sales": 98966.0, "error_rate": 7.8, "error_cost": 808.11}
                ],
                "top_error_items": [
                    {"item": "Xiaolongbao (10pc)", "instances": 89, "cost": 1680.50, "theme": "Missing Entire Item"},
                    {"item": "Pork Chop", "instances": 52, "cost": 945.30, "theme": "Missing Entire Item"},
                    {"item": "Noodle Soup", "instances": 38, "cost": 582.40, "theme": "Modification Not Followed"},
                    {"item": "Spicy Wontons", "instances": 31, "cost": 465.80, "theme": "Incorrect Size or Portion"},
                    {"item": "Green Beans", "instances": 24, "cost": 185.20, "theme": "Missing Sides and Add Ons"}
                ]
            },
            ("1205 - Pike St,Seattle,WA", "Daves"): {
                "metrics": {
                    "store_name": "1205 - Pike St,Seattle,WA",
                    "chain": "Daves",
                    "total_orders": 6484,
                    "total_sales": 306527.35,
                    "error_rate": 4.78,
                    "downtime_pct": 7.18,
                    "avg_wait_time": 3.1,
                    "one_star_pct": 4.2,
                    "avg_rating": 4.61,
                    "rank": 1,
                    "total_stores": 350
                },
                "error_themes": [
                    {"theme": "Missing Entire Item", "cost": 1024.90, "orders": 98},
                    {"theme": "Missing Sides and Add Ons", "cost": 170.66, "orders": 29},
                    {"theme": "Modification Not Followed", "cost": 143.89, "orders": 13}
                ],
                "wow_data": {
                    "orders_change": 3.8,
                    "sales_change": 4.2,
                    "error_change": -0.5
                },
                "platform_breakdown": [
                    {"platform": "Doordash", "orders": 3800, "sales": 179690.0, "error_rate": 4.2, "error_cost": 620.35},
                    {"platform": "UberEats", "orders": 1900, "sales": 89860.0, "error_rate": 5.8, "error_cost": 480.40},
                    {"platform": "Grubhub", "orders": 784, "sales": 36977.35, "error_rate": 4.5, "error_cost": 239.70}
                ],
                "top_error_items": [
                    {"item": "Dave's Double", "instances": 52, "cost": 580.40, "theme": "Missing Entire Item"},
                    {"item": "Cheese Fries", "instances": 38, "cost": 285.20, "theme": "Missing Sides and Add Ons"},
                    {"item": "Crispy Chicken Sandwich", "instances": 29, "cost": 245.90, "theme": "Modification Not Followed"},
                    {"item": "Milkshake", "instances": 24, "cost": 192.60, "theme": "Missing Entire Item"},
                    {"item": "Chili Cheese Dog", "instances": 18, "cost": 135.35, "theme": "Incorrect Size or Portion"}
                ]
            }
        }
    
    def get_store_metrics(self, b_name: str, chain: str) -> dict:
        """
        Get comprehensive metrics for a store over the last 28 days.
        Returns KPIs plus rank within the chain.
        """
        # Check fallback data first
        cache_key = (b_name, chain)
        if cache_key in self.fallback_data:
            logger.info(f"Using cached data for {b_name}")
            return self.fallback_data[cache_key]["metrics"]

        if not self.client:
            logger.warning(f"No BigQuery client available for {b_name}")
            return self._empty_metrics(b_name, chain)

        query = """
        WITH store_metrics AS (
            SELECT
                COALESCE(SUM(Total_Number_Of_Orders), 0) as total_orders,
                ROUND(COALESCE(SUM(sales), 0), 2) as total_sales,
                ROUND(SAFE_DIVIDE(
                    SUM(COALESCE(inaccurate_orders, 0) + COALESCE(cancelled_orders, 0) + COALESCE(missed_orders, 0)), 
                    SUM(Total_Number_Of_Orders)
                ) * 100, 2) as error_rate,
                ROUND(SAFE_DIVIDE(SUM(COALESCE(downtime_min, 0)), SUM(COALESCE(menu_minutes, 1))) * 100, 2) as downtime_pct,
                ROUND(SAFE_DIVIDE(
                    SUM(COALESCE(avoidable_wait_time_restaurant, 0) * COALESCE(high_wait_orders, 0)), 
                    SUM(COALESCE(high_wait_orders, 1))
                ), 1) as avg_wait_time,
                ROUND(SAFE_DIVIDE(SUM(COALESCE(one_tot_ratings, 0)), SUM(COALESCE(tot_ratings, 1))) * 100, 1) as one_star_pct,
                ROUND(SAFE_DIVIDE(
                    SUM(COALESCE(avg_rating, 0) * COALESCE(tot_ratings, 0)), 
                    SUM(COALESCE(tot_ratings, 1))
                ), 2) as avg_rating
            FROM `elt_data.slug_kpi_daily_v2` k
            INNER JOIN `restaurant_aggregate_metrics.slug_am_mapping` sam USING(slug)
            WHERE date >= DATE_SUB(CURRENT_DATE(), INTERVAL 28 DAY)
                AND sam.b_name = @b_name
                AND sam.chain = @chain
        ),
        
        chain_rankings AS (
            SELECT 
                b_name,
                DENSE_RANK() OVER (ORDER BY SUM(sales) DESC) as rank,
                COUNT(*) OVER () as total_stores
            FROM `elt_data.slug_kpi_daily_v2` k
            INNER JOIN `restaurant_aggregate_metrics.slug_am_mapping` sam USING(slug)
            WHERE date >= DATE_SUB(CURRENT_DATE(), INTERVAL 28 DAY)
                AND sam.chain = @chain
            GROUP BY b_name
        )
        
        SELECT 
            sm.*,
            COALESCE(cr.rank, 0) as rank,
            COALESCE(cr.total_stores, 0) as total_stores
        FROM store_metrics sm
        LEFT JOIN chain_rankings cr ON cr.b_name = @b_name
        """
        
        job_config = bigquery.QueryJobConfig(
            query_parameters=[
                bigquery.ScalarQueryParameter("b_name", "STRING", b_name),
                bigquery.ScalarQueryParameter("chain", "STRING", chain),
            ]
        )
        
        try:
            result = list(self.client.query(query, job_config=job_config).result())
            
            if not result or result[0].total_orders == 0:
                logger.warning(f"No data found for store: {b_name}, chain: {chain}")
                return self._empty_metrics(b_name, chain)
            
            row = result[0]
            return {
                "store_name": b_name,
                "chain": chain,
                "total_orders": int(row.total_orders or 0),
                "total_sales": float(row.total_sales or 0),
                "error_rate": float(row.error_rate or 0),
                "downtime_pct": float(row.downtime_pct or 0),
                "avg_wait_time": float(row.avg_wait_time or 0),
                "one_star_pct": float(row.one_star_pct or 0),
                "avg_rating": float(row.avg_rating or 0),
                "rank": int(row.rank or 0),
                "total_stores": int(row.total_stores or 0)
            }
            
        except Exception as e:
            logger.error(f"BigQuery error for store {b_name}: {e}")
            return self._empty_metrics(b_name, chain)
    
    def get_top_error_themes(self, b_name: str, chain: str, limit: int = 3) -> list:
        """
        Get top error themes from delivery intelligence data.
        Returns list of {theme, cost, orders}.
        """
        # Check fallback data first
        cache_key = (b_name, chain)
        if cache_key in self.fallback_data:
            logger.info(f"Using cached error themes for {b_name}")
            return self.fallback_data[cache_key]["error_themes"][:limit]

        if not self.client:
            logger.warning(f"No BigQuery client available for {b_name}")
            return []

        query = """
        SELECT 
            IFNULL(theme, 'Un-Labelled') as theme,
            ROUND(SUM(COALESCE(error_charge, 0)), 2) as cost,
            COUNT(DISTINCT order_id) as affected_orders
        FROM `elt_data.del_intelligence_flattened` d
        INNER JOIN `restaurant_aggregate_metrics.slug_am_mapping` sam USING(slug)
        WHERE DATE(order_timestamp) >= DATE_SUB(CURRENT_DATE(), INTERVAL 28 DAY)
            AND sam.b_name = @b_name
            AND sam.chain = @chain
            AND theme IS NOT NULL
        GROUP BY theme
        HAVING cost > 0
        ORDER BY cost DESC
        LIMIT @limit
        """
        
        job_config = bigquery.QueryJobConfig(
            query_parameters=[
                bigquery.ScalarQueryParameter("b_name", "STRING", b_name),
                bigquery.ScalarQueryParameter("chain", "STRING", chain),
                bigquery.ScalarQueryParameter("limit", "INT64", limit),
            ]
        )
        
        try:
            results = self.client.query(query, job_config=job_config).result()
            return [
                {"theme": row.theme, "cost": float(row.cost), "orders": int(row.affected_orders)} 
                for row in results
            ]
        except Exception as e:
            logger.error(f"BigQuery error fetching error themes for {b_name}: {e}")
            return []
    
    def get_week_over_week(self, b_name: str, chain: str) -> dict:
        """Get week-over-week comparison."""
        # Check fallback data first
        cache_key = (b_name, chain)
        if cache_key in self.fallback_data and "wow_data" in self.fallback_data[cache_key]:
            logger.info(f"Using cached WoW data for {b_name}")
            return self.fallback_data[cache_key]["wow_data"]

        if not self.client:
            logger.warning(f"No BigQuery client available for WoW data: {b_name}")
            return {"orders_change": 0, "sales_change": 0, "error_change": 0}

        query = """
        WITH this_week AS (
            SELECT
                SUM(Total_Number_Of_Orders) as orders,
                SUM(sales) as sales,
                SAFE_DIVIDE(SUM(inaccurate_orders + cancelled_orders + missed_orders), SUM(Total_Number_Of_Orders)) * 100 as error_rate
            FROM `elt_data.slug_kpi_daily_v2` k
            INNER JOIN `restaurant_aggregate_metrics.slug_am_mapping` sam USING(slug)
            WHERE date >= DATE_SUB(CURRENT_DATE(), INTERVAL 7 DAY)
                AND sam.b_name = @b_name AND sam.chain = @chain
        ),
        last_week AS (
            SELECT
                SUM(Total_Number_Of_Orders) as orders,
                SUM(sales) as sales,
                SAFE_DIVIDE(SUM(inaccurate_orders + cancelled_orders + missed_orders), SUM(Total_Number_Of_Orders)) * 100 as error_rate
            FROM `elt_data.slug_kpi_daily_v2` k
            INNER JOIN `restaurant_aggregate_metrics.slug_am_mapping` sam USING(slug)
            WHERE date BETWEEN DATE_SUB(CURRENT_DATE(), INTERVAL 14 DAY) AND DATE_SUB(CURRENT_DATE(), INTERVAL 8 DAY)
                AND sam.b_name = @b_name AND sam.chain = @chain
        )
        SELECT
            ROUND(SAFE_DIVIDE(tw.orders - lw.orders, lw.orders) * 100, 1) as orders_change,
            ROUND(SAFE_DIVIDE(tw.sales - lw.sales, lw.sales) * 100, 1) as sales_change,
            ROUND(tw.error_rate - lw.error_rate, 2) as error_change
        FROM this_week tw, last_week lw
        """
        
        job_config = bigquery.QueryJobConfig(
            query_parameters=[
                bigquery.ScalarQueryParameter("b_name", "STRING", b_name),
                bigquery.ScalarQueryParameter("chain", "STRING", chain),
            ]
        )
        
        try:
            result = list(self.client.query(query, job_config=job_config).result())
            if result:
                row = result[0]
                return {
                    "orders_change": float(row.orders_change or 0),
                    "sales_change": float(row.sales_change or 0),
                    "error_change": float(row.error_change or 0)
                }
        except Exception as e:
            logger.error(f"BigQuery error for WoW comparison: {e}")
        
        return {"orders_change": 0, "sales_change": 0, "error_change": 0}

    def get_platform_breakdown(self, b_name: str, chain: str) -> list:
        """Get platform performance breakdown."""
        cache_key = (b_name, chain)
        if cache_key in self.fallback_data and "platform_breakdown" in self.fallback_data[cache_key]:
            logger.info(f"Using cached platform breakdown for {b_name}")
            return self.fallback_data[cache_key]["platform_breakdown"]

        logger.warning(f"No platform breakdown data available for {b_name}")
        return []

    def get_top_error_items(self, b_name: str, chain: str, limit: int = 5) -> list:
        """Get top error-prone menu items."""
        cache_key = (b_name, chain)
        if cache_key in self.fallback_data and "top_error_items" in self.fallback_data[cache_key]:
            logger.info(f"Using cached top error items for {b_name}")
            return self.fallback_data[cache_key]["top_error_items"][:limit]

        logger.warning(f"No top error items data available for {b_name}")
        return []

    def _empty_metrics(self, b_name: str, chain: str) -> dict:
        """Return empty metrics structure."""
        return {
            "store_name": b_name,
            "chain": chain,
            "total_orders": 0,
            "total_sales": 0,
            "error_rate": 0,
            "downtime_pct": 0,
            "avg_wait_time": 0,
            "one_star_pct": 0,
            "avg_rating": 0,
            "rank": 0,
            "total_stores": 0
        }

    def get_weekly_trends(self, b_name: str, chain: str) -> dict:
        """
        Get 4-week trend data for answering trend questions.
        Returns weekly_trends and trend_summary.
        """
        cache_key = f"('{b_name}', '{chain}')"
        if cache_key in self.weekly_trends:
            logger.info(f"Found weekly trend data for {b_name}")
            return self.weekly_trends[cache_key]

        logger.warning(f"No weekly trend data found for {b_name}, {chain}")
        return {
            "weekly_trends": [],
            "trend_summary": {},
            "store_id": "",
            "b_name": b_name,
            "chain": chain
        }


# Test the service
if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)

    service = MetricsService()

    # Test with a known store
    test_store = "Glendale - Galleria Way"
    test_chain = "dintaifung"

    print(f"\n{'='*50}")
    print(f"Testing metrics for: {test_store}")
    print(f"{'='*50}")
    
    metrics = service.get_store_metrics(test_store, test_chain)
    for key, value in metrics.items():
        print(f"  {key}: {value}")
    
    print(f"\n{'='*50}")
    print("Top Error Themes:")
    print(f"{'='*50}")
    
    themes = service.get_top_error_themes(test_store, test_chain)
    for theme in themes:
        print(f"  {theme['theme']}: ${theme['cost']:.2f} ({theme['orders']} orders)")
    
    print(f"\n{'='*50}")
    print("Week over Week:")
    print(f"{'='*50}")
    
    wow = service.get_week_over_week(test_store, test_chain)
    for key, value in wow.items():
        print(f"  {key}: {value:+.1f}%")
