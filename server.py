import hmac
import hashlib
import json
import os
import uuid
from datetime import datetime, timezone
from fastapi import FastAPI, HTTPException, Depends, Request
from fastapi.middleware.cors import CORSMiddleware

app = FastAPI(title="QPay Yemen - POS Middleware API")

# إعدادات CORS للسماح للواجهة الأمامية (Bolt Frontend) بالاتصال بالخادم
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

WALLETS = ["kuraimi", "jowali", "jeeb"]
webhook_queue = []

def gen_id():
    return str(uuid.uuid4())

def now_utc():
    return datetime.now(timezone.utc)

def iso(dt):
    return dt.isoformat()

def hmac_sign(secret: str, data: bytes) -> str:
    return hmac.new(secret.encode(), data, hashlib.sha256).hexdigest()

# دالة محاكاة المصادقة المؤقتة
async def get_current_user():
    return {
        "id": "usr_123",
        "merchant_id": "mer_qpay_yemen_01",
        "name": "Afnan Store",
        "role": "Manager"
    }

@app.get("/")
async def root():
    return {"message": "QPay Yemen Middleware API is running"}

# ------------------------------ Webhooks ------------------------------
@app.post("/webhooks/simulate")
async def simulate_webhook(body: dict, user: dict = Depends(get_current_user)):
    """Dev helper - sign & send a fake webhook to ourselves. Great for demos."""
    wallet = body.get("wallet")
    reference = body.get("reference")
    amount = body.get("amount", 0)
    
    if wallet not in WALLETS or not reference:
        raise HTTPException(status_code=400, detail="wallet and reference required")
        
    payload = {
        "merchant_id": user["merchant_id"],
        "wallet": wallet,
        "reference": reference,
        "amount": float(amount),
        "gateway_transaction_id": f"GW-{gen_id()[:10].upper()}",
        "customer_phone": body.get("customer_phone", "+9677XXXXXXXX"),
        "signed_at": iso(now_utc()),
    }
    
    raw = json.dumps(payload).encode()
    secret = os.environ.get(f"{wallet.upper()}_WEBHOOK_SECRET", "default_secret_key")
    sig = hmac_sign(secret, raw)
    
    event = {
        "merchant_id": user["merchant_id"],
        "wallet": wallet,
        "data": payload,
        "signature": sig
    }
    webhook_queue.append(event)
    
    return {"ok": True, "signature": sig, "payload": payload}

@app.post("/webhooks/{wallet}")
async def receive_webhook(wallet: str, request: Request):
    if wallet not in WALLETS:
        raise HTTPException(status_code=404, detail="Wallet gateway not supported")
        
    payload = await request.json()
    return {"status": "received", "wallet": wallet, "payload": payload}
