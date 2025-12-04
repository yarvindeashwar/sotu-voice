"""
Metrics Service - Fetches restaurant performance data using MCP BigQuery
"""
import logging
import requests
import json

logger = logging.getLogger(__name__)


class MetricsMCPService:
    """Uses Claude Code's MCP BigQuery connection instead of google-cloud-bigquery"""

    def __init__(self, mcp_endpoint="http://localhost:3000/mcp/bigquery/query"):
        self.mcp_endpoint = mcp_endpoint
        logger.info(f"Initializing MCP BigQuery client with endpoint: {mcp_endpoint}")

    def _query(self, sql: str) -> list:
        """Execute SQL via MCP endpoint"""
        try:
            response = requests.post(
                self.mcp_endpoint,
                json={"sql": sql},
                headers={"Content-Type": "application/json"}
            )
            response.raise_for_status()
            return response.json()
        except Exception as e:
            logger.error(f"MCP Query error: {e}")
            return []

    def get_store_metrics(self, b_name: str, chain: str) -> dict:
        """
        Get comprehensive metrics for a store over the last 28 days.
        Returns KPIs plus rank within the chain.
        """
        # Escape single quotes in parameters
        b_name_escaped = b_name.replace("'", "\\'")
        chain_escaped = chain.replace("'", "\\'")

        query = f"""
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
                AND sam.b_name = '{b_name_escaped}'
                AND sam.chain = '{chain_escaped}'
        ),

        chain_rankings AS (
            SELECT
                b_name,
                DENSE_RANK() OVER (ORDER BY SUM(sales) DESC) as rank,
                COUNT(*) OVER () as total_stores
            FROM `elt_data.slug_kpi_daily_v2` k
            INNER JOIN `restaurant_aggregate_metrics.slug_am_mapping` sam USING(slug)
            WHERE date >= DATE_SUB(CURRENT_DATE(), INTERVAL 28 DAY)
                AND sam.chain = '{chain_escaped}'
            GROUP BY b_name
        )

        SELECT
            sm.*,
            COALESCE(cr.rank, 0) as rank,
            COALESCE(cr.total_stores, 0) as total_stores
        FROM store_metrics sm
        LEFT JOIN chain_rankings cr ON cr.b_name = '{b_name_escaped}'
        """

        try:
            result = self._query(query)

            if not result or result[0].get('total_orders', 0) == 0:
                logger.warning(f"No data found for store: {b_name}, chain: {chain}")
                return self._empty_metrics(b_name, chain)

            row = result[0]
            return {
                "store_name": b_name,
                "chain": chain,
                "total_orders": int(row.get('total_orders', 0) or 0),
                "total_sales": float(row.get('total_sales', 0) or 0),
                "error_rate": float(row.get('error_rate', 0) or 0),
                "downtime_pct": float(row.get('downtime_pct', 0) or 0),
                "avg_wait_time": float(row.get('avg_wait_time', 0) or 0),
                "one_star_pct": float(row.get('one_star_pct', 0) or 0),
                "avg_rating": float(row.get('avg_rating', 0) or 0),
                "rank": int(row.get('rank', 0) or 0),
                "total_stores": int(row.get('total_stores', 0) or 0)
            }

        except Exception as e:
            logger.error(f"Query error for store {b_name}: {e}")
            return self._empty_metrics(b_name, chain)

    def get_top_error_themes(self, b_name: str, chain: str, limit: int = 3) -> list:
        """
        Get top error themes from delivery intelligence data.
        Returns list of {theme, cost, orders}.
        """
        b_name_escaped = b_name.replace("'", "\\'")
        chain_escaped = chain.replace("'", "\\'")

        query = f"""
        SELECT
            IFNULL(theme, 'Un-Labelled') as theme,
            ROUND(SUM(COALESCE(error_charge, 0)), 2) as cost,
            COUNT(DISTINCT order_id) as affected_orders
        FROM `elt_data.del_intelligence_flattened` d
        INNER JOIN `restaurant_aggregate_metrics.slug_am_mapping` sam USING(slug)
        WHERE DATE(order_timestamp) >= DATE_SUB(CURRENT_DATE(), INTERVAL 28 DAY)
            AND sam.b_name = '{b_name_escaped}'
            AND sam.chain = '{chain_escaped}'
            AND theme IS NOT NULL
        GROUP BY theme
        HAVING cost > 0
        ORDER BY cost DESC
        LIMIT {limit}
        """

        try:
            results = self._query(query)
            return [
                {"theme": row['theme'], "cost": float(row['cost']), "orders": int(row['affected_orders'])}
                for row in results
            ]
        except Exception as e:
            logger.error(f"Query error fetching error themes for {b_name}: {e}")
            return []

    def get_week_over_week(self, b_name: str, chain: str) -> dict:
        """Get week-over-week comparison."""
        b_name_escaped = b_name.replace("'", "\\'")
        chain_escaped = chain.replace("'", "\\'")

        query = f"""
        WITH this_week AS (
            SELECT
                SUM(Total_Number_Of_Orders) as orders,
                SUM(sales) as sales,
                SAFE_DIVIDE(SUM(inaccurate_orders + cancelled_orders + missed_orders), SUM(Total_Number_Of_Orders)) * 100 as error_rate
            FROM `elt_data.slug_kpi_daily_v2` k
            INNER JOIN `restaurant_aggregate_metrics.slug_am_mapping` sam USING(slug)
            WHERE date >= DATE_SUB(CURRENT_DATE(), INTERVAL 7 DAY)
                AND sam.b_name = '{b_name_escaped}' AND sam.chain = '{chain_escaped}'
        ),
        last_week AS (
            SELECT
                SUM(Total_Number_Of_Orders) as orders,
                SUM(sales) as sales,
                SAFE_DIVIDE(SUM(inaccurate_orders + cancelled_orders + missed_orders), SUM(Total_Number_Of_Orders)) * 100 as error_rate
            FROM `elt_data.slug_kpi_daily_v2` k
            INNER JOIN `restaurant_aggregate_metrics.slug_am_mapping` sam USING(slug)
            WHERE date BETWEEN DATE_SUB(CURRENT_DATE(), INTERVAL 14 DAY) AND DATE_SUB(CURRENT_DATE(), INTERVAL 8 DAY)
                AND sam.b_name = '{b_name_escaped}' AND sam.chain = '{chain_escaped}'
        )
        SELECT
            ROUND(SAFE_DIVIDE(tw.orders - lw.orders, lw.orders) * 100, 1) as orders_change,
            ROUND(SAFE_DIVIDE(tw.sales - lw.sales, lw.sales) * 100, 1) as sales_change,
            ROUND(tw.error_rate - lw.error_rate, 2) as error_change
        FROM this_week tw, last_week lw
        """

        try:
            result = self._query(query)
            if result:
                row = result[0]
                return {
                    "orders_change": float(row.get('orders_change', 0) or 0),
                    "sales_change": float(row.get('sales_change', 0) or 0),
                    "error_change": float(row.get('error_change', 0) or 0)
                }
        except Exception as e:
            logger.error(f"Query error for WoW comparison: {e}")

        return {"orders_change": 0, "sales_change": 0, "error_change": 0}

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


# Test the service
if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)

    service = MetricsMCPService()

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
