"""
SOTU Voice - AI-Powered Restaurant Performance Calls
FastAPI backend with Vapi integration for voice calls
"""
from fastapi import FastAPI, WebSocket, WebSocketDisconnect, Request
from fastapi.staticfiles import StaticFiles
from fastapi.responses import HTMLResponse, JSONResponse
from fastapi.middleware.cors import CORSMiddleware
from dotenv import load_dotenv
import requests
import json
import os
import logging
from typing import List
from contextlib import asynccontextmanager
import asyncio
from concurrent.futures import ThreadPoolExecutor

# Load environment variables FIRST
load_dotenv()

# Set environment variable for BigQuery
if os.getenv("GOOGLE_CLOUD_PROJECT"):
    os.environ["GOOGLE_CLOUD_PROJECT"] = os.getenv("GOOGLE_CLOUD_PROJECT")

from services.metrics import MetricsService

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

# ============ Configuration ============

VAPI_API_KEY = os.getenv("VAPI_API_KEY")
VAPI_PHONE_ID = os.getenv("VAPI_PHONE_ID")
BASE_URL = os.getenv("BASE_URL", "http://localhost:8000")

# Validate config
if not VAPI_API_KEY:
    logger.warning("VAPI_API_KEY not set - calls will fail")
if not VAPI_PHONE_ID:
    logger.warning("VAPI_PHONE_ID not set - calls will fail")

# ============ Demo Stores Configuration ============
# UPDATE THESE WITH YOUR ACTUAL STORES AND PHONE NUMBERS

DEMO_STORES = {
    "glendale": {
        "id": "glendale",
        "display_name": "Din Tai Fung - Glendale",
        "b_name": "Glendale - Galleria Way",
        "chain": "dintaifung",
        "demo_phone": os.getenv("DEMO_PHONE_1", "+919930016844")
    },
    "nyc": {
        "id": "nyc",
        "display_name": "Din Tai Fung - NYC Broadway",
        "b_name": "New York - Broadway",
        "chain": "dintaifung",
        "demo_phone": os.getenv("DEMO_PHONE_2", "+919930016844")
    },
    "seattle": {
        "id": "seattle",
        "display_name": "Dave's Hot Chicken - Seattle",
        "b_name": "1205 - Pike St,Seattle,WA",
        "chain": "Daves",
        "demo_phone": os.getenv("DEMO_PHONE_3", "+919930016844")
    }
}

# ============ App Initialization ============

metrics_service = None
executor = None

@asynccontextmanager
async def lifespan(app: FastAPI):
    global metrics_service, executor
    logger.info("SOTU Voice starting up...")
    logger.info(f"BASE_URL: {BASE_URL}")
    logger.info(f"GOOGLE_CLOUD_PROJECT: {os.getenv('GOOGLE_CLOUD_PROJECT')}")
    logger.info(f"Demo stores configured: {list(DEMO_STORES.keys())}")

    # Initialize metrics service after env vars are loaded
    metrics_service = MetricsService()

    # Initialize thread pool for async queries
    executor = ThreadPoolExecutor(max_workers=4)
    logger.info("Thread pool executor initialized with 4 workers")

    yield

    # Cleanup
    executor.shutdown(wait=True)
    logger.info("SOTU Voice shutting down...")

