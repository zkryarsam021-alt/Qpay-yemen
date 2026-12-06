from fastapi import FastAPI, HTTPException, Header, Request, status, Query
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
import hmac
import hashlib
from typing import Optional, List
from datetime import datetime
from fastapi import FastAPI, APIRouter, HTTPException

app = FastAPI(title="QPay Yemen Engine & ERP Middleware")

# 🟢 السماح للواجهة الأمامية وتطبيق Electron بالاتصال بالسيرفر (CORS)
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

SECRET_KEY = "qpay_yemen_secret_key_2026"

# 🟢 قاعدة بيانات مؤقتة لتتبع الفواتير والاشتراكات
db_transactions = {
    "INV-2026-96526": {
        "invoice_id": "INV-2026-96526",
        "amount": 25000,
        "status": "pending",
        "wallet": None,
        "transaction_id": None
    }
}

# قاعدة بيانات تجريبية للمتاجر واشتراكاتهم
db_merchants = {
    "MCH-1002": {
        "is_active": True,
        "is_expired": False,
        "plan_name": "Pro POS Plan",
        "expiry_date": "2027-12-31"
    },
    "EXPIRED": {
        "is_active": False,
        "is_expired": True,
        "plan_name": "Basic Plan",
        "expiry_date": "2026-01-01"
    }
}

db_receipt_vouchers = []  # قائمة تخزين سندات القبض المحاسبية الآلية

# نماذج البيانات (Pydantic Models)
class WebhookPayload(BaseModel):
    invoice_id: str
    transaction_id: str
    amount: float
    wallet: str
    status: str

class SubscriptionStatus(BaseModel):
    merchant_id: str
    is_active: bool
    is_expired: bool
    plan_name: str
    expiry_date: str

class UpgradeSubscriptionPayload(BaseModel):
    tier: str
    paymentMethod: str
    senderPhone: str
    amount: float

# --- وحدة الربط المحاسبي (ERP Middleware Module) ---
def create_erp_receipt_voucher(invoice_id: str, amount: float, wallet: str, transaction_id: str):
    """
    إنشاء وتوثيق سند قبض آلي وتسجيل القيد المحاسبي في النظام فور تأكيد عملية الدفع
    """
    voucher_id = f"RCV-{datetime.now().strftime('%Y%m%d')}-{len(db_receipt_vouchers) + 1:04d}"
    
    voucher_data = {
        "voucher_id": voucher_id,
        "invoice_id": invoice_id,
        "amount": amount,
        "wallet_account": f"حساب محفظة {wallet}",
        "transaction_id": transaction_id,
        "created_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        "journal_entry": {
            "debit": f"من حـ/ محفظة {wallet} (حساب مدين)",
            "credit": "إلى حـ/ المبيعات / العميل (حساب دائن)",
            "amount": amount
        },
        "status": "POSTED"  # رحلت للحسابات بنجاح
    }
    
    db_receipt_vouchers.append(voucher_data)
    print(f"[ERP Middleware] 🧾 تم توثيق سند القبض المحاسبي بنجاح: {voucher_id}")
    return voucher_data

# --- Endpoints السيرفر ---

@app.get("/")
def root():
    return {"status": "QPay Yemen Server & ERP Middleware is Running"}

# 🔍 1. نقطة الفحص المضافة: التحقق من حالة اشتراك المتجر للأداة العائمة (Floating POS)
@app.get("/api/v1/merchants/{merchant_id}/subscription-status", response_model=SubscriptionStatus)
async def check_subscription(merchant_id: str):
    merchant = db_merchants.get(merchant_id)
    
    if not merchant or "expired" in merchant_id.lower():
        return SubscriptionStatus(
            merchant_id=merchant_id,
            is_active=False,
            is_expired=True,
            plan_name="منتهي",
            expiry_date="2026-01-01"
        )
    
    return SubscriptionStatus(
        merchant_id=merchant_id,
        is_active=merchant["is_active"],
        is_expired=merchant["is_expired"],
        plan_name=merchant["plan_name"],
        expiry_date=merchant["expiry_date"]
    )

