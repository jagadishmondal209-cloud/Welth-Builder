import streamlit as st
import streamlit.components.v1 as components
import yfinance as yf
import pandas as pd
import numpy as np
import feedparser
import requests
import io
import json
import os
import random
import smtplib
from email.mime.text import MIMEText
from datetime import datetime, timedelta
from textblob import TextBlob
import urllib.parse
import qrcode

st.set_page_config(page_title="Nifty 500 AI Institutional Screener", page_icon="🦅", layout="wide")

# ==========================================
# 📧 আপনার Gmail OTP সেটিংস (এখানে আপনার তথ্য বসান)
# ==========================================
SENDER_EMAIL = "jagadishmondal209@gmail.com"       # আপনার Gmail ঠিকানা লিখুন
SENDER_APP_PASSWORD = "hmwh rhxl zewo dllp" # গুগল থেকে নেওয়া ১৬-ডিজিটের App Password লিখুন
# ==========================================

st.markdown("""
<style>
    .stApp { background-color: #F4F7FA; color: #1E293B; }
    section[data-testid="stSidebar"] { background-color: #EBF1F6; border-right: 1px solid #CBD5E1; }
    h1, h2, h3 { color: #0F2942 !important; font-weight: 700 !important; }
    div[data-testid="stMetric"] {
        background-color: #FFFFFF; border: 1px solid #E2E8F0;
        padding: 12px 15px; border-radius: 10px; box-shadow: 0 2px 4px rgba(0,0,0,0.04);
    }
    div[data-testid="stHorizontalBlock"] > div:nth-child(1) div.stButton > button {
        background: linear-gradient(135deg, #10B981, #059669) !important; color: white !important; font-weight: 600 !important; border-radius: 8px !important;
    }
    div[data-testid="stHorizontalBlock"] > div:nth-child(2) div.stButton > button {
        background: linear-gradient(135deg, #EF4444, #DC2626) !important; color: white !important; font-weight: 600 !important; border-radius: 8px !important;
    }
    div[data-testid="stHorizontalBlock"] > div:nth-child(3) div.stButton > button {
        background: linear-gradient(135deg, #3B82F6, #1D4ED8) !important; color: white !important; font-weight: 600 !important; border-radius: 8px !important;
    }
    div[data-testid="stHorizontalBlock"] > div:nth-child(4) div.stButton > button {
        background: linear-gradient(135deg, #F59E0B, #D97706) !important; color: white !important; font-weight: 600 !important; border-radius: 8px !important;
    }
</style>
""", unsafe_allow_html=True)

# --- ফ্রি ইমেইল OTP পাঠানোর ফাংশন ---
def send_email_otp(receiver_email, otp_code):
    if SENDER_EMAIL == "your_email@gmail.com" or "xxxx" in SENDER_APP_PASSWORD:
        return False, "Gmail App Password সেট করা নেই (ডেমো OTP দেখানো হচ্ছে)"
    try:
        msg = MIMEText(f"আপনার Nifty 500 AI Screener-এর ভেরিফিকেশন OTP কোডটি হলো: {otp_code}\n\nএই কোডটি কারও সাথে শেয়ার করবেন না।")
        msg["Subject"] = f"Your OTP Code: {otp_code} - Nifty 500 AI Screener"
        msg["From"] = SENDER_EMAIL
        msg["To"] = receiver_email

        with smtplib.SMTP("https://gmail.com", 443, timeout=10) as server:
            server.starttls()
            server.login(SENDER_EMAIL, SENDER_APP_PASSWORD.replace(" ", ""))
            server.sendmail(SENDER_EMAIL, receiver_email, msg.as_string())
        return True, "আপনার ইমেইলে সফলভাবে ৪-ডিজিটের OTP পাঠানো হয়েছে! (Spam ফোল্ডারও চেক করবেন)"
    except Exception as e:
        return False, f"ইমেইল পাঠানো যায়নি: {str(e)}"

# --- ডেটাবেস ম্যানেজমেন্ট ---
try:
    import gspread
    from google.oauth2.service_account import Credentials
    GSHEET_AVAILABLE = True
except ImportError:
    GSHEET_AVAILABLE = False
def get_gsheet():
    if not GSHEET_AVAILABLE:
        return None
    try:
        if "gcp_service_account" not in st.secrets or "SHEET_URL" not in st.secrets:
            return None
        scopes = [
            "https://googleapis.com",
            "https://googleapis.com"
        ]
        creds = Credentials.from_service_account_info(st.secrets["gcp_service_account"], scopes=scopes)
        client = gspread.authorize(creds)
        return client.open_by_url(st.secrets["SHEET_URL"]).sheet1
    except Exception as e:
        if "No secrets found" not in str(e):
            st.sidebar.error(f"⚠️ Google Sheet কানেকশন এরর: {e}")
        return None
    try:
        scopes = ["https://googleapis.com", "https://googleapis.com"]
        creds = Credentials.from_service_account_info(st.secrets["gcp_service_account"], scopes=scopes)
        client = gspread.authorize(creds)
        return client.open_by_url(st.secrets["SHEET_URL"]).sheet1
    except Exception as e:
        st.sidebar.error(f"⚠️ Google Sheet কানেকশন এরর: {e}")
        return None

