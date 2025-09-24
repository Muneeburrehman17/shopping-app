# smart_shopping_ai.py
import streamlit as st
import pandas as pd
import matplotlib.pyplot as plt
import datetime
import re

# Optional imports (openai, speechrecognition)
try:
    import speech_recognition as sr
except Exception:
    sr = None

try:
    import openai
except Exception:
    openai = None

# ---------- Helper functions ----------
def detect_category(item_name):
    """Simple keyword-based category detection"""
    s = item_name.lower()
    mapping = {
        "food": ["rice","bread","milk","egg","vegetable","fruit","chicken","meat","dal","grocery","tea","coffee"],
        "clothes": ["shirt","pant","jeans","dress","t-shirt","saree","shoes","jacket"],
        "electronics": ["phone","mobile","charger","earphone","laptop","camera","tv","printer","speaker"],
        "transport": ["fuel","petrol","diesel","bus","taxi","uber","ticket","train"],
        "household": ["detergent","soap","shampoo","cleaner","toilet","pan","cookware"],
    }
    for cat, keys in mapping.items():
        for k in keys:
            if k in s:
                return cat.capitalize()
    return "Other"

def extract_price(text):
    """Try to extract a number (price) from text. Returns None if not found."""
    # find numbers like 1000 or 1,000 or 1.5k or 2k etc.
    # handle 'k' shorthand
    text = text.replace(",", "")
    # look for patterns with k (e.g., 2k -> 2000)
    k_match = re.search(r"(\d+(?:\.\d+)?)\s*[kK]\b", text)
    if k_match:
        try:
            return int(float(k_match.group(1)) * 1000)
        except:
            pass
    # simple integer/float match
    num_match = re.search(r"\b(\d{2,7}(?:\.\d+)?)\b", text)  # at least 2 digits to avoid years/dates
    if num_match:
        try:
            val = float(num_match.group(1))
            return int(val)
        except:
            return None
    return None

def get_ai_advice(openai_key, data_records):
    """If OpenAI is configured, ask for short budget tips (in Urdu)."""
    if openai is None or not openai_key:
        return None
    try:
        openai.api_key = openai_key
        prompt = (
            "You are a helpful financial assistant. "
            f"Here is a user's recent shopping data (list of items with category and price):\n{data_records}\n"
            "Provide 5 short, practical budget-saving tips in simple Urdu. Keep each tip short (1-2 sentences)."
        )
        # using the older completions if available, otherwise try Chat Completions
        if hasattr(openai, "ChatCompletion"):
            resp = openai.ChatCompletion.create(
                model="gpt-3.5-turbo",
                messages=[{"role":"user","content":prompt}],
                max_tokens=200,
                temperature=0.6
            )
            text = resp.choices[0].message.content.strip()
        else:
            resp = openai.Completion.create(
                engine="text-davinci-003",
                prompt=prompt,
                max_tokens=200,
                temperature=0.6
            )
            text = resp.choices[0].text.strip()
        return text
    except Exception as e:
        return f"AI Error: {e}"

# ---------- Streamlit UI ----------
st.set_page_config(page_title="🛒 Smart Shopping & AI Budget Advisor", layout="centered")
st.title("🛒 Smart Shopping & Expense Tracker — Voice + AI")

st.markdown("""
**Features:** Voice input for item name, auto-detect category & price from your speech/text, visualize spending, and get AI budget tips (optional OpenAI).
""")

# ----- Session data storage -----
if "data" not in st.session_state:
    st.session_state.data = pd.DataFrame(columns=["Date", "Item", "Category", "Price"])

# ----- OPENAI key (optional) -----
st.sidebar.header("Settings")
openai_key = st.sidebar.text_input("OpenAI API Key (optional)", type="password")
show_raw = st.sidebar.checkbox("Show raw session data", value=False)

# ----- Voice input area -----
col1, col2 = st.columns([2,1])
with col1:
    st.subheader("Add Item (Type or Voice)")
    item_input = st.text_input("Item name (e.g., 'Rice 200')", "")