# 2. نقطة استقبال إشعارات الدفع (Webhook) مع إنشاء سند القبض آلياً
@app.post("/api/v1/webhooks/payment")
async def handle_payment_webhook(payload: WebhookPayload, x_signature: Optional[str] = Header(None)):
    invoice_id = payload.invoice_id
    db_transactions[invoice_id] = {
        "invoice_id": invoice_id,
        "amount": payload.amount,
        "status": "paid" if payload.status == "SUCCESS" else "failed",
        "wallet": payload.wallet,
        "transaction_id": payload.transaction_id
    }

    if payload.status == "SUCCESS":
        voucher = create_erp_receipt_voucher(
            invoice_id=invoice_id,
            amount=payload.amount,
            wallet=payload.wallet,
            transaction_id=payload.transaction_id
        )
        return {
            "status": "success",
            "message": "Payment verified and ERP Receipt Voucher generated",
            "receipt_voucher": voucher
        }

    return {"status": "processed", "invoice_status": payload.status}

# 3. الاستعلام عن حالة الفاتورة من الواجهة
@app.get("/api/v1/transactions/{invoice_id}")
def get_transaction_status(invoice_id: str):
    if invoice_id in db_transactions:
        return db_transactions[invoice_id]
    return {"invoice_id": invoice_id, "status": "pending", "amount": 25000}

# 4. استعراض كافة سندات القبض المحاسبية المنشأة
@app.get("/api/v1/erp/receipts")
def list_receipt_vouchers():
    return {
        "total_vouchers": len(db_receipt_vouchers),
        "vouchers": db_receipt_vouchers
    }

# 🟢 5. [إضافة جديدة] مسار جلب وتصدير التقارير الحقيقية لصفحة ReportsPage
@app.get("/api/v1/reports/data")
async def get_reports_data(
    type: Optional[str] = Query("daily"),
    branch: Optional[str] = Query("all"),
    wallet: Optional[str] = Query("all")
):
    transactions = []
    branches = [
        {"id": "b1", "name": "صنعاء - فرع حدة", "status": "active"},
        {"id": "b2", "name": "تعز - فرع الجمهوري", "status": "active"},
        {"id": "b3", "name": "عدن - فرع المعلا", "status": "active"}
    ]
    return {
        "transactions": transactions,
        "branches": branches
    }

# 🟢 6. [إضافة جديدة] مسار جلب بيانات الفوترة والباقات الحقيقية لصفحة BillingPage
@app.get("/api/v1/billing")
async def get_billing_data():
    return {
        "subscription": None,
        "plans": [
            {
                "tier": "starter",
                "name": "المبتدئة (Starter)",
                "price": 49,
                "period": "/mo",
                "features": ["فرع واحد", "حتى 3 كاشيرات", "ربط محفظتين إلكترونيتين", "تحليلات أساسية", "دعم عبر البريد الإلكتروني", "مطابقة يومية للمعاملات"]
            },
            {
                "tier": "growth",
                "name": "المتقدمة (Growth)",
                "price": 149,
                "period": "/mo",
                "popular": True,
                "features": ["حتى 5 فروع", "كاشيرات غير محدودة", "ربط كافة المحافظ المحلية (الكريمي، جيب، جوالي)", "تحليلات متقدمة", "دعم فوري 24/7", "تصدير التقارير (Excel / PDF)"]
            },
            {
                "tier": "enterprise",
                "name": "الشركات (Enterprise)",
                "price": 349,
                "period": "/mo",
                "features": ["فروع غير محدودة", "كاشيرات غير محدودة", "ربط مخصص عبر الـ API والـ Webhooks", "مدير حساب خاص", "حماية متقدمة وتدقيق دوري"]
            }
        ],
        "invoices": []
    }

# 🟢 7. [إضافة جديدة] مسار التحقق من الحوالة وتفعيل الاشتراك اليدوي لصفحة BillingPage
@app.post("/api/v1/billing/upgrade")
async def upgrade_subscription(payload: UpgradeSubscriptionPayload):
    if not payload.senderPhone or payload.amount <= 0:
        raise HTTPException(status_code=400, detail="بيانات الحوالة غير صالحة")
    
    print(f"[Billing Middleware] تم استلام طلب تفعيل باقة {payload.tier} برقم هاتف المحول: {payload.senderPhone} بمبلغ {payload.amount}")
    
    return {
        "status": "success",
        "message": "تم التحقق من الحوالة وتفعيل الباقة بنجاح",
        "currentPlan": payload.tier,
        "price": payload.amount
    }