def load_users():
    sheet = get_gsheet()
    if sheet:
        try:
            records = sheet.get_all_records()
            db = {}
            for r in records:
                em = str(r.get("email", "")).strip().lower()
                if em:
                    db[em] = {
                        "plan": r.get("plan", "1M Paid"),
                        "trial_used": str(r.get("trial_used", "True")).lower() == "true",
                        "status": r.get("status", "Approved"),
                        "login_time": str(r.get("login_time", "")),
                        "expiry": str(r.get("expiry", "")),
                        "utr": str(r.get("utr", "")),
                        "amount": int(r.get("amount", 0) or 0)
                    }
            return db
        except Exception as e:
            st.sidebar.error(f"⚠️ Sheet পড়তে সমস্যা: {e}")
    if os.path.exists("users_db.json"):
        try:
            with open("users_db.json", "r") as f:
                return json.load(f)
        except Exception:
            return {}
    return {}

def save_users(data):
    sheet = get_gsheet()
    if sheet:
        try:
            rows = [["email", "plan", "trial_used", "status", "login_time", "expiry", "utr", "amount"]]
            for em, u in data.items():
                rows.append([
                    em, u.get("plan", ""), str(u.get("trial_used", True)),
                    u.get("status", "Approved"), u.get("login_time", ""),
                    u.get("expiry", ""), str(u.get("utr", "")), u.get("amount", 0)
                ])
            sheet.clear()
            sheet.update(rows)
            return
        except Exception as e:
            st.sidebar.error(f"⚠️ Sheet-এ সেভ করতে সমস্যা: {e}")
    with open("users_db.json", "w") as f:
        json.dump(data, f, indent=4)

# সেশন স্টেট
for key, val in [
    ("is_admin", False), ("logged_in_email", None), ("active_panel", None),
    ("generated_otp", None), ("otp_verified", False), ("temp_email", "")
]:
    if key not in st.session_state:
        st.session_state[key] = val

users_db = load_users()

# --- টপ বার: টাইটেল, 24H ঘড়ি, Trial, Login, Expiry টাইমার, Admin এবং Members (কেবল Admin-এর জন্য) ---
if st.session_state.is_admin:
    top_c1, top_c2, top_c3, top_c4, top_c5, top_c6, top_c7 = st.columns([2.2, 1.6, 1.0, 1.0, 2.2, 1.0, 1.1])
else:
    top_c1, top_c2, top_c3, top_c4, top_c5, top_c6 = st.columns([2.6, 1.8, 1.1, 1.1, 2.4, 1.1])

with top_c1:
    st.markdown("### 🦅 Nifty 500 Screener")

with top_c2:
    components.html("""
    <div style="background:#0F2942; color:#FFFFFF; padding:8px 8px; border-radius:8px; text-align:center; font-family:sans-serif; font-size:13px; font-weight:bold;">
        🕒 <span id="clock24">00:00:00</span> (24H)
    </div>
    <script>
        function updateClock() {
            const now = new Date();
            document.getElementById('clock24').innerText =
                String(now.getHours()).padStart(2,'0') + ":" +
                String(now.getMinutes()).padStart(2,'0') + ":" +
                String(now.getSeconds()).padStart(2,'0');
        }
        setInterval(updateClock, 1000); updateClock();
    </script>
    """, height=45)

with top_c3:
    if st.button("🎁 Trial", use_container_width=True):
        st.session_state.active_panel = None if st.session_state.active_panel == "TRIAL" else "TRIAL"
        st.session_state.generated_otp = None
        st.session_state.otp_verified = False

with top_c4:
    if st.button("🔑 Login", use_container_width=True):
        st.session_state.active_panel = None if st.session_state.active_panel == "LOGIN" else "LOGIN"
        st.session_state.generated_otp = None
        st.session_state.otp_verified = False

has_active_access = False

with top_c5:
    if st.session_state.is_admin:
        has_active_access = True
        st.success("👑 Admin: Lifetime")
    elif st.session_state.logged_in_email:
        em = st.session_state.logged_in_email
        if em in users_db:
            user_info = users_db[em]
            status = user_info.get("status", "Approved")
            expiry_dt = datetime.fromisoformat(user_info["expiry"])
            exp_date_str = expiry_dt.strftime("%d %b %Y")
            
            if status == "Blocked":
                st.error("🚫 Account Blocked!")
            elif datetime.now() < expiry_dt:
                has_active_access = True
                exp_ms = int(expiry_dt.timestamp() * 1000)
                components.html(f"""
                <div style="background:#DCFCE7; color:#166534; border:1px solid #86EFAC; padding:4px 6px; border-radius:8px; text-align:center; font-family:sans-serif; font-size:11px; font-weight:bold; line-height:1.2;">
                    📅 Exp: {exp_date_str}<br>⏳ <span id="sub_timer">...</span>
                </div>
                <script>
                    const expTime = {exp_ms};
                    function updateSubTimer() {{
                        const diff = expTime - new Date().getTime();
                        if (diff <= 0) {{ document.getElementById('sub_timer').innerText = "Expired!"; return; }}
                        const d = Math.floor(diff / (1000*60*60*24));
                        const h = Math.floor((diff / (1000*60*60)) % 24);
                        const m = Math.floor((diff / 1000 / 60) % 60);
                        const s = Math.floor((diff / 1000) % 60);
                        document.getElementById('sub_timer').innerText = d + "d " + h + "h " + m + "m " + s + "s";
                    }}
                    setInterval(updateSubTimer, 1000); updateSubTimer();
                </script>
                """, height=48)
            else:
                st.error(f"⌛ Expired ({exp_date_str})")
    else:
        st.warning("🔒 Not Logged In")

