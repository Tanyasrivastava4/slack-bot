
import os
from flask import Flask, request, Response
from slack_sdk import WebClient
from slack_sdk.signature import SignatureVerifier
import redis

SLACK_BOT_TOKEN = os.getenv("SLACK_BOT_TOKEN")
SLACK_SIGNING_SECRET = os.getenv("SLACK_SIGNING_SECRET")
REDIS_URL = os.getenv("REDIS_URL")

client = WebClient(token=SLACK_BOT_TOKEN)
signature_verifier = SignatureVerifier(SLACK_SIGNING_SECRET)

r = redis.from_url(REDIS_URL, decode_responses=True, ssl=True)

app = Flask(__name__)
SHORT_TERM_LIMIT = 10

def save_message(user_id, text):
    short_key = f"short:{user_id}"
    long_key = f"long:{user_id}"
    r.lpush(short_key, text)
    r.ltrim(short_key, 0, SHORT_TERM_LIMIT - 1)
    if "remember" in text.lower():
        fact = text.lower().replace("remember", "").strip()
        r.sadd(long_key, fact)

def get_long_memory(user_id):
    return list(r.smembers(f"long:{user_id}"))

@app.route("/slack/events", methods=["POST"])
def slack_events():
    if not signature_verifier.is_valid_request(request.get_data(), request.headers):
        return Response(status=403)
    payload = request.json
    if "challenge" in payload:
        return Response(payload["challenge"], mimetype="text/plain")
    if payload.get("event", {}).get("type") == "message" and "subtype" not in payload["event"]:
        user_id = payload["event"]["user"]
        text = payload["event"]["text"]
        save_message(user_id, text)
        if "what do you remember" in text.lower():
            memories = get_long_memory(user_id)
            reply = "I remember: " + ", ".join(memories) if memories else "I don't remember anything yet."
        else:
            reply = f"You said: {text}"
        client.chat_postMessage(channel=payload["event"]["channel"], text=reply)
    return Response(status=200)

if __name__ == "__main__":
    app.run(host="0.0.0.0", port=3000)