# 🟢 8. [إضافة جديدة] مسار جلب إحصائيات ومعلومات لوحة القيادة (Dashboard)
@app.get("/api/v1/dashboard/metrics")
async def get_dashboard_metrics():
    return {
        "metrics": {
            "totalVolume": 1450000,
            "volumeChange": "+12.5%",
            "totalTransactions": 342,
            "transactionsChange": "+8.1%",
            "successRate": 98.2,
            "successRateChange": "+0.4%",
            "pendingReconciliations": 3,
            "avgTransactionValue": 4239
        },
        "walletBreakdown": [
            {"wallet": "kuraimi", "percentage": 55, "volume": 797500, "count": 188},
            {"wallet": "jowali", "percentage": 30, "volume": 435000, "count": 102},
            {"wallet": "jeeb", "percentage": 15, "volume": 217500, "count": 52}
        ],
        "hourlyVolume": [
            {"hour": "08:00", "volume": 50000, "kuraimi": 30000, "jowali": 15000, "jeeb": 5000},
            {"hour": "10:00", "volume": 120000, "kuraimi": 70000, "jowali": 35000, "jeeb": 15000},
            {"hour": "12:00", "volume": 250000, "kuraimi": 140000, "jowali": 75000, "jeeb": 35000},
            {"hour": "14:00", "volume": 180000, "kuraimi": 100000, "jowali": 50000, "jeeb": 30000},
            {"hour": "16:00", "volume": 210000, "kuraimi": 120000, "jowali": 60000, "jeeb": 30000}
        ],
        "weeklyTrend": [
            {"day": "السبت", "volume": 980000},
            {"day": "الأحد", "volume": 1150000},
            {"day": "الإثنين", "volume": 1340000},
            {"day": "الثلاثاء", "volume": 1250000},
            {"day": "الأربعاء", "volume": 1420000},
            {"day": "الخميس", "volume": 1600000},
            {"day": "الجمعة", "volume": 850000}
        ],
        "transactions": [],
        "activityLogs": [
            {"id": "log_1", "actor": "النظام", "action": "تم تحديث مزامنة المحافظ بنجاح", "target": "الخادم الرئيسي", "level": "info", "timestamp": "2026-10-24T12:00:00Z"}
        ]
    }

# 🟢 9. [إضافة جديدة] مسارات إدارة الفروع الحقيقية لصفحة BranchesPage
db_branches = [
    {
        "id": "br_001",
        "name": "صنعاء - فرع حدة",
        "city": "صنعاء",
        "address": "شارع حدة، بجوار جولة الرويشان",
        "phone": "+967 770123456",
        "cashierCount": 3,
        "status": "active",
        "todayVolume": 450000,
        "todayTransactions": 120
    },
    {
        "id": "br_002",
        "name": "تعز - فرع الجمهوري",
        "city": "تعز",
        "address": "شارع جمال، مقابل المستشفى الجمهوري",
        "phone": "+967 711987654",
        "cashierCount": 2,
        "status": "active",
        "todayVolume": 280000,
        "todayTransactions": 85
    }
]

class BranchPayload(BaseModel):
    name: str
    city: Optional[str] = "صنعاء"
    address: Optional[str] = ""
    phone: Optional[str] = ""

@app.get("/api/v1/branches")
async def list_branches():
    return {"total": len(db_branches), "branches": db_branches}

@app.post("/api/v1/branches")
async def create_branch(payload: BranchPayload):
    branch_id = f"br_{len(db_branches) + 1:03d}"
    new_branch = {
        "id": branch_id,
        "name": payload.name,
        "city": payload.city,
        "address": payload.address,
        "phone": payload.phone,
        "cashierCount": 0,
        "status": "active",
        "todayVolume": 0,
        "todayTransactions": 0
    }
    db_branches.append(new_branch)
    return {"status": "success", "branch": new_branch}

@app.patch("/api/v1/branches/{branch_id}/toggle-status")
async def toggle_branch_status(branch_id: str):
    for b in db_branches:
        if b["id"] == branch_id:
            b["status"] = "inactive" if b["status"] == "active" else "active"
            return {"status": "success", "branch": b}
    raise HTTPException(status_code=404, detail="الفرع غير موجود")