with top_c6:
    if st.button("🛡️ Admin", use_container_width=True):
        st.session_state.active_panel = None if st.session_state.active_panel == "ADMIN" else "ADMIN"

# কেবল Admin লগইন থাকলেই Members বাটনটি দেখা যাবে
if st.session_state.is_admin:
    with top_c7:
        if st.button("👥 Members", use_container_width=True):
            st.session_state.active_panel = None if st.session_state.active_panel == "MEMBERS" else "MEMBERS"
# --- ১. ADMIN লগইন প্যানেল ---
if st.session_state.active_panel == "ADMIN":
    with st.container(border=True):
        st.subheader("🛡️ Admin Control (Lifetime Access)")
        if not st.session_state.is_admin:
            admin_pass = st.text_input("Admin Password দিন:", type="password")
            if st.button("Admin Unlock করুন"):
                if admin_pass == "jaga79":
                    st.session_state.is_admin = True
                    st.session_state.active_panel = None
                    st.rerun()
                else:
                    st.error("❌ ভুল পাসওয়ার্ড!")
        else:
            st.success("✅ আপনি Admin হিসেবে লগইন আছেন। ওপরে **👥 Members** বাটনে ক্লিক করে সব মেম্বারদের পরিচালনা করুন।")
            if st.button("Admin Logout"):
                st.session_state.is_admin = False
                st.session_state.active_panel = None
                st.rerun()

# --- ২. MEMBERS ম্যানেজমেন্ট প্যানেল (শুধুমাত্র Admin-এর জন্য) ---
if st.session_state.active_panel == "MEMBERS" and st.session_state.is_admin:
    with st.container(border=True):
        st.subheader("👥 মেম্বার তালিকা ও কন্ট্রোল প্যানেল (Admin Only)")
        if not users_db:
            st.info("এখনো কোনো ইউজার Trial বা Login করেনি।")
        else:
            free_count = sum(1 for u in users_db.values() if u.get("plan") == "1M Trial")
            paid_count = sum(1 for u in users_db.values() if u.get("plan") == "1M Paid")
            total_rev = sum(u.get("amount", 0) for u in users_db.values())

            mc1, mc2, mc3, mc4 = st.columns(4)
            mc1.metric("মোট মেম্বার", f"{len(users_db)} জন")
            mc2.metric("🎁 Free Trial ইউজার", f"{free_count} জন")
            mc3.metric("💎 Paid ইউজার (₹999)", f"{paid_count} জন")
            mc4.metric("💰 মোট কালেকশন", f"₹{total_rev}")
            st.divider()

            for email_id, details in list(users_db.items()):
                col_u1, col_u2, col_u3, col_u4, col_u5 = st.columns([2.5, 1.3, 1.8, 1.1, 1.1])
                exp_formatted = datetime.fromisoformat(details["expiry"]).strftime("%d-%b-%Y %H:%M")
                cur_status = details.get("status", "Approved")
                
                col_u1.write(f"📧 **{email_id}**\n\nUTR: `{details.get('utr', 'N/A')}`")
                col_u2.write(f"**{details.get('plan')}**\n\n₹{details.get('amount', 0)}")
                col_u3.write(f"Exp: `{exp_formatted}`\n\nStatus: **{'🟢 Approved' if cur_status=='Approved' else '🔴 Blocked'}**")
                
                if col_u4.button("Approve ✅", key=f"app_{email_id}"):
                    users_db[email_id]["status"] = "Approved"
                    save_users(users_db)
                    st.rerun()
                if col_u5.button("Block 🚫", key=f"blk_{email_id}"):
                    users_db[email_id]["status"] = "Blocked"
                    save_users(users_db)
                    st.rerun()
                st.divider()

# --- ৩. ১ মাসের FREE TRIAL প্যানেল (ইমেইল OTP সহ) ---
if st.session_state.active_panel == "TRIAL":
    with st.container(border=True):
        st.subheader("🎁 ১ মাসের (৩০ দিন) ফ্রি Trial অ্যাক্টিভেশন")
        st.caption("বিঃদ্রঃ একটি ইমেইল আইডি দিয়ে একবারই ১ মাসের ফ্রি ট্রায়াল নেওয়া যাবে।")
        email_trial = st.text_input("আপনার Email Address লিখুন:", value=st.session_state.temp_email, key="trial_em").strip().lower()
        
        if st.button("OK (ইমেইলে OTP পাঠান)"):
            if "@" in email_trial and "." in email_trial:
                st.session_state.temp_email = email_trial
                if email_trial in users_db and users_db[email_trial].get("trial_used", False):
                    st.error("🚫 এই ইমেইল আইডিতে ১ মাসের ফ্রি Trial ইতিমধ্যেই একবার ব্যবহার করা হয়েছে! অনুগ্রহ করে **Login** বাটনে ক্লিক করে ₹999 দিয়ে Premium অ্যাক্সেস নিন।")
                else:
                    otp_code = str(random.randint(1000, 9999))
                    st.session_state.generated_otp = otp_code
                    st.session_state.otp_verified = False
                    sent, msg = send_email_otp(email_trial, otp_code)
                    if sent:
                        st.success(f"📩 {msg}")
                    else:
                        st.warning(f"⚠️ {msg} — আপনার OTP কোড: **`{otp_code}`**")
            else:
                st.error("⚠️ সঠিক Email Address লিখুন।")

        if st.session_state.generated_otp and not st.session_state.otp_verified:
            otp_trial_in = st.text_input("ইমেইলে যাওয়া ৪-ডিজিটের OTP কোডটি লিখুন:", max_chars=4, key="trial_otp_in")
            if st.button("Verify & Start 1-Month Free Trial ✅"):
                if otp_trial_in == st.session_state.generated_otp:
                    now_t = datetime.now()
                    users_db[st.session_state.temp_email] = {
                        "plan": "1M Trial", "trial_used": True, "status": "Approved",
                        "login_time": now_t.isoformat(), "expiry": (now_t + timedelta(days=30)).isoformat(),
                        "utr": "FREE_TRIAL", "amount": 0
                    }
                    save_users(users_db)
                    st.session_state.logged_in_email = st.session_state.temp_email
                    st.session_state.active_panel = None
                    st.session_state.generated_otp = None
                    st.rerun()
                else:
                    st.error("❌ ভুল OTP কোড!")

