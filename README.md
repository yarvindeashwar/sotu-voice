# SOTU Voice 📞

**AI-Powered Weekly Performance Calls for Restaurant Managers**

A voice AI system that automatically calls restaurant managers with their weekly performance metrics. Built for hackathon demo.

## Demo Video Script

> "Restaurant managers are drowning in dashboards. They're supposed to check DoorDash, UberEats, our analytics platform... Nobody has time.
> 
> So we built SOTU Voice. Instead of making managers log into dashboards, we call them.
> 
> *[Click call button - phone rings on speaker]*
> 
> The AI knows their actual metrics - pulled from BigQuery in real-time. It's not generic. It's THEIR store, THEIR numbers, THEIR rank in the chain.
> 
> *[Live transcript appears on screen]*
> 
> One call, once a week, keeps every manager informed. No apps, no logins, no dashboards."

---

## Architecture

```
┌─────────────────┐     ┌─────────────────┐     ┌─────────────────┐
│   Dashboard     │────▶│   FastAPI       │────▶│   Vapi.ai       │
│   (Browser)     │◀────│   Backend       │◀────│   Voice AI      │
└─────────────────┘     └────────┬────────┘     └────────┬────────┘
        │                        │                       │
        │ WebSocket              │ BigQuery              │ Phone Call
        │ (live transcript)      │ (metrics)             │ (ElevenLabs + Claude)
        ▼                        ▼                       ▼
   Real-time UI            Restaurant Data         Manager's Phone
```

---

## Quick Start

### 1. Prerequisites

- Python 3.10+
- Google Cloud credentials with BigQuery access
- Vapi.ai account with phone number

### 2. Clone & Install

```bash
cd sotu-voice
pip install -r requirements.txt
```

### 3. Configure Environment

```bash
cp .env.example .env
```

Edit `.env` with your credentials:

```bash
VAPI_API_KEY=your_vapi_api_key          # From dashboard.vapi.ai
VAPI_PHONE_ID=your_phone_number_id       # The phone you purchased
BASE_URL=http://localhost:8000           # Or ngrok URL
DEMO_PHONE_1=+1XXXXXXXXXX                # Your phone for testing
```

### 4. Update Demo Stores (Optional)

Edit `main.py` line ~45 to customize stores for your demo:

```python
DEMO_STORES = {
    "downtown": {
        "id": "downtown",
        "display_name": "Downtown Location",
        "b_name": "Your-Store-B-Name",    # From BigQuery
        "chain": "YourChain",              # From BigQuery
        "demo_phone": "+1XXXXXXXXXX"       # Phone to call
    },
}
```

### 5. Start the Server

```bash
# Terminal 1: Start FastAPI
uvicorn main:app --reload --port 8000

# Terminal 2: Expose with ngrok (required for Vapi webhooks)
ngrok http 8000

# Update BASE_URL in .env with ngrok URL, restart server
```

### 6. Test It!

1. Open http://localhost:8000
2. Select a store
3. Click the call button
4. Answer your phone!

---

## Demo Stores (Pre-configured)

| Store | Chain | Performance | Good For Demo? |
|-------|-------|-------------|----------------|
| Glendale - Galleria Way | dintaifung | ⭐ Excellent | ✅ High performer |
| New York - Broadway | dintaifung | ⚠️ Needs work | ✅ Shows improvement areas |
| 1205 - Pike St, Seattle | Daves | 📊 Mixed | ✅ Realistic scenario |

---

## How It Works

1. **User clicks "Call"** → Dashboard sends POST to `/api/call/{store_id}`

2. **Backend fetches metrics** → BigQuery queries for last 28 days of KPIs

3. **Vapi call initiated** → Phone rings, webhook URL set to our server

4. **Assistant configured** → Vapi calls `/vapi/assistant-request`, we return Claude prompt with real metrics

5. **Conversation happens** → ElevenLabs voice + Claude brain discuss metrics

6. **Live transcript** → Vapi sends transcript via webhook, we broadcast via WebSocket

---

## API Endpoints

| Endpoint | Method | Description |
|----------|--------|-------------|
| `/` | GET | Dashboard UI |
| `/api/stores` | GET | List stores with metrics |
| `/api/call/{id}` | POST | Initiate a call |
| `/vapi/assistant-request` | POST | Vapi webhook - returns AI config |
| `/vapi/messages` | POST | Vapi webhook - transcript/status |
| `/ws` | WebSocket | Live dashboard updates |
| `/health` | GET | Health check |

---

## Files

```
sotu-voice/
├── main.py              # FastAPI app + Vapi integration
├── services/
│   ├── __init__.py
│   └── metrics.py       # BigQuery queries
├── static/
│   └── index.html       # Dashboard UI
├── requirements.txt
├── .env.example
└── README.md
```

---

## Troubleshooting

### "Vapi not configured"
- Check `.env` has `VAPI_API_KEY` and `VAPI_PHONE_ID`
- Restart server after changing `.env`

### "Call failed" / No phone ring
- Verify ngrok is running and `BASE_URL` is set to ngrok URL
- Check Vapi dashboard for call logs
- Ensure phone number is in E.164 format: `+1XXXXXXXXXX`

### "No metrics / Store not found"
- Verify BigQuery credentials: `gcloud auth application-default login`
- Check store names match exactly what's in `slug_am_mapping`

### WebSocket disconnects
- Dashboard auto-reconnects - refresh if issues persist
- Check browser console for errors

---

## Tech Stack

- **Backend:** FastAPI + Python
- **Voice AI:** Vapi.ai (ElevenLabs TTS + Claude LLM)
- **Data:** BigQuery
- **Frontend:** Vanilla JS + Tailwind CSS
- **Real-time:** WebSockets

---

## Future Ideas

- [ ] Scheduled weekly calls (cron)
- [ ] SMS summary after call
- [ ] Multiple language support
- [ ] Call recording & analytics
- [ ] Slack/Teams integration

---

Built with ❤️ for Hackathon 2024