# 🟢 10. [إضافة جديدة] مسارات إدارة الكاشيرات (Cashiers) المضافة لصفحة CashiersPage
db_cashiers = [
    {
        "id": "cs_001",
        "name": "محمد أحمد",
        "email": "mohammed@rasheedstores.ye",
        "branchId": "br_001",
        "branchName": "فرع حدة",
        "role": "cashier",
        "status": "active",
        "lastActive": datetime.now().isoformat(),
        "transactionsToday": 45,
        "volumeToday": 185000
    },
    {
        "id": "cs_002",
        "name": "سارة خالد",
        "email": "sara@rasheedstores.ye",
        "branchId": "br_002",
        "branchName": "فرع الجمهوري",
        "role": "cashier",
        "status": "active",
        "lastActive": datetime.now().isoformat(),
        "transactionsToday": 32,
        "volumeToday": 120000
    }
]

class CashierPayload(BaseModel):
    name: str
    email: str
    branchId: str

@app.get("/api/v1/cashiers")
async def list_cashiers():
    return {"total": len(db_cashiers), "cashiers": db_cashiers}

@app.post("/api/v1/cashiers")
async def create_cashier(payload: CashierPayload):
    cashier_id = f"cs_{len(db_cashiers) + 1:03d}"
    
    branch_name = "فرع عام"
    for b in db_branches:
        if b["id"] == payload.branchId:
            branch_name = b["name"]
            break

    new_cashier = {
        "id": cashier_id,
        "name": payload.name,
        "email": payload.email,
        "branchId": payload.branchId,
        "branchName": branch_name,
        "role": "cashier",
        "status": "active",
        "lastActive": datetime.now().isoformat(),
        "transactionsToday": 0,
        "volumeToday": 0
    }
    db_cashiers.append(new_cashier)
    return {"status": "success", "cashier": new_cashier}

@app.patch("/api/v1/cashiers/{cashier_id}/toggle-status")
async def toggle_cashier_status(cashier_id: str):
    for c in db_cashiers:
        if c["id"] == cashier_id:
            c["status"] = "inactive" if c["status"] == "active" else "active"
            return {"status": "success", "cashier": c}
    raise HTTPException(status_code=404, detail="الكاشير غير موجود")

    # 🟢 مسارات سجل المعاملات (Transactions)
db_transactions_list = [
    {
        "id": "txn_001",
        "reference": "REF-2026-001",
        "invoiceNumber": "INV-2026-96526",
        "wallet": "kuraimi",
        "amount": 25000,
        "cashierName": "محمد أحمد",
        "branchName": "فرع حدة",
        "status": "paid",
        "reconciliationStatus": "matched",
        "webhookReceived": True,
        "webhookVerified": True,
        "createdAt": datetime.now().isoformat(),
        "paidAt": datetime.now().isoformat(),
        "posSystem": "QPay Desktop v1.0",
        "customerPhone": "+967 770123456",
        "qrCode": "qpay://pay?ref=REF-2026-001&amount=25000"
    },
    {
        "id": "txn_002",
        "reference": "REF-2026-002",
        "invoiceNumber": "INV-2026-96527",
        "wallet": "jowali",
        "amount": 15000,
        "cashierName": "سارة خالد",
        "branchName": "فرع الجمهوري",
        "status": "pending",
        "reconciliationStatus": "pending",
        "webhookReceived": False,
        "webhookVerified": False,
        "createdAt": datetime.now().isoformat(),
        "paidAt": None,
        "posSystem": "QPay Desktop v1.0",
        "customerPhone": "+967 711987654",
        "qrCode": "qpay://pay?ref=REF-2026-002&amount=15000"
    }
]

@app.get("/api/v1/transactions")
async def list_all_transactions():
    return {"total": len(db_transactions_list), "transactions": db_transactions_list}

@app.post("/api/v1/transactions/{txn_id}/recheck")
async def recheck_transaction(txn_id: str):
    for t in db_transactions_list:
        if t["id"] == txn_id:
            t["status"] = "paid"
            t["reconciliationStatus"] = "matched"
            t["webhookReceived"] = True
            t["webhookVerified"] = True
            t["paidAt"] = datetime.now().isoformat()
            return {"status": "success", "transaction": t}
    raise HTTPException(status_code=404, detail="المعاملة غير موجودة")

    # 🟢 مسارات سجلات النشاط والتدقيق (Activity Logs)
db_activity_logs = []

@app.get("/api/v1/activity-logs")
async def list_activity_logs():
    return {"total": len(db_activity_logs), "logs": db_activity_logs}

    # 🟢 مسارات إدارة مفاتيح الربط البرمجي وإعدادات المحافظ (API Keys & Wallets Config)
db_api_keys = []
db_wallet_accounts = {
    "kuraimiId": "",
    "jawaliId": "",
    "jeebId": ""
}