# --- ৪. PREMIUM LOGIN ও ₹999 পেমেন্ট প্যানেল ---
if st.session_state.active_panel == "LOGIN":
    with st.container(border=True):
        st.subheader("📲 ইউজার লগইন ও ১ মাসের Premium সাবস্ক্রিপশন (₹999)")
        if st.session_state.logged_in_email and has_active_access:
            exp_show = datetime.fromisoformat(users_db[st.session_state.logged_in_email]["expiry"]).strftime("%d %b %Y, %I:%M %p")
            st.success(f"✅ লগইন সফল! Email: **{st.session_state.logged_in_email}** | মেয়াদ শেষ হবে: **{exp_show}**")
            if st.button("Logout করুন"):
                st.session_state.logged_in_email = None
                st.session_state.otp_verified = False
                st.rerun()
        else:
            email_in = st.text_input("আপনার Email Address লিখুন:", value=st.session_state.temp_email, key="prem_em").strip().lower()
            if st.button("OK (Login / OTP পাঠান)"):
                if "@" in email_in and "." in email_in:
                    st.session_state.temp_email = email_in
                    # যদি ৩০ দিনের মেয়াদ এখনো বাকি থাকে, তবে QR কোড ছাড়াই সরাসরি লগইন হবে!
                    if email_in in users_db:
                        u_data = users_db[email_in]
                        if u_data.get("status") == "Blocked":
                            st.error("🚫 Admin আপনার অ্যাকাউন্টটি Block করে রেখেছেন।")
                        elif datetime.now() < datetime.fromisoformat(u_data["expiry"]):
                            st.session_state.logged_in_email = email_in
                            st.session_state.active_panel = None
                            st.rerun()
                        else:
                            st.warning("⌛ আপনার ৩০ দিনের মেয়াদ শেষ হয়ে গেছে! পুনরায় চালু করতে নিচে OTP ভেরিফাই করে ₹999 পেমেন্ট করুন।")
                            otp_code = str(random.randint(1000, 9999))
                            st.session_state.generated_otp = otp_code
                            st.session_state.otp_verified = False
                            sent, msg = send_email_otp(email_in, otp_code)
                            if sent: st.success(f"📩 {msg}")
                            else: st.warning(f"⚠️ {msg} — আপনার OTP কোড: **`{otp_code}`**")
                    else:
                        otp_code = str(random.randint(1000, 9999))
                        st.session_state.generated_otp = otp_code
                        st.session_state.otp_verified = False
                        sent, msg = send_email_otp(email_in, otp_code)
                        if sent: st.success(f"📩 {msg}")
                        else: st.warning(f"⚠️ {msg} — আপনার OTP কোড: **`{otp_code}`**")
                else:
                    st.error("⚠️ সঠিক Email Address লিখুন।")

            if st.session_state.generated_otp and not st.session_state.otp_verified:
                otp_entered = st.text_input("ইমেইলে যাওয়া ৪-ডিজিটের OTP কোডটি এখানে লিখুন:", max_chars=4, key="prem_otp_in")
                if st.button("Verify OTP"):
                    if otp_entered == st.session_state.generated_otp:
                        st.session_state.otp_verified = True
                        st.rerun()
                    else:
                        st.error("❌ ভুল OTP কোড!")

            if st.session_state.otp_verified:
                st.success("✅ OTP ভেরিফাই সফল! ১ মাসের অ্যাক্সেস চালু করতে নিচের QR Code স্ক্যান করে ₹999 পেমেন্ট করুন:")
                qr_col1, qr_col2 = st.columns([1, 2])
                with qr_col1:
                    upi_uri = "upi://pay?pa=9153674184@upi&pn=JAGADISH%20MONDAL&am=999&cu=INR"
                    qr_img = qrcode.make(upi_uri)
                    buf = io.BytesIO()
                    qr_img.save(buf, format="PNG")
                    st.image(buf.getvalue(), caption="Scan & Pay ₹999 (9153674184@upi)", width=220)
                with qr_col2:
                    st.write("১. যেকোনো UPI অ্যাপ দিয়ে QR Code স্ক্যান করে **₹999** পেমেন্ট করুন।")
                    st.write("২. পেমেন্ট করার পর ১২-ডিজিটের **UTR / Transaction ID** নিচের ঘরে দিয়ে অ্যাক্টিভ করুন।")
                    utr_id = st.text_input("১২-ডিজিটের UTR / Transaction ID লিখুন:")
                    if st.button("Activate 1 Month Subscription (₹999) ✅"):
                        if len(utr_id.strip()) >= 8:
                            login_time = datetime.now()
                            prev_trial = users_db.get(st.session_state.temp_email, {}).get("trial_used", True)