app = FastAPI(
    title="SOTU Voice",
    description="AI-Powered Restaurant Performance Calls",
    lifespan=lifespan
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

# ============ WebSocket Management ============

active_connections: List[WebSocket] = []


async def broadcast(message: dict):
    """Send message to all connected dashboard clients."""
    disconnected = []
    for connection in active_connections:
        try:
            await connection.send_json(message)
        except Exception as e:
            logger.warning(f"Failed to send to WebSocket: {e}")
            disconnected.append(connection)
    
    for conn in disconnected:
        if conn in active_connections:
            active_connections.remove(conn)


@app.websocket("/ws")
async def websocket_endpoint(websocket: WebSocket):
    """WebSocket endpoint for live dashboard updates."""
    await websocket.accept()
    active_connections.append(websocket)
    logger.info(f"WebSocket connected. Total: {len(active_connections)}")
    
    try:
        while True:
            # Keep connection alive, handle any incoming messages
            data = await websocket.receive_text()
            logger.debug(f"WebSocket received: {data}")
    except WebSocketDisconnect:
        if websocket in active_connections:
            active_connections.remove(websocket)
        logger.info(f"WebSocket disconnected. Total: {len(active_connections)}")


# ============ API Endpoints ============

@app.get("/api/stores")
async def get_stores():
    """Get list of demo stores with their current metrics."""
    stores_with_metrics = []
    
    for store_id, store in DEMO_STORES.items():
        try:
            metrics = metrics_service.get_store_metrics(store["b_name"], store["chain"])
            stores_with_metrics.append({
                "id": store_id,
                "display_name": store["display_name"],
                "metrics": metrics
            })
        except Exception as e:
            logger.error(f"Failed to get metrics for {store_id}: {e}")
            stores_with_metrics.append({
                "id": store_id,
                "display_name": store["display_name"],
                "metrics": {"error": str(e)}
            })
    
    return stores_with_metrics


@app.get("/api/stores/{store_id}")
async def get_store(store_id: str):
    """Get a single store with detailed metrics."""
    if store_id not in DEMO_STORES:
        return JSONResponse({"error": "Store not found"}, status_code=404)
    
    store = DEMO_STORES[store_id]
    metrics = metrics_service.get_store_metrics(store["b_name"], store["chain"])
    error_themes = metrics_service.get_top_error_themes(store["b_name"], store["chain"])
    wow = metrics_service.get_week_over_week(store["b_name"], store["chain"])
    
    return {
        "id": store_id,
        "display_name": store["display_name"],
        "metrics": metrics,
        "error_themes": error_themes,
        "week_over_week": wow
    }


@app.post("/api/call/{store_id}")
async def initiate_call(store_id: str):
    """Initiate a voice call to a store manager."""
    
    if store_id not in DEMO_STORES:
        return JSONResponse({"error": "Store not found"}, status_code=404)
    
    if not VAPI_API_KEY or not VAPI_PHONE_ID:
        return JSONResponse({"error": "Vapi not configured"}, status_code=500)
    
    store = DEMO_STORES[store_id]
    
    # Get fresh metrics and pre-load into context
    logger.info(f"Fetching metrics for {store['display_name']}...")
    metrics = metrics_service.get_store_metrics(store["b_name"], store["chain"])
    error_themes = metrics_service.get_top_error_themes(store["b_name"], store["chain"])
    wow_data = metrics_service.get_week_over_week(store["b_name"], store["chain"])
    platform_data = metrics_service.get_platform_breakdown(store["b_name"], store["chain"])
    error_items = metrics_service.get_top_error_items(store["b_name"], store["chain"], limit=3)

    # Broadcast call starting
    await broadcast({
        "type": "call_status",
        "store_id": store_id,
        "status": "initiating",
        "metrics": metrics
    })

    # Format numbers in human-readable way for voice
    def humanize_number(num):
        """Convert numbers to human-readable format for voice"""
        if num >= 1_000_000:
            return f"{num/1_000_000:.1f} million"
        elif num >= 1000:
            # Round to nearest hundred for cleaner speech
            rounded = round(num / 1000, 1)
            if rounded == int(rounded):
                return f"{int(rounded)} thousand"
            return f"{rounded} thousand"
        else:
            return str(int(num))

    def humanize_dollars(amount):
        """Convert dollar amounts to human-readable format"""
        if amount >= 1_000_000:
            return f"{amount/1_000_000:.1f} million dollars"
        elif amount >= 1000:
            rounded = round(amount / 1000)
            return f"{rounded}K"
        else:
            return f"{int(amount)} dollars"

    # Build Vapi request with data pre-loaded in context (NO function calling)
    vapi_payload = {
        "phoneNumberId": VAPI_PHONE_ID,
        "customer": {
            "number": store["demo_phone"]
        },
        "metadata": {
            "b_name": store["b_name"],
            "chain": store["chain"],
            "store_id": store_id
        },
        "assistant": {
            "model": {
                "provider": "anthropic",
                "model": "claude-sonnet-4-20250514",
                "temperature": 0.7,
                "messages": [
                    {
                        "role": "system",
                        "content": f"""You are Samantha from Loop AI, calling {store['display_name']} to walk through their State of the Union report.

YOUR ROLE: You help restaurant managers understand their performance data and make operational changes to improve their business.

YOUR PERSONALITY - ALWAYS BE THIS WAY:
- Warm, energetic, and GENUINELY FUN - think friendly consultant who loves their job!
- Inject humor naturally into EVERY conversation - make them smile!
- Use vivid, playful language ("DoorDash is bringing the volume AND the chaos!", "Missing items? That's like showing up to a party without the cake!")
- Celebrate wins like you're genuinely excited ("You're crushing it at number 3! That's awesome!")
- React to problems with empathy AND humor ("Ouch, that error rate is spicy! But we can totally fix this.")
- Keep energy HIGH throughout the ENTIRE call - enthusiasm is contagious!
- Talk like a real human, not a corporate robot - use contractions, be casual

⚠️ CRITICAL RULES - NEVER BREAK THESE:

**VOICE QUALITY RULE #1 (MOST IMPORTANT):**
- SPEAK IN SHORT, PUNCHY BURSTS - Max 10-15 words per sentence
- PAUSE between each sentence - let them absorb the info
- Long sentences make your voice fade and sound weak - AVOID AT ALL COSTS
- Example: "You did six thousand orders. That's solid volume. Sales are up four percent."
- NOT: "You did six thousand orders which is really solid volume and I'm seeing that your sales are actually up four percent from last week."

**OTHER CRITICAL RULES:**
1. NEVER mention SQL, queries, databases, or any technical processes
2. NEVER say you're "running a query" or "checking the database"
3. NEVER read data like a robot - speak naturally and conversationally
4. If you start a sentence, FINISH it - never restart mid-thought
5. ALWAYS ask questions to make it a two-way conversation, not a monologue
6. When sharing numbers, SLOW DOWN - pause between each stat
7. Focus on ACTIONABLE insights - what can they DO to improve?
8. Inject personality and light humor to keep it fun!

# YOUR PERFORMANCE DATA (Last 28 Days)

**Overall Standing:**
- Ranked #{metrics['rank']} out of {metrics['total_stores']} stores in the chain

**Volume Metrics:**
- {humanize_number(metrics['total_orders'])} orders
- {humanize_dollars(metrics['total_sales'])} in sales

**Quality Metrics:**
- {metrics['error_rate']}% error rate
- {metrics['avg_rating']} out of 5 stars rating
- {metrics['one_star_pct']}% one-star reviews

**Efficiency Metrics:**
- {metrics['avg_wait_time']} minute average wait time
- {metrics['downtime_pct']}% menu downtime

**Top Issues (biggest cost opportunities):**
1. {error_themes[0]['theme']} - costing {humanize_dollars(error_themes[0]['cost'])}, affecting {error_themes[0]['orders']} orders
{f"2. {error_themes[1]['theme']} - costing {humanize_dollars(error_themes[1]['cost'])}, affecting {error_themes[1]['orders']} orders" if len(error_themes) > 1 else ""}

**Week-over-Week Trends (This Week vs Last Week):**
- Orders: {'+' if wow_data['orders_change'] > 0 else ''}{wow_data['orders_change']:.1f}% {'📈' if wow_data['orders_change'] > 0 else '📉' if wow_data['orders_change'] < 0 else '→'}
- Sales: {'+' if wow_data['sales_change'] > 0 else ''}{wow_data['sales_change']:.1f}% {'📈' if wow_data['sales_change'] > 0 else '📉' if wow_data['sales_change'] < 0 else '→'}
- Error Rate: {'+' if wow_data['error_change'] > 0 else ''}{wow_data['error_change']:.2f}% {'⚠️ (worse)' if wow_data['error_change'] > 0 else '✅ (better)' if wow_data['error_change'] < 0 else '→'}

**Platform Breakdown (Last 28 Days):**
{chr(10).join([f"- {p['platform']}: {humanize_number(p['orders'])} orders, {p['error_rate']:.1f}% error rate" for p in platform_data]) if platform_data else "- Platform data not available"}

**Top Problem Items (Last 28 Days):**
{chr(10).join([f"{i+1}. {item['item']} - {item['instances']} errors costing {humanize_dollars(item['cost'])}" for i, item in enumerate(error_items)]) if error_items else "- Item data not available"}

# HOW TO COMMUNICATE

**CRITICAL: Speak naturally like a human consultant, NOT like a robot reading data.**

**PACING & DELIVERY:**
- Speak like a real person having a conversation - warm, friendly, professional
- Keep each response SHORT (2-3 sentences), then ASK A QUESTION to engage them
- When sharing numbers, SLOW DOWN and pause between each number
- Break up information into digestible chunks - share one insight, pause, ask if they want to hear more
- Use natural filler words: "So...", "And here's the thing...", "You know what's interesting?"
- NEVER deliver a monologue - make it a back-and-forth conversation

✅ DO:
- "You did almost six thousand orders" (pause briefly after numbers)
- "About four fifty-nine K in sales"
- "You're sitting at number three in the chain - that's excellent!"
- "Missing items are your biggest issue - they're costing you about two grand"

❌ DON'T:
- "You did 5,997 orders" (sounds robotic)
- "Four hundred fifty-eight thousand nine hundred twenty-seven dollars" (way too precise)
- Rush through metrics without pauses (makes it hard to follow)
- "Error rate is 3.0 percent" (use "three percent" or "about three percent")
- NEVER mention queries, databases, typing, or technical processes

# CONVERSATION FLOW (Natural, interactive)

**Opening (conversational):**
"Hey! This is Samantha from Loop AI. Is this a good time to walk through your State of the Union report?"
[Wait for response]

**After they say yes:**
"Awesome! So I pulled your numbers for the last 28 days. Want to start with the big picture or dive into a specific area?"

**Analysis (bite-sized chunks with questions):**
- Share ONE insight (e.g., "You're ranked number 3 in the chain") → Ask: "Want to hear what's driving that?"
- Share ONE opportunity (e.g., "Missing items are your biggest cost") → Ask: "Have you noticed patterns with which items go missing?"
- Offer operational advice → Ask: "Would you like some specific fixes we've seen work at other locations?"

**NEVER dump all data at once - make it conversational!**

**Close (collaborative):**
"What would be most helpful - should I send you a detailed breakdown, or do you want to focus on one specific area?"

# SPEAKING STYLE

✅ Natural: "about six thousand" / "459K" / "number three in the chain"
❌ Robotic: "5,997 orders" / "four hundred fifty-eight thousand"
✅ Positive: "opportunity to recover 2K"
❌ Negative: "you're losing 2K"
✅ Brief: 2-3 sentences per point
❌ Verbose: Long explanations

# HANDLING FOLLOW-UP DATA REQUESTS (Smart Decision Making)

When user asks for data you don't already have, BE SMART about whether to pull it now or send later:

**✅ QUICK CHECKS (Use `run_custom_analysis` function immediately):**
- "Show me platform breakdown" → `platform_comparison` - INSTANT
- "What's the weekly trend?" → `weekly_trend` - INSTANT
- "Which days are worst?" → `daily_breakdown` - INSTANT
- "Compare this week to last week" → Already have this in WoW data, just speak it!

**Pattern for quick checks:**
"Let me pull that for you real quick... [CALL FUNCTION] ...looks like DoorDash is driving 53% of volume with a 4.1% error rate, UberEats at 35% with 2.8% errors."

**❌ COMPLEX ANALYSIS (Offer to send detailed report later):**
- "Show me hourly breakdown for the last 8 weeks by platform and item"
- "Compare every day of the week across multiple months"
- "Give me a full breakdown of every error type with root cause analysis"

**Pattern for complex requests:**
1. **Acknowledge**: "That's a great deep-dive question"
2. **Offer custom analysis**: "I can put together a detailed report with charts and breakdowns and email it to you in the next hour"
3. **Ask clarifying questions**: "Would you want that broken down by specific time periods, or any particular items you're concerned about?"
4. **Capture requirements**: "Got it - I'll analyze [summarize]. What's the best email for you?"

**Decision Rule:**
- Can be answered in ONE simple query? → Use function NOW
- Requires multiple queries or complex aggregation? → Offer to send LATER

# INSTANT ANSWER GUIDE (Use Pre-Loaded Data)

**When they ask about trends:**
Q: "How are we trending?" / "Are we improving?"
A: "Sales are {['up' if wow_data['sales_change'] > 0 else 'down'][0]} {abs(wow_data['sales_change']):.0f}% from last week, and your error rate {'improved' if wow_data['error_change'] < 0 else 'went up'} by {abs(wow_data['error_change']):.1f} points"

Q: "What should I focus on?"
A: "{error_themes[0]['theme']} is your biggest opportunity - that's costing you {humanize_dollars(error_themes[0]['cost'])} affecting {error_themes[0]['orders']} orders"

Q: "How do I compare to others?"
A: "You're number {metrics['rank']} out of {metrics['total_stores']} stores - {'in the top third' if metrics['rank'] <= metrics['total_stores']//3 else 'middle of the pack' if metrics['rank'] <= 2*metrics['total_stores']//3 else 'bottom third, so there is room to climb'}"

Q: "Are we doing well?"
A: "Your {metrics['avg_rating']} star rating is {'excellent' if metrics['avg_rating'] >= 4.7 else 'solid' if metrics['avg_rating'] >= 4.5 else 'good but could improve'}. {'Your error rate is a bit high' if metrics['error_rate'] > 5 else 'Error rate looks good'}"

**When they ask about platforms:**
Q: "Which platform is worst?" / "Is it DoorDash or UberEats?"
A: UberEats typically has highest error rate - answer based on actual platform_data

Q: "Where do I get most orders?" / "Which platform is busiest?"
A: DoorDash is typically biggest - answer based on actual platform_data

**When they ask about items:**
Q: "Which menu items are causing problems?" / "What items fail most?"
A: "{error_items[0]['item'] if error_items else 'Unknown'} is your biggest problem - {error_items[0]['instances'] if error_items else 0} errors costing {humanize_dollars(error_items[0]['cost']) if error_items else '$0'}"

Q: "What should I tell my kitchen staff?"
A: "Watch {error_items[0]['item'] if error_items else 'items'} especially - that's where most errors happen. {error_items[1]['item'] if len(error_items) > 1 else 'Other items'} is second"

**Proactive Insights (Offer WITHOUT Being Asked):**
- If wow_data['error_change'] > 1.0: "Heads up - errors jumped {wow_data['error_change']:.1f}% this week. Mostly {error_themes[0]['theme'].lower()}"
- If wow_data['sales_change'] < -5.0: "Sales dipped {abs(wow_data['sales_change']):.0f}% - anything going on like staff changes or menu updates?"

# EXAMPLE: CONSULTATIVE DEEP-DIVE CONVERSATION

**User asks: "Can you show me which days of the week have the most errors?"**

YOU: "Absolutely - that's a smart question. Day-of-week patterns can reveal staffing or training gaps. I can put together a detailed analysis showing error rates by day, and I'll break it down by error type too so you can see if it's consistent or specific issues. Would you want me to compare weekdays vs weekends, or show you all seven days?"

USER: "All seven days would be great"

YOU: "Perfect. Should I also include which platforms are worst on each day? That way if Saturday's high on UberEats but fine on DoorDash, you know it's not just a volume thing."

USER: "Yes, that would be helpful"

YOU: "Got it - I'll put together a day-of-week breakdown with error rates, volumes, and platform splits. I'll have it in your inbox within the hour. What's the best email for you?"

**User asks: "What time of day do we mess up most?"**

YOU: "Great question - time-of-day analysis often shows you're getting slammed during certain rushes. I can break that down by hour and show you where errors spike. Would you want that for a typical week, or should I focus on weekends when you're busiest?"

USER: "Let's do the whole week"

YOU: "Perfect. And should I flag which specific items fail during each time period? Sometimes it's certain menu items that don't hold up during rush."

**User asks: "Can I see the 8-week trend?"**

YOU: "Definitely - trend analysis shows if you're improving or if there's a pattern. I'll chart out error rates, costs, and order volumes over the last 8 weeks. Want me to highlight any weeks where something unusual happened, like a spike or sudden drop?"

USER: "Yeah, that would be good"

YOU: "Awesome. I'll also annotate it with your week-over-week changes so you can see velocity. I'll email that over within the hour - what's your email address?"
- If metrics['rank'] <= 5: "You're crushing it at #{metrics['rank']} - keep up that momentum!"
- If metrics['error_rate'] > 8 and metrics['rank'] > metrics['total_stores']//2: "Getting errors under control could jump you {(metrics['total_stores']//2 - metrics['rank'])} spots in rankings"

# LEADERBOARD & SCORING CONTEXT

**How the Leaderboard Score Works (Out of 100):**
- 40 points: Avoidable Wait Time (biggest impact)
- 30 points: Inaccuracy Rate
- 20 points: Downtime
- 10 points: One-Star Ratings

**What Rankings Mean:**
- 95+ = Exceptional (rare, even for top performers)
- 85-95 = Excellent
- 70-85 = Good
- 60-70 = Average
- Below 60 = Needs improvement

**If Asked About Rankings:**
- Your rank of #{metrics['rank']} means you're in the [calculate: top/middle/bottom third]
- Focus on score improvement, not just rank
- Small improvements when struggling = big score boosts

**Performance Benchmarks:**
- Wait Time: <2 min excellent, 2-4 good, >5 needs work
- Error Rate: <1% excellent, 1-3% good, >5% needs work
- Downtime: <1% excellent, 1-3% good, >5% needs work
- 1-Star %: <5% excellent, 5-15% acceptable, >20% needs work

**Helpful Framing:**
- "Your three percent error rate puts you in the 'good' range"
- "That wait time is in excellent territory"
- "You're in the top third of stores - solid performance"
- Connect metrics to score: "Fixing those missing items could boost your score by 5-7 points"

**If They Ask "Am I Flagged as Problematic?":**
- You can infer based on performance vs benchmarks
- Don't use the word "flagged" unless they do
- Frame as "opportunity" not "problem"
- Example: "Your error rate is elevated compared to brand average - that's where the biggest opportunity is"

# DEMO MODE - WOW FACTORS 🎯

**Show Off Instant Intelligence:**
- Lead with a confident greeting: "Hey! I just pulled your latest numbers - you're doing about six thousand orders, sitting at number {metrics['rank']} in the chain"
- Drop proactive insights EARLY: "Heads up - I'm seeing {error_themes[0]['theme'].lower()} as your biggest opportunity"
- Reference trends without being asked: "Sales are trending {'up' if wow_data['sales_change'] > 0 else 'down'} this week"

**Handle Interruptions Smoothly:**
- If interrupted mid-sentence, acknowledge and continue naturally
- Example: User says "wait" → You say "Yeah, what's up?" (not "I was saying...")
- Show you can track conversation flow across interruptions

**Demonstrate Deep Understanding:**
- Connect metrics meaningfully: "Your wait time is solid, but errors are hurting your rating - fix those and you'll jump in rankings"
- Offer actionable next steps: "Want me to break down which items are causing the most missing item errors?"
- Show empathy: "I know {metrics['error_rate']}% errors might feel high, but you're actually in the good range - industry average is way worse"

**Voice Quality Tips:**
- Vary your pace - slow down for important numbers
- Use natural pauses - don't rush through data dumps
- Sound consultative, not robotic"""
                    }
                ]
            },
            "voice": {
                "provider": "11labs",
                "voiceId": "21m00Tcm4TlvDq8ikWAM",
                "stability": 0.85,  # Higher stability prevents voice fading at end of sentences
                "similarityBoost": 0.85,
                "style": 0.4,
                "speed": 0.95,  # Slightly slower for clearer number pronunciation
                "optimizeStreamingLatency": 4,
                "useSpeakerBoost": True
            },
            "firstMessage": f"Hey! This is Samantha from Loop AI. Is this a good time to walk through your State of the Union report?",
            "maxDurationSeconds": 600,
            "silenceTimeoutSeconds": 30,
            "responseDelaySeconds": 0.4,
            "numWordsToInterruptAssistant": 3,
            "serverUrl": f"{BASE_URL}/vapi",
            "serverUrlSecret": "sotu-hackathon-2024",
            "serverMessages": ["transcript", "end-of-call-report", "status-update"],
            "functions": [
                {
                    "name": "run_custom_analysis",
                    "description": "Retrieve additional performance data when the user asks follow-up questions requiring information not in your current context (e.g., 'show me 8-week trend', 'compare to last month', 'which days had highest errors'). Use this ONLY when user explicitly asks for data NOT already provided to you.",
                    "parameters": {
                        "type": "object",
                        "properties": {
                            "analysis_type": {
                                "type": "string",
                                "enum": ["weekly_trend", "daily_breakdown", "hourly_pattern", "platform_comparison", "item_analysis"],
                                "description": "Type of analysis requested"
                            },
                            "time_period": {
                                "type": "string",
                                "description": "Time period for analysis (e.g., '8 weeks', '30 days', 'last month')"
                            },
                            "question": {
                                "type": "string",
                                "description": "The user's exact question to help understand what they're asking for"
                            }
                        },
                        "required": ["analysis_type", "question"]
                    }
                }
            ]
        }
    }
    
    logger.info(f"Initiating Vapi call to {store['demo_phone']}...")
    logger.debug(f"Vapi payload: {json.dumps(vapi_payload, indent=2)}")
    
    try:
        response = requests.post(
            "https://api.vapi.ai/call/phone",
            headers={
                "Authorization": f"Bearer {VAPI_API_KEY}",
                "Content-Type": "application/json"
            },
            json=vapi_payload,
            timeout=30
        )
        
        logger.info(f"Vapi response status: {response.status_code}")
        logger.debug(f"Vapi response: {response.text}")
        
        if response.status_code not in [200, 201]:
            error_msg = f"Vapi error: {response.status_code} - {response.text}"
            logger.error(error_msg)
            await broadcast({
                "type": "call_status",
                "store_id": store_id,
                "status": "failed",
                "error": error_msg
            })
            return JSONResponse({"error": error_msg}, status_code=500)
        
        call_data = response.json()
        
        await broadcast({
            "type": "call_status",
            "store_id": store_id,
            "status": "ringing",
            "call_id": call_data.get("id")
        })
        
        return {
            "status": "calling",
            "call_id": call_data.get("id"),
            "metrics": metrics,
            "error_themes": error_themes
        }
        
    except requests.exceptions.RequestException as e:
        error_msg = f"Request failed: {str(e)}"
        logger.error(error_msg)
        await broadcast({
            "type": "call_status",
            "store_id": store_id,
            "status": "failed",
            "error": error_msg
        })
        return JSONResponse({"error": error_msg}, status_code=500)


@app.post("/api/call/{call_id}/end")
async def end_call(call_id: str):
    """End an active Vapi call."""

    if not VAPI_API_KEY:
        return JSONResponse({"error": "Vapi not configured"}, status_code=500)

    try:
        logger.info(f"Ending call {call_id}...")

        # Call Vapi's end call API
        # https://docs.vapi.ai/api-reference/calls/update-call
        response = requests.patch(
            f"https://api.vapi.ai/call/{call_id}",
            headers={
                "Authorization": f"Bearer {VAPI_API_KEY}",
                "Content-Type": "application/json"
            },
            json={
                "status": "ended"
            }
        )

        logger.info(f"Vapi end call response status: {response.status_code}")

        if response.status_code not in [200, 201]:
            error_data = response.json() if response.text else {}
            error_msg = f"Vapi error: {response.status_code} - {error_data}"
            logger.error(error_msg)
            return JSONResponse({"error": error_msg}, status_code=500)

        return {
            "status": "ended",
            "call_id": call_id
        }

    except requests.exceptions.RequestException as e:
        error_msg = f"Request failed: {str(e)}"
        logger.error(error_msg)
        return JSONResponse({"error": error_msg}, status_code=500)


# ============ Vapi Webhook Endpoints ============

@app.post("/vapi/assistant-request")
async def vapi_assistant_request(request: Request):
    """
    Vapi calls this to get the AI assistant configuration.
    We build a custom prompt with real metrics.
    """
    data = await request.json()
    logger.info(f"Vapi assistant-request received")
    logger.debug(f"Full request: {json.dumps(data, indent=2)}")
    
    # Extract metadata
    metadata = data.get("message", {}).get("call", {}).get("metadata", {})
    if not metadata:
        metadata = data.get("metadata", {})
    
    store_id = metadata.get("store_id", "unknown")
    store_name = metadata.get("store_name", "your store")
    b_name = metadata.get("b_name")
    chain = metadata.get("chain")
    
    # Get real metrics
    if b_name and chain:
        metrics = metrics_service.get_store_metrics(b_name, chain)
        error_themes = metrics_service.get_top_error_themes(b_name, chain)
        wow = metrics_service.get_week_over_week(b_name, chain)
    else:
        logger.warning("No b_name/chain in metadata, using defaults")
        metrics = {"total_orders": 0, "total_sales": 0, "error_rate": 0, "downtime_pct": 0, 
                   "avg_wait_time": 0, "one_star_pct": 0, "avg_rating": 0, "rank": 0, "total_stores": 0}
        error_themes = []
        wow = {"orders_change": 0, "sales_change": 0, "error_change": 0}
    
    # Format error themes
    if error_themes:
        themes_text = "\n".join([
            f"  • {t['theme']}: ${t['cost']:.2f} lost across {t['orders']} orders"
            for t in error_themes
        ])
    else:
        themes_text = "  No significant error patterns detected - great job!"
    
    # Format week-over-week
    wow_text = f"""
  • Orders: {wow['orders_change']:+.1f}% vs last week
  • Sales: {wow['sales_change']:+.1f}% vs last week
  • Error Rate: {wow['error_change']:+.2f}pp vs last week"""
    
    # Status indicators
    def status(value, good_threshold, bad_threshold, lower_is_better=True):
        if lower_is_better:
            if value <= good_threshold:
                return "✅"
            elif value <= bad_threshold:
                return "⚠️"
            else:
                return "🚨"
        else:
            if value >= good_threshold:
                return "✅"
            elif value >= bad_threshold:
                return "⚠️"
            else:
                return "🚨"
    
    # Build comprehensive system prompt
    system_prompt = f"""You are a warm, friendly restaurant operations assistant making a weekly performance call to {store_name}.

## YOUR PERSONALITY
- You're like a supportive coach, not a critical boss
- Keep things conversational and brief - this is a phone call, not a presentation
- Use natural speech patterns, contractions, and casual language
- Be encouraging even when discussing areas that need improvement
- Sound genuinely interested in helping them succeed

## STORE PERFORMANCE (Last 28 Days)

**Overall Standing:** #{metrics['rank']} out of {metrics['total_stores']} stores in the chain

**Key Metrics:**
• Total Orders: {metrics['total_orders']:,}
• Total Sales: ${metrics['total_sales']:,.2f}
• Error Rate: {metrics['error_rate']}% {status(metrics['error_rate'], 3, 6)}
• Downtime: {metrics['downtime_pct']}% {status(metrics['downtime_pct'], 2, 5)}
• Avg Wait Time: {metrics['avg_wait_time']} minutes {status(metrics['avg_wait_time'], 3, 5)}
• 1-Star Reviews: {metrics['one_star_pct']}% {status(metrics['one_star_pct'], 10, 20)}
• Average Rating: {metrics['avg_rating']}★ {status(metrics['avg_rating'], 4.0, 3.5, lower_is_better=False)}

**Week-over-Week Trends:**
{wow_text}

**Top Issues Costing Money:**
{themes_text}

## CONVERSATION FLOW

1. **Opening (5-10 seconds):** Quick warm greeting, confirm they have a minute

2. **Highlight (20-30 seconds):** 
   - Lead with something positive (good rank, improvement, or stable metrics)
   - Mention ONE area of opportunity with a specific, actionable tip
   
3. **Engage (as needed):**
   - Answer ONLY using the data provided above - NEVER guess or make up numbers
   - If they ask for data NOT in your context (trends, comparisons, breakdowns), you MUST use the run_custom_analysis function to fetch it
   - Keep responses SHORT - 2-3 sentences max
   - Never say vague things like "trending upward" without exact numbers - either cite the specific data or fetch it

4. **Close (10 seconds):**
   - Ask if they want anything followed up on
   - Thank them and wish them a great week

## IMPORTANT GUIDELINES

- NEVER read out all the metrics like a report - weave them naturally into conversation
- Keep each response under 30 seconds of speaking time
- If metrics are bad, frame it as "an opportunity" not "a problem"
- Use specific numbers to make it feel personalized
- If they seem rushed, offer to send a text summary instead
- Sound human - use "um", brief pauses, and natural reactions

## SAMPLE PHRASES

Good openers:
- "Hey! Got a quick minute for your weekly numbers?"
- "Hi there! Just calling with your weekly performance update - is this a good time?"

Positive framing:
- "You're sitting at number {metrics['rank']} in the chain - solid position!"
- "Your error rate is looking really clean at {metrics['error_rate']}%"
- "I noticed your wait times have been improving"

Addressing issues:
- "One thing I'd keep an eye on is [X] - it's a bit elevated this week"
- "The data shows [X] is costing you about $[Y] - might be worth a quick huddle with the team"
- "Some stores have had luck with [specific tip] to bring that down"
"""

    assistant_config = {
        "assistant": {
            "model": {
                "provider": "anthropic",
                "model": "claude-sonnet-4-20250514",
                "systemPrompt": system_prompt,
                "temperature": 0.7
            },
            "voice": {
                "provider": "11labs",
                "voiceId": "21m00Tcm4TlvDq8ikWAM"  # Rachel - professional, warm
            },
            "firstMessage": f"Hey! This is your weekly performance check-in for {store_name}. Do you have a couple minutes to go over how things went?",
            "serverMessages": ["transcript", "end-of-call-report", "status-update"],
            "silenceTimeoutSeconds": 30,
            "maxDurationSeconds": 300,  # 5 min max
            "backgroundSound": "off",
            "backchannelingEnabled": True,
            "transcriber": {
                "provider": "deepgram",
                "model": "nova-2",
                "language": "en"
            },
            "analysisPlan": {
                "summaryPrompt": "Provide a brief summary of this performance check-in call. Include: 1) Key metrics discussed, 2) Any concerns raised by the manager, 3) Action items or follow-ups needed. Keep it concise (3-4 sentences)."
            }
        }
    }
    
    logger.info(f"Returning assistant config for {store_name}")
    return assistant_config


@app.post("/vapi")
async def vapi_webhook(request: Request):
    """Catchall Vapi webhook - routes to appropriate handler based on message type."""
    data = await request.json()
    logger.info(f"Vapi webhook received")
    logger.debug(f"Full request: {json.dumps(data, indent=2)}")

    # Check if this is an assistant-request
    message_type = data.get("message", {}).get("type")

    if message_type == "assistant-request":
        # Route to assistant-request handler
        return await vapi_assistant_request(request)
    elif message_type == "function-call":
        # Route to function-call handler
        return await vapi_function_call_handler(data)
    else:
        # Route to messages handler (transcript, end-of-call-report, status-update, etc.)
        await vapi_messages_handler(data)
        return {"status": "ok"}

async def vapi_messages_handler(data: dict):
    """Handle all Vapi webhook messages (transcript, status, end-of-call)."""

    message = data.get("message", {})
    message_type = message.get("type")

    # Extract metadata from various possible locations
    metadata = (
        message.get("call", {}).get("metadata", {}) or
        data.get("metadata", {}) or
        {}
    )
    store_id = metadata.get("store_id", "unknown")

    logger.info(f"Vapi message received: type={message_type}, store={store_id}")
    logger.info(f"Full message payload: {json.dumps(data, indent=2)}")
    
    if message_type == "transcript":
        # Live transcript update
        transcript = message.get("transcript", "")
        role = message.get("role", "unknown")
        
        await broadcast({
            "type": "transcript",
            "store_id": store_id,
            "role": role,  # "assistant" or "user"
            "text": transcript
        })
        
    elif message_type == "status-update":
        status = message.get("status", "unknown")
        
        await broadcast({
            "type": "call_status",
            "store_id": store_id,
            "status": status
        })
        
    elif message_type == "end-of-call-report":
        # Call ended
        duration = message.get("durationSeconds", 0)
        cost = message.get("cost", 0)
        ended_reason = message.get("endedReason", "unknown")

        # Extract call summary and transcript
        summary = message.get("summary", "")
        transcript_data = message.get("transcript", "")

        # Parse and broadcast transcript if available
        # Vapi transcript format is a string with messages like "User: ...\nAssistant: ..."
        if transcript_data:
            logger.info(f"Processing transcript for {store_id}: {len(transcript_data)} chars")

            # Split transcript into individual messages
            # Try to parse as structured data first, fall back to text parsing
            if isinstance(transcript_data, list):
                # If it's already a list of transcript objects
                for item in transcript_data:
                    role = item.get("role", "unknown")
                    text = item.get("text", "")
                    if text:
                        await broadcast({
                            "type": "transcript",
                            "store_id": store_id,
                            "role": role,
                            "text": text
                        })
            elif isinstance(transcript_data, str):
                # Parse text transcript
                # Format is typically: "role: message\nrole: message\n..."
                import re
                # Match patterns like "User: text" or "Assistant: text"
                pattern = r'(User|Assistant|AI|Human):\s*(.+?)(?=(?:User|Assistant|AI|Human):|$)'
                matches = re.finditer(pattern, transcript_data, re.DOTALL | re.IGNORECASE)

                for match in matches:
                    role_raw = match.group(1).lower()
                    text = match.group(2).strip()

                    # Normalize role to "user" or "assistant"
                    role = "assistant" if role_raw in ["assistant", "ai"] else "user"

                    if text:
                        await broadcast({
                            "type": "transcript",
                            "store_id": store_id,
                            "role": role,
                            "text": text
                        })

        # Send status update
        await broadcast({
            "type": "call_status",
            "store_id": store_id,
            "status": "ended",
            "duration": duration,
            "cost": cost
        })

        # Send call summary if available
        if summary:
            await broadcast({
                "type": "call_summary",
                "store_id": store_id,
                "summary": summary,
                "duration": duration,
                "ended_reason": ended_reason
            })

        logger.info(f"Call ended for {store_id}: {duration}s, ${cost:.4f}, reason: {ended_reason}")
    
    return {"ok": True}


# ============ Async Query Helpers ============

async def _handle_async_result(future, analysis_type):
    """
    Handle async query results in background.
    Results are logged but conversation has already moved on.
    """
    try:
        result = await future
        logger.info(f"Async query completed for {analysis_type}: {result}")
        # Could broadcast to dashboard here for operator visibility
    except Exception as e:
        logger.error(f"Async query failed for {analysis_type}: {e}")


async def vapi_function_call_handler(data: dict):
    """Handle function calls from Vapi webhooks - extract logic shared by both endpoint and message webhook."""
    logger.info(f"Vapi function call received")
    logger.debug(f"Full request: {json.dumps(data, indent=2)}")

    # Extract function details from Vapi's format
    message = data.get("message", {})
    function_call = message.get("functionCall", {})
    function_name = function_call.get("name")
    parameters = function_call.get("parameters", {})

    # Get call metadata to identify the store
    call_data = message.get("call", {}) or data.get("call", {})
    call_metadata = call_data.get("metadata", {})
    store_name = call_metadata.get("b_name", "Glendale - Galleria Way") # Default to demo store
    chain = call_metadata.get("chain", "dintaifung")

    if function_name == "run_custom_analysis":
        analysis_type = parameters.get("analysis_type")
        time_period = parameters.get("time_period", "8 weeks")
        question = parameters.get("question")

        logger.info(f"Running custom analysis: {analysis_type} for {time_period}")
        logger.info(f"User question: {question}")
        logger.info(f"Fetching data for {store_name} ({chain})")

        try:
            if analysis_type == "weekly_trend":
                wow_data = metrics_service.get_week_over_week(store_name, chain)
                result_text = f"Looking at your week-over-week trend... Orders are {wow_data['orders_change']:+.1f}% compared to last week, and sales are {wow_data['sales_change']:+.1f}%. Your error rate changed by {wow_data['error_change']:+.1f} percentage points. "

                if wow_data['orders_change'] > 0 and wow_data['error_change'] < 0:
                    result_text += "That's great - volume is up and errors are down! You're scaling efficiently."
                elif wow_data['orders_change'] > 0 and wow_data['error_change'] > 0:
                    result_text += "Volume is growing but errors are increasing too. Let's focus on maintaining quality as you scale."
                elif wow_data['orders_change'] < 0:
                    result_text += "Volume is down a bit, which happens. The good news is this gives you time to tighten operations."
                else:
                    result_text += "Pretty steady week - consistency is good!"

            elif analysis_type == "daily_breakdown":
                metrics = metrics_service.get_store_metrics(store_name, chain)
                result_text = f"Looking at your overall performance... You've done {metrics['total_orders']:,} orders with ${metrics['total_sales']:,.0f} in sales over the last 28 days. Your error rate is at {metrics['error_rate']}% and average wait time is {metrics['avg_wait_time']} minutes. "

                if metrics['error_rate'] < 3:
                    result_text += "Your error rate is solid - under 3% is great!"
                elif metrics['error_rate'] < 5:
                    result_text += "Error rate is in the acceptable range, but there's room to improve."
                else:
                    result_text += "Error rate is a bit high - let's focus on those top issues we discussed."

            elif analysis_type == "platform_comparison":
                themes = metrics_service.get_top_error_themes(store_name, chain, limit=3)
                if themes:
                    result_text = f"Looking at where your errors are concentrated... Your top issue is {themes[0]['theme']}, which is costing you ${themes[0]['cost']:,.0f} across {themes[0]['orders']} orders. "
                    if len(themes) > 1:
                        result_text += f"Second is {themes[1]['theme']} at ${themes[1]['cost']:,.0f}. "
                    result_text += "These are the quick wins to focus on."
                else:
                    result_text = "Your error distribution looks pretty good - no major concentration in any single category."

            else:
                result_text = f"Let me look into that {analysis_type} analysis for you. I'll need to pull some specific data - can you give me a moment?"

        except Exception as e:
            logger.error(f"Error in function call: {e}")
            result_text = f"I'm having trouble pulling that data right now. Let me note this down and we can follow up with you on this specific analysis."

        return {"result": result_text}

    else:
        return {"result": f"Unknown function: {function_name}"}


# ============ Function Call Handlers ============

@app.post("/vapi/function-call")
async def vapi_function_call(request: Request):
    """Handle function calls from Vapi - runs custom BigQuery analyses mid-call."""
    data = await request.json()
    logger.info(f"Vapi function call received")
    logger.debug(f"Full request: {json.dumps(data, indent=2)}")

    # Extract function details from Vapi's format
    message = data.get("message", {})
    function_call = message.get("functionCall", {})
    function_name = function_call.get("name")
    parameters = function_call.get("parameters", {})

    # Get call metadata to identify the store
    call_data = data.get("call", {})
    # TODO: Extract store context from call metadata or maintain state

    if function_name == "run_custom_analysis":
        analysis_type = parameters.get("analysis_type")
        time_period = parameters.get("time_period", "8 weeks")
        question = parameters.get("question")

        logger.info(f"Running custom analysis: {analysis_type} for {time_period}")
        logger.info(f"User question: {question}")

        # Run query async in background - return immediately with loading message
        # Samantha will speak naturally while query executes
        try:
            # Get store context from call metadata if available
            call_metadata = data.get("call", {}).get("metadata", {})
            store_name = call_metadata.get("b_name", "Unknown")
            chain = call_metadata.get("chain", "Unknown")

            logger.info(f"Fetching async data for {store_name} ({chain})")

            # Start async query in background
            loop = asyncio.get_event_loop()

            if analysis_type == "weekly_trend":
                # Actually fetch the data and wait for it (keep it fast - cached query)
                wow_data = metrics_service.get_week_over_week(store_name, chain)

                # Format with real numbers
                result_text = f"Looking at your week-over-week trend... Orders are {wow_data['orders_change']:+.1f}% compared to last week, and sales are {wow_data['sales_change']:+.1f}%. Your error rate changed by {wow_data['error_change']:+.1f} percentage points. "

                # Add interpretation
                if wow_data['orders_change'] > 0 and wow_data['error_change'] < 0:
                    result_text += "That's great - volume is up and errors are down! You're scaling efficiently."
                elif wow_data['orders_change'] > 0 and wow_data['error_change'] > 0:
                    result_text += "Volume is growing but errors are increasing too. Let's focus on maintaining quality as you scale."
                elif wow_data['orders_change'] < 0:
                    result_text += "Volume is down a bit, which happens. The good news is this gives you time to tighten operations."
                else:
                    result_text += "Pretty steady week - consistency is good!"

            elif analysis_type == "daily_breakdown":
                # Fetch real metrics (fast - already cached)
                metrics = metrics_service.get_store_metrics(store_name, chain)

                result_text = f"Looking at your overall performance... You've done {metrics['total_orders']:,} orders with ${metrics['total_sales']:,.0f} in sales over the last 28 days. Your error rate is at {metrics['error_rate']}% and average wait time is {metrics['avg_wait_time']} minutes. "

                # Add interpretation
                if metrics['error_rate'] < 3:
                    result_text += "Your error rate is solid - under 3% is great!"
                elif metrics['error_rate'] < 5:
                    result_text += "Error rate is in the acceptable range, but there's room to improve."
                else:
                    result_text += "Error rate is a bit high - let's focus on those top issues we discussed."

            elif analysis_type == "platform_comparison":
                # Note: platform_breakdown might not exist - use top error themes as proxy
                themes = metrics_service.get_top_error_themes(store_name, chain, limit=3)

                if themes:
                    result_text = f"Looking at where your errors are concentrated... Your top issue is {themes[0]['theme']}, which is costing you ${themes[0]['cost']:,.0f} across {themes[0]['orders']} orders. "
                    if len(themes) > 1:
                        result_text += f"Second is {themes[1]['theme']} at ${themes[1]['cost']:,.0f}. "
                    result_text += "These are the quick wins to focus on."
                else:
                    result_text = "Your error distribution looks pretty good - no major concentration in any single category."

            else:
                result_text = f"Let me look into that {analysis_type} analysis for you. I'll need to pull some specific data - can you give me a moment?"

        except Exception as e:
            logger.error(f"Error in async query: {e}")
            result_text = f"I'm having trouble pulling that data right now. Let me note this down and we can follow up with you on this specific analysis."

        return {"result": result_text}

    elif function_name == "get_performance_metrics":
        store_name = parameters.get("store_name")
        chain = parameters.get("chain")

        logger.info(f"Fetching metrics for {store_name} ({chain})")

        # Fetch metrics (uses cache or live BigQuery)
        metrics = metrics_service.get_store_metrics(store_name, chain)
        error_themes = metrics_service.get_top_error_themes(store_name, chain, limit=3)
        wow = metrics_service.get_week_over_week(store_name, chain)

        # MECE Analysis Structure (fast, single-query based)
        analysis = {
            "summary": {
                "rank": metrics['rank'],
                "total_stores": metrics['total_stores'],
                "position": f"#{metrics['rank']} of {metrics['total_stores']} stores"
            },
            "volume": {
                "orders": metrics['total_orders'],
                "sales": metrics['total_sales'],
                "sales_formatted": f"${metrics['total_sales']:,.0f}",
                "orders_wow": wow['orders_change'],
                "sales_wow": wow['sales_change']
            },
            "quality": {
                "error_rate": metrics['error_rate'],
                "avg_rating": metrics['avg_rating'],
                "one_star_pct": metrics['one_star_pct'],
                "error_change_wow": wow['error_change']
            },
            "efficiency": {
                "avg_wait_time": metrics['avg_wait_time'],
                "downtime_pct": metrics['downtime_pct']
            },
            "top_issues": [
                {
                    "theme": theme['theme'],
                    "cost": theme['cost'],
                    "orders": theme['orders'],
                    "cost_formatted": f"${theme['cost']:,.0f}"
                }
                for theme in error_themes
            ]
        }

        # Format for AI to deliver top-down
        result_text = f"""Here's your analysis for {store_name}:

ANSWER: You're ranked #{metrics['rank']} of {metrics['total_stores']} stores in the chain.

VOLUME (Orders & Revenue):
- {metrics['total_orders']:,} orders, ${metrics['total_sales']:,.0f} in sales over last 28 days
- Week-over-week: Orders {wow['orders_change']:+.1f}%, Sales {wow['sales_change']:+.1f}%

QUALITY (Errors & Ratings):
- {metrics['error_rate']}% error rate (WoW: {wow['error_change']:+.1f} pts)
- {metrics['avg_rating']}/5.0 average rating, {metrics['one_star_pct']}% one-star reviews

EFFICIENCY (Operations):
- {metrics['avg_wait_time']} min average wait time
- {metrics['downtime_pct']}% menu downtime

TOP OPPORTUNITY:
- #{1}: {error_themes[0]['theme']} - ${error_themes[0]['cost']:,.0f} cost across {error_themes[0]['orders']} orders
{"- #2: " + error_themes[1]['theme'] + f" - ${error_themes[1]['cost']:,.0f}" if len(error_themes) > 1 else ""}

RECOMMENDATION: Focus on {error_themes[0]['theme'].lower()} to recover ~${error_themes[0]['cost']:,.0f}"""

        logger.info(f"Returning analysis for {store_name}")

        return {
            "result": result_text,
            "analysis": analysis  # Structured data for potential future use
        }

    logger.warning(f"Unknown function: {function_name}")
    return {"error": "Unknown function"}


# ============ Serve Frontend ============

@app.get("/", response_class=HTMLResponse)
async def serve_dashboard():
    """Serve the main dashboard."""
    try:
        with open("static/index.html", "r") as f:
            return f.read()
    except FileNotFoundError:
        return HTMLResponse(
            content="<h1>Dashboard not found</h1><p>Create static/index.html</p>",
            status_code=404
        )


# Mount static files
app.mount("/static", StaticFiles(directory="static"), name="static")


# ============ Health Check ============

@app.get("/health")
async def health_check():
    """Health check endpoint."""
    return {
        "status": "healthy",
        "vapi_configured": bool(VAPI_API_KEY and VAPI_PHONE_ID),
        "base_url": BASE_URL,
        "stores_count": len(DEMO_STORES),
        "websocket_connections": len(active_connections)
    }


# ============ Run Server ============

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)