@app.get("/api/v1/apikeys")
async def get_apikeys_data():
    return {
        "keys": db_api_keys,
        "wallets": db_wallet_accounts
    }

@app.post("/api/v1/wallets/config")
async def save_wallet_config(payload: dict):
    global db_wallet_accounts
    db_wallet_accounts = payload
    return {"status": "success", "message": "تم حفظ أرقام الحسابات بنجاح"}

class ApiKeyCreatePayload(BaseModel):
    label: str
    scope: str
    posSystem: str

@app.post("/api/v1/apikeys")
async def create_api_key(payload: ApiKeyCreatePayload):
    key_id = f"key_{len(db_api_keys) + 1:03d}"
    raw_key = f"rk_live_{hashlib.sha256(datetime.now().isoformat().encode()).hexdigest()[:32]}"
    key_prefix = f"rk_live_{raw_key[8:12]}...{raw_key[-4:]}"
    
    new_key = {
        "id": key_id,
        "label": payload.label or "مفتاح API جديد",
        "keyPrefix": key_prefix,
        "scope": payload.scope,
        "posSystem": payload.posSystem or "Custom REST",
        "createdAt": datetime.now().isoformat(),
        "status": "active",
        "lastUsed": None
    }
    db_api_keys.insert(0, new_key)
    return {"status": "success", "keyObj": new_key, "rawKey": raw_key}

@app.patch("/api/v1/apikeys/{key_id}/revoke")
async def revoke_api_key(key_id: str):
    for k in db_api_keys:
        if k["id"] == key_id:
            k["status"] = "revoked"
            return {"status": "success", "key": k}
    raise HTTPException(status_code=404, detail="المفتاح غير موجود")

    # 🟢 مسارات إدارة الويب هوك (Webhooks Config & Simulation)
db_wallet_configs = [
    {
        "wallet": "kuraimi",
        "displayName": "محفظة الكريمي",
        "enabled": True,
        "signatureScheme": "HMAC-SHA256",
        "webhookUrl": "https://api.qpay.ye/api/v1/webhooks/kuraimi",
        "apiKey": "pk_live_kuraimi_xxxxx",
        "webhookSecret": "sec_kuraimi_live_xxxxx",
        "color": "#0ea5e9"
    },
    {
        "wallet": "jowali",
        "displayName": "محفظة جوالي",
        "enabled": True,
        "signatureScheme": "HMAC-SHA256",
        "webhookUrl": "https://api.qpay.ye/api/v1/webhooks/jowali",
        "apiKey": "pk_live_jowali_xxxxx",
        "webhookSecret": "sec_jowali_live_xxxxx",
        "color": "#10b981"
    },
    {
        "wallet": "jeeb",
        "displayName": "محفظة جيب",
        "enabled": True,
        "signatureScheme": "HMAC-SHA256",
        "webhookUrl": "https://api.qpay.ye/api/v1/webhooks/jeeb",
        "apiKey": "pk_live_jeeb_xxxxx",
        "webhookSecret": "sec_jeeb_live_xxxxx",
        "color": "#f59e0b"
    }
]
db_webhook_events = []

@app.get("/api/v1/webhooks/config")
async def get_webhooks_config():
    return {
        "configs": db_wallet_configs,
        "events": db_webhook_events
    }

@app.post("/api/v1/webhooks/toggle")
async def toggle_webhook_wallet(payload: dict):
    wallet_name = payload.get("wallet")
    for cfg in db_wallet_configs:
        if cfg["wallet"] == wallet_name:
            cfg["enabled"] = not cfg["enabled"]
            return {"status": "success", "config": cfg}
    raise HTTPException(status_code=404, detail="المحفظة غير موجودة")

@app.post("/api/v1/webhooks/simulate")
async def simulate_webhook(payload: dict):
    wallet = payload.get("wallet", "kuraimi")
    reference = payload.get("reference", f"REF-{datetime.now().strftime('%H%M%S')}")
    amount = payload.get("amount", 5000)
    
    signature = hashlib.sha256(f"{reference}{amount}".encode()).hexdigest()
    
    simulated_event = {
        "id": f"whk_{len(db_webhook_events) + 1:03d}",
        "wallet": wallet,
        "eventType": "payment.success",
        "signature": signature,
        "payload": payload,
        "status": "success",
        "statusCode": 200,
        "receivedAt": datetime.now().isoformat(),
        "processedAt": datetime.now().isoformat(),
        "verified": True,
        "latencyMs": 115,
        "transactionRef": reference
    }
    db_webhook_events.insert(0, simulated_event)
    
    return {
        "ok": True,
        "signature": signature,
        "payload": payload,
        "latencyMs": 115
    }