st.subheader("🎯 টার্গেট টাইমফ্রেম নির্বাচন করুন")
if not has_active_access:
    st.warning("🔒 বাটনগুলো আনলক করতে ওপরে **🎁 Trial** বাটনে ক্লিক করে ১ মাস ফ্রি চালান অথবা **🔑 Login** বাটনে ক্লিক করে ₹999 পেমেন্ট করুন।")

b1, b2, b3, b4 = st.columns(4)
mode = None
if b1.button("🚀 1 Hour Up (+1%)", use_container_width=True, disabled=not has_active_access):
    mode = "1H_UP"
if b2.button("📉 1 Hour Down (-1%)", use_container_width=True, disabled=not has_active_access):
    mode = "1H_DOWN"
if b3.button("📈 7 Days (+5%)", use_container_width=True, disabled=not has_active_access):
    mode = "7D_UP"
if b4.button("🔥 1 Month (+20%)", use_container_width=True, disabled=not has_active_access):
    mode = "1M_UP"

result_box = st.container(border=True)
with result_box:
    if not mode:
        st.markdown("### 📋 স্টক সার্চিং রেজাল্ট ও ট্রেড প্ল্যান বক্স")
        st.write("👆 লগইন বা ট্রায়াল অ্যাক্টিভ করার পর ওপরের যেকোনো একটি বাটনে ক্লিক করলে এখানে স্টকের **Entry, Stop Loss, Target ও Profit Probability** টেবিল আকারে দেখা যাবে।")

st.divider()

st.sidebar.header("⚙️ Nifty 500 স্ক্যান সেটিংস")
scan_limit = st.sidebar.slider("কতগুলো স্টক স্ক্যান করবেন?", min_value=20, max_value=500, value=50, step=10)
top_n = st.sidebar.slider("টেবিলে কয়টি সেরা স্টক দেখাবেন?", min_value=5, max_value=50, value=15, step=5)
hide_fake_pumps = st.sidebar.checkbox("ভুয়া প্রাইস পাম্প (Fake Moves) বাদ দিন", value=True)

st.sidebar.divider()
st.sidebar.header("🏦 FII & DII ডেটা (আজকের)")
fii_net = st.sidebar.number_input("FII Net Buy/Sell (₹ Cr)", value=-450.0, step=100.0)
dii_net = st.sidebar.number_input("DII Net Buy/Sell (₹ Cr)", value=950.0, step=100.0)

st.sidebar.divider()
st.sidebar.header("📊 মার্কেট অপশন চেইন (Nifty Options)")
nifty_pcr = st.sidebar.number_input("Nifty Put-Call Ratio (PCR)", min_value=0.3, max_value=2.5, value=1.05, step=0.05)
nifty_oi_trend = st.sidebar.selectbox("Nifty Option OI Buildup", ["Long Buildup (Bullish)", "Short Covering (Bullish)", "Short Buildup (Bearish)", "Long Unwinding (Bearish)"])

@st.cache_data(ttl=86400)
def get_nifty500_list():
    fallback_stocks = [
        ("RELIANCE.NS", "Energy"), ("TCS.NS", "IT"), ("HDFCBANK.NS", "Bank"), ("ICICIBANK.NS", "Bank"),
        ("BHARTIARTL.NS", "Telecom"), ("SBIN.NS", "Bank"), ("INFY.NS", "IT"), ("LICI.NS", "Finance"),
        ("ITC.NS", "FMCG"), ("HINDUNILVR.NS", "FMCG"), ("LT.NS", "Infra"), ("BAJFINANCE.NS", "Finance"),
        ("HCLTECH.NS", "IT"), ("MARUTI.NS", "Auto"), ("SUNPHARMA.NS", "Pharma"), ("ADANIENT.NS", "Metals/Energy"),
        ("KOTAKBANK.NS", "Bank"), ("TITAN.NS", "Consumer"), ("ONGC.NS", "Energy"), ("TATAMOTORS.NS", "Auto"),
        ("NTPC.NS", "Energy"), ("AXISBANK.NS", "Bank"), ("DMART.NS", "Retail"), ("ADANIPORTS.NS", "Infra"),
        ("ULTRACEMCO.NS", "Cement"), ("ASIANPAINT.NS", "Consumer"), ("COALINDIA.NS", "Energy"), ("BAJAJFINSV.NS", "Finance"),
        ("BAJAJ-AUTO.NS", "Auto"), ("POWERGRID.NS", "Energy"), ("NESTLEIND.NS", "FMCG"), ("WIPRO.NS", "IT"),
        ("M&M.NS", "Auto"), ("IOC.NS", "Energy"), ("JIOFIN.NS", "Finance"), ("HAL.NS", "Defence"),
        ("DLF.NS", "Realty"), ("IRFC.NS", "Finance"), ("VBL.NS", "FMCG"), ("TATASTEEL.NS", "Metal"),
        ("SIEMENS.NS", "Capital Goods"), ("SBILIFE.NS", "Finance"), ("GRASIM.NS", "Cement"), ("PIDILITIND.NS", "Chemicals"),
        ("TECHM.NS", "IT"), ("HINDALCO.NS", "Metal"), ("BEL.NS", "Defence"), ("INDIGO.NS", "Aviation"),
        ("TRENT.NS", "Retail"), ("DRREDDY.NS", "Pharma")
    ]
    try:
        url = "https://nsearchives.nseindia.com/content/indices/ind_nifty500list.csv"
        resp = requests.get(url, headers={"User-Agent": "Mozilla/5.0"}, timeout=6)
        if resp.status_code == 200:
            df_csv = pd.read_csv(io.StringIO(resp.text))
            stock_tuples = [(str(row['Symbol']).strip() + ".NS", str(row['Industry']).strip()) for _, row in df_csv.iterrows()]
            if len(stock_tuples) >= 400:
                return stock_tuples
    except Exception:
        pass
    return fallback_stocks