with col2:
    if sr is None:
        st.write("🎤 Voice: *speech_recognition not installed*")
    else:
        if st.button("🎙️ Record Voice"):
            recognizer = sr.Recognizer()
            try:
                with sr.Microphone() as source:
                    st.info("Listening... Please speak clearly (max ~6 sec).")
                    audio = recognizer.listen(source, timeout=6, phrase_time_limit=6)
                recognized = recognizer.recognize_google(audio)
                st.success(f"You said: {recognized}")
                item_input = recognized  # set local variable only; we will use below
            except Exception as e:
                st.error(f"Voice error: {e}")
                recognized = ""

# If user typed or recorded something, try to parse price/category
if item_input:
    parsed_price = extract_price(item_input)
    suggested_category = detect_category(item_input)
else:
    parsed_price = None
    suggested_category = "Other"

# ----- Manual controls for category/price -----
st.subheader("Confirm Item Details")
colA, colB, colC = st.columns([4,2,2])
with colA:
    final_item = st.text_input("Item", value=item_input)
with colB:
    final_category = st.selectbox("Category", ["Food","Clothes","Electronics","Transport","Household","Other"], index=0 if suggested_category=="Food" else (1 if suggested_category=="Clothes" else (2 if suggested_category=="Electronics" else (3 if suggested_category=="Transport" else (4 if suggested_category=="Household" else 5)))))
with colC:
    if parsed_price:
        final_price = st.number_input("Price", value=parsed_price, step=1)
    else:
        final_price = st.number_input("Price", value=0, step=1)

# Date
date = st.date_input("Date", datetime.date.today())

# Add item button
if st.button("➕ Add to Shopping List"):
    if not final_item.strip():
        st.warning("Please enter an item name.")
    else:
        new = pd.DataFrame([{
            "Date": date.strftime("%Y-%m-%d"),
            "Item": final_item.strip(),
            "Category": final_category,
            "Price": int(final_price)
        }])
        st.session_state.data = pd.concat([st.session_state.data, new], ignore_index=True)
        st.success("Item added ✅")

# ----- Show data and controls -----
if not st.session_state.data.empty:
    st.subheader("📋 Shopping List")
    st.dataframe(st.session_state.data)

    # Total and metrics
    total = st.session_state.data["Price"].sum()
    st.metric("Total Spending", f"{total} PKR")

    # Category-wise plot
    st.subheader("📊 Category-wise Spending")
    cat_sum = st.session_state.data.groupby("Category")["Price"].sum().sort_values(ascending=False)
    fig, ax = plt.subplots(figsize=(6,3))
    cat_sum.plot(kind="bar", ax=ax, color="tab:orange")
    ax.set_ylabel("PKR")
    st.pyplot(fig)

    # Recent N entries
    st.subheader("🕒 Recent Entries")
    st.table(st.session_state.data.tail(5))

    # Export CSV
    csv = st.session_state.data.to_csv(index=False).encode('utf-8')
    st.download_button("⬇️ Download CSV", csv, "shopping_data.csv", "text/csv")

    # AI Budget Advisor (button)
    st.subheader("🤖 Budget Advisor (AI)")
    if st.button("Get AI Budget Advice"):
        # If OpenAI key present, call API; else use rule-based tips
        if openai_key and openai is not None:
            with st.spinner("Getting AI tips..."):
                advice = get_ai_advice(openai_key, st.session_state.data.to_dict(orient="records"))
                st.info(advice)
        else:
            # Simple rule-based advice in Urdu (fallback)
            tips = []
            if total > 5000:
                tips.append("⚠️ Aapka total kharcha zyada ho gaya hai — zaroori cheezein pehle kharido aur luxury delay karo.")
            else:
                tips.append("✅ Aap theek budget mein ho. Continue saving!")
            # category-specific tips
            if "Food" in cat_sum.index and cat_sum["Food"] > total*0.4:
                tips.append("🍲 Food kharch zyada hai — ghar par cooking zyada kijiye.")
            if "Electronics" in cat_sum.index and cat_sum["Electronics"] > total*0.3:
                tips.append("💻 Electronics par kharch kam kijiye ya EMI consider kijiye.")
            st.info("\n".join(tips))

# Show raw data toggle
if show_raw:
    st.subheader("Raw session data")
    st.write(st.session_state.data)

# Footer
st.markdown("---")
st.markdown("Built with ❤️ — Voice parsing, auto-category & optional OpenAI-based advice.")