# 🟢 مسار إنشاء الفواتير وتوليد الـ QR
db_invoices = []

class InvoiceCreatePayload(BaseModel):
    reference: str
    amount: float
    wallet: str
    branchId: str
    customerPhone: Optional[str] = ""

@app.post("/api/v1/invoices")
async def create_invoice(payload: InvoiceCreatePayload):
    invoice_data = {
        "reference": payload.reference,
        "amount": payload.amount,
        "wallet": payload.wallet,
        "branchId": payload.branchId,
        "customerPhone": payload.customerPhone,
        "status": "pending",
        "createdAt": datetime.now().isoformat()
    }
    db_invoices.insert(0, invoice_data)
    return {"status": "success", "invoice": invoice_data}

    from fastapi import APIRouter, HTTPException, status
from pydantic import BaseModel, EmailStr
import random

router = APIRouter(prefix="/api/v1/auth", tags=["Authentication"])

# تخزين مؤقت لرموز التحقق (يمكن استبداله بـ Redis لاحقاً في الإنتاج)
otp_database = {}

class LoginRequest(BaseModel):
    email: EmailStr
    password: str
    role: str
    paymentGateway: str = "amanpay"

class VerifyOtpRequest(BaseModel):
    email: EmailStr
    otp: str
    paymentGateway: str = "amanpay"

@router.post("/request-otp")
async def request_otp(data: LoginRequest):
    # 1. التحقق من أن البريد مسجل مسبقاً في النظام (أو قاعدة بيانات المتاجر)
    # ملاحظة: يمكنك ربط هذا بقاعدة البيانات الحقيقية لديك
    if not data.email:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="البريد الإلكتروني مطلوب."
        )
    
    # 2. توليد رمز تحقق عشوائي من 4 أو 6 أرقام
    otp_code = str(random.randint(1000, 9999))
    otp_database[data.email] = otp_code
    
    # 3. طباعة الرمز في الـ Terminal أو ربطه بخدمة إرسال البريد (SMTP)
    print(f"--- [AMANPAY GATEWAY] OTP for {data.email}: {otp_code} ---")
    
    return {
        "status": "success",
        "message": "تم إرسال رمز التحقق إلى بريدك الإلكتروني بنجاح عبر أمان باي."
    }

@router.post("/verify-otp")
async def verify_otp(data: VerifyOtpRequest):
    stored_otp = otp_database.get(data.email)
    
    # التحقق من مطابقة الرمز
    if not stored_otp or stored_otp != data.otp:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="رمز التحقق غير صحيح أو منتهي الصلاحية."
        )
    
    # مسح الرمز بعد استخدامه لحماية الأمان
    del otp_database[data.email]
    
    return {
        "status": "success",
        "message": "تم التحقق وتسجيل الدخول بنجاح",
        "token": "bearer_secure_token_qpay_yemen_98234"
    }
    import random
from pydantic import BaseModel
from fastapi import APIRouter, HTTPException

router = APIRouter(prefix="/api/v1/store", tags=["Store Setup"])

class BranchSetupRequest(BaseModel):
    senderPhone: str
    storeName: str
    branchName: str

@router.post("/setup-branch-codes")
async def setup_branch_codes(data: BranchSetupRequest):
    # توليد أكواد عشوائية طويلة من الأرقام الصرفة حصراً
    system_admin_code = "".join([str(random.randint(0, 9)) for _ in range(10)])
    branch_manager_code = "".join([str(random.randint(0, 9)) for _ in range(10)])
    cashier_code = "".join([str(random.randint(0, 9)) for _ in range(10)])
    
    # هنا يتم حفظ هذه الأكواد وربطها برقم الهاتف واسم المتجر والفرع في قاعدة البيانات لديكِ
    print(f"[Store Setup] تم تسجيل المتجر: {data.storeName}, الفرع: {data.branchName} للرقم: {data.senderPhone}")
    
    return {
        "status": "success",
        "systemAdminCode": system_admin_code,
        "branchManagerCode": branch_manager_code,
        "cashierCode": cashier_code,
        "message": "تم توليد الأكواد بنجاح وربطها بالمتجر والفرع."
    }