@st.cache_data(ttl=300)
def get_macro_and_sectors_v2():
    tickers = {
        "Nifty 50": "^NSEI", "India VIX": "^INDIAVIX", "US S&P 500": "^GSPC",
        "Crude Oil": "CL=F", "USD vs INR": "INR=X",
        "SEC_BANK": "^NSEBANK", "SEC_IT": "^CNXIT", "SEC_AUTO": "^CNXAUTO",
        "SEC_PHARMA": "^CNXPHARMA", "SEC_METAL": "^CNXMETAL", "SEC_ENERGY": "^CNXENERGY", "SEC_FMCG": "^CNXFMCG"
    }
    symbols = list(tickers.values())
    data_map = {}
    try:
        # সবগুলো ইনডেক্স একসাথে ব্যাচ ডাউনলোড (ব্লক হবে না এবং খুব দ্রুত আসবে)
        bulk = yf.download(symbols, period="1mo", group_by="ticker", progress=False, threads=False)
        for name, sym in tickers.items():
            try:
                if isinstance(bulk.columns, pd.MultiIndex) and sym in bulk.columns.get_level_values(0):
                    close = bulk[sym]['Close'].dropna()
                else:
                    close = pd.Series(dtype=float)

                if not close.empty and len(close) >= 2:
                    curr = float(close.iloc[-1])
                    prev = float(close.iloc[-2])
                    pct = ((curr - prev) / prev) * 100
                    sma20 = float(close.rolling(20).mean().iloc[-1]) if len(close) >= 20 else curr
                    delta = close.diff()
                    gain = (delta.where(delta > 0, 0)).rolling(window=14).mean()
                    loss = (-delta.where(delta < 0, 0)).rolling(window=14).mean()
                    rs = gain / loss
                    rsi = float(100 - (100 / (1 + rs.iloc[-1]))) if not pd.isna(rs.iloc[-1]) else 50.0
                    data_map[name] = {"price": round(curr, 2), "change": round(pct, 2), "above_sma20": curr > sma20, "rsi": round(rsi, 1)}
                else:
                    data_map[name] = {"price": 0.0, "change": 0.0, "above_sma20": True, "rsi": 50.0}
            except Exception:
                data_map[name] = {"price": 0.0, "change": 0.0, "above_sma20": True, "rsi": 50.0}
    except Exception:
        for name in tickers:
            data_map[name] = {"price": 0.0, "change": 0.0, "above_sma20": True, "rsi": 50.0}
    return data_map

    for name, symbol in tickers.items():
        try:
            df = yf.download(symbol, period="1mo", progress=False)
            close = df['Close'][symbol].dropna() if isinstance(df.columns, pd.MultiIndex) else df['Close'].dropna()
            if not close.empty and len(close) >= 2:
                curr, prev = float(close.iloc[-1]), float(close.iloc[-2])
                pct = ((curr - prev) / prev) * 100
                sma20 = float(close.rolling(20).mean().iloc[-1]) if len(close) >= 20 else curr
                delta = close.diff()
                gain = (delta.where(delta > 0, 0)).rolling(window=14).mean()
                loss = (-delta.where(delta < 0, 0)).rolling(window=14).mean()
                rs = gain / loss
                rsi = float(100 - (100 / (1 + rs.iloc[-1]))) if not pd.isna(rs.iloc[-1]) else 50.0
                data_map[name] = {"price": round(curr, 2), "change": round(pct, 2), "above_sma20": curr > sma20, "rsi": round(rsi, 1)}
            else:
                data_map[name] = {"price": 0.0, "change": 0.0, "above_sma20": True, "rsi": 50.0}
        except Exception:
            data_map[name] = {"price": 0.0, "change": 0.0, "above_sma20": True, "rsi": 50.0}
    return data_map

@st.cache_data(ttl=1800)
def get_news_score(query):
    try:
        url = f"https://news.google.com/rss/search?q={urllib.parse.quote(query)}&hl=en-IN&gl=IN"
        resp = requests.get(url, headers={"User-Agent": "Mozilla/5.0"}, timeout=4)
        feed = feedparser.parse(resp.content)
        sentiments = [TextBlob(entry.title).sentiment.polarity for entry in feed.entries[:4]]
        return round(float(np.mean(sentiments)), 3) if sentiments else 0.0
    except Exception:
        return 0.0

macro = get_macro_and_sectors_v2()
nifty500_stocks = get_nifty500_list()
global_sent = get_news_score("Global stock market geopolitics economy")
india_sent = get_news_score("Indian stock market NSE FII DII economy")

c1, c2, c3, c4, c5 = st.columns(5)
c1.metric("NIFTY 50", f"{macro['Nifty 50']['price']}", f"{macro['Nifty 50']['change']}%")
c2.metric("India VIX", f"{macro['India VIX']['price']}", f"{macro['India VIX']['change']}%", delta_color="inverse")
c3.metric("US S&P 500", f"{macro['US S&P 500']['price']}", f"{macro['US S&P 500']['change']}%")
c4.metric("Crude Oil ($)", f"${macro['Crude Oil']['price']}", f"{macro['Crude Oil']['change']}%")
c5.metric("USD / INR (₹)", f"₹{macro['USD vs INR']['price']}", f"{macro['USD vs INR']['change']}%")

with st.expander("📊 সেক্টরভিত্তিক টেকনিক্যাল ও FII/DII ইনস্টিটিউশনাল ফ্লো অবস্থা দেখুন", expanded=True):
    sc1, sc2, sc3, sc4, sc5, sc6, sc7 = st.columns(7)
    sec_list = [
        (sc1, "Bank", "SEC_BANK"), (sc2, "IT", "SEC_IT"), (sc3, "Auto", "SEC_AUTO"),
        (sc4, "Pharma", "SEC_PHARMA"), (sc5, "Metal", "SEC_METAL"), (sc6, "Energy", "SEC_ENERGY"), (sc7, "FMCG", "SEC_FMCG")
    ]
    sector_table_data = []
    for col_obj, label, key in sec_list:
        s_data = macro[key]
        if s_data['above_sma20'] and s_data['change'] >= 0:
            icon, flow_txt = "🟢", "FII/DII Buying"
        elif not s_data['above_sma20'] and s_data['change'] < 0:
            icon, flow_txt = "🔴", "FII/DII Exit"
        else:
            icon, flow_txt = "🟡", "Neutral / Hold"
        col_obj.metric(f"{icon} {label}", f"{s_data['change']}%", f"{flow_txt}")
        sector_table_data.append({
            "সেক্টর": f"{icon} {label}", "পরিবর্তন (%)": f"{s_data['change']}%",
            "RSI (14)": s_data['rsi'], "20-DMA ট্রেন্ড": "Uptrend ⬆️" if s_data['above_sma20'] else "Downtrend ⬇️",
            "FII/DII সেক্টর ফ্লো": flow_txt
        })
    st.dataframe(pd.DataFrame(sector_table_data), use_container_width=True, hide_index=True)

def run_fast_nifty500_screener(selected_mode, limit):
    target_list = nifty500_stocks[:limit]
    scored_results = []
    progress_bar = st.progress(0)
    status_text = st.empty()

    macro_score = 45
    if macro['Nifty 50']['change'] > 0:
        macro_score += 5
    if macro['US S&P 500']['change'] > 0:
        macro_score += 5
    if macro['Crude Oil']['change'] < 0:
        macro_score += 4
    if macro['USD vs INR']['change'] < 0:
        macro_score += 4
    if (fii_net + dii_net) > 0:
        macro_score += 6
    if global_sent > 0:
        macro_score += 3
    if india_sent > 0:
        macro_score += 4
    if nifty_pcr >= 1.0 or "Bullish" in nifty_oi_trend:
        macro_score += 5

    def get_sec_bullish(ind_str):
        ind = ind_str.lower()
        key = None
        if "bank" in ind or "financ" in ind:
            key = "SEC_BANK"
        elif "it" in ind or "software" in ind or "tech" in ind:
            key = "SEC_IT"
        elif "auto" in ind:
            key = "SEC_AUTO"
        elif "pharma" in ind or "health" in ind:
            key = "SEC_PHARMA"
        elif "metal" in ind or "steel" in ind or "mining" in ind:
            key = "SEC_METAL"
        elif "oil" in ind or "gas" in ind or "power" in ind or "energy" in ind:
            key = "SEC_ENERGY"
        elif "fmcg" in ind or "consumer" in ind:
            key = "SEC_FMCG"
        if key and key in macro:
            return macro[key]['above_sma20'] and macro[key]['rsi'] > 48
        return True

    batch_size = 10
    total_batches = (len(target_list) + batch_size - 1) // batch_size

    for b_idx in range(total_batches):
        batch = target_list[b_idx * batch_size : (b_idx + 1) * batch_size]
        symbols = [t[0] for t in batch]
        industry_map = dict(batch)
        status_text.text(f"ডিপ চার্ট ও ম্যাক্রো বিশ্লেষণ চলছে: ব্যাচ {b_idx + 1}/{total_batches}...")

        try:
            period_val = "5d" if selected_mode in ["1H_UP", "1H_DOWN"] else "6mo"
            interval_val = "15m" if selected_mode in ["1H_UP", "1H_DOWN"] else "1d"
            bulk_data = yf.download(symbols, period=period_val, interval=interval_val, group_by="ticker", progress=False, threads=False)

            for sym in symbols:
                try:
                    if isinstance(bulk_data.columns, pd.MultiIndex):
                        if sym not in bulk_data.columns.get_level_values(0):
                            continue
                        df = bulk_data[sym].dropna()
                    else:
                        df = bulk_data.dropna()

                    if df.empty or len(df) < 15:
                        continue

                    clean_name = sym.replace(".NS", "")
                    industry = industry_map.get(sym, "Other")
                    close = df['Close']
                    high = df['High']
                    low = df['Low']
                    open_p = df['Open']
                    volume = df['Volume']

                    curr_price = float(close.iloc[-1])
                    prev_price = float(close.iloc[-2])
                    curr_open = float(open_p.iloc[-1])
                    curr_high = float(high.iloc[-1])
                    curr_low = float(low.iloc[-1])
                    recent_change = ((curr_price - prev_price) / prev_price) * 100

                    ema20 = float(close.ewm(span=20, adjust=False).mean().iloc[-1])
                    sma50 = float(close.rolling(50).mean().iloc[-1]) if len(close) >= 50 else ema20

                    delta = close.diff()
                    gain = (delta.where(delta > 0, 0)).rolling(window=14).mean()
                    loss = (-delta.where(delta < 0, 0)).rolling(window=14).mean()
                    rs = gain / loss
                    rsi = float(100 - (100 / (1 + rs.iloc[-1]))) if not pd.isna(rs.iloc[-1]) else 50.0

                    macd = close.ewm(span=12, adjust=False).mean() - close.ewm(span=26, adjust=False).mean()
                    macd_bullish = float(macd.iloc[-1]) > float(macd.ewm(span=9, adjust=False).mean().iloc[-1])

                    tr = pd.concat([high - low, (high - close.shift()).abs(), (low - close.shift()).abs()], axis=1).max(axis=1)
                    atr_val = float(tr.rolling(14).mean().iloc[-1])
                    atr = atr_val if (not pd.isna(atr_val) and atr_val > 0) else (curr_price * 0.015)

                    swing_high_10 = float(high.iloc[-11:-1].max())
                    swing_low_10 = float(low.iloc[-11:-1].min())

                    if curr_price > swing_high_10:
                        chart_pattern = "Resistance Breakout 🚀"
                    elif curr_price < swing_low_10:
                        chart_pattern = "Support Breakdown 📉"
                    elif curr_price > ema20 and ema20 > sma50:
                        chart_pattern = "Higher High Uptrend 📈"
                    else:
                        chart_pattern = "Consolidation / Base ⚖️"

                    avg_vol = float(volume.iloc[-15:-1].mean())
                    vol_ratio = float(volume.iloc[-1]) / avg_vol if avg_vol > 0 else 1.0

                    candle_range = curr_high - curr_low
                    upper_wick = curr_high - max(curr_price, curr_open)
                    upper_wick_ratio = (upper_wick / candle_range) if candle_range > 0 else 0

                    is_fake = (recent_change > 0.8 and vol_ratio < 0.75) or (upper_wick_ratio > 0.65 and recent_change > 0) or (rsi > 78 and vol_ratio < 0.9)
                    if hide_fake_pumps and is_fake and selected_mode != "1H_DOWN":
                        continue

                    sec_bullish = get_sec_bullish(industry)

                    score = macro_score
                    if selected_mode == "1H_DOWN":
                        if recent_change < 0:
                            score += 14
                        if rsi < 48:
                            score += 12
                        if not macd_bullish:
                            score += 10
                        if vol_ratio > 1.1:
                            score += 10
                        sl = round(curr_price + atr, 2)
                        tgt = round(min(curr_price * 0.988, curr_price - 1.8 * atr), 2)
                    else:
                        if curr_price > ema20:
                            score += 9
                        if macd_bullish:
                            score += 9
                        if vol_ratio > 1.1:
                            score += 11
                        if sec_bullish:
                            score += 8
                        if recent_change > 0:
                            score += 8
                        if not is_fake:
                            score += 6

                        if selected_mode == "1H_UP":
                            sl = round(curr_price - atr, 2)
                            tgt = round(max(curr_price * 1.012, curr_price + 1.8 * atr), 2)
                        elif selected_mode == "7D_UP":
                            sl = round(max(swing_low_10, curr_price - 1.5 * atr), 2)
                            tgt = round(max(curr_price * 1.055, curr_price + 2.5 * atr), 2)
                        else:
                            sl = round(max(sma50 * 0.97, curr_price - 2.2 * atr), 2)
                            tgt = round(max(curr_price * 1.20, curr_price + 4.0 * atr), 2)

                    prob_pct = min(max(int(score), 45), 94)

                    scored_results.append({
                        "_sort": prob_pct + (vol_ratio * 2),
                        "স্টক (NSE)": clean_name,
                        "সেক্টর": industry[:15],
                        "Entry (₹)": round(curr_price, 2),
                        "Stop Loss (₹)": sl,
                        "Target (₹)": tgt,
                        "Profit Prob.": f"{prob_pct}%",
                        "চার্ট প্যাটার্ন": chart_pattern,
                        "ভুয়া মুভ চেক": "⚠️ Fake Pump" if is_fake else "Genuine ✅",
                        "FII/DII ও অপশন OI": "Long Buildup 🟢" if recent_change > 0 and vol_ratio > 1.1 else ("Short Buildup 🔴" if recent_change < 0 and vol_ratio > 1.1 else "Neutral/Cover 🟡"),
                        "RSI & পরিবর্তন": f"RSI:{round(rsi,1)} ({round(recent_change,2)}%)"
                    })
                except Exception:
                    continue
        except Exception:
            pass

        progress_bar.progress((b_idx + 1) / total_batches)

    status_text.empty()
    progress_bar.empty()
    scored_results.sort(key=lambda x: x["_sort"], reverse=True)
    for item in scored_results:
        item.pop("_sort", None)
    return scored_results

if mode and has_active_access:
    with result_box:
        st.subheader(f"📊 ট্রেড প্ল্যান রেজাল্ট ({mode})")
        matched = run_fast_nifty500_screener(mode, scan_limit)
        if matched:
            st.success(f"ডিপ বিশ্লেষণ সম্পন্ন! সেরা {len(matched[:top_n])}টি স্টকের ট্রেড প্ল্যান:")
            st.dataframe(pd.DataFrame(matched[:top_n]), use_container_width=True)
        else:
            st.error("ডেটা লোড করা যায়নি। ইন্টারনেট সংযোগ চেক করে আবার চেষ্টা করুন।")
