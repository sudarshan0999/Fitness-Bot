
import json, os, re, requests, time
from pathlib import Path
import streamlit as st

st.set_page_config(page_title="Fitness Chatbot (Ollama)", page_icon="💪", layout="wide")
st.title("💬 Fitness Chatbot — Ollama-powered (local)")

APP_DIR = Path(__file__).resolve().parent
DATA_DIR = APP_DIR / "data"

# ---- Load KB ----
with open(DATA_DIR/"exercises.json", "r", encoding="utf-8") as f:
    EXERCISES = json.load(f)
with open(DATA_DIR/"diets.json", "r", encoding="utf-8") as f:
    DIETS = json.load(f)
with open(DATA_DIR/"workouts.json", "r", encoding="utf-8") as f:
    WORKOUTS = json.load(f)

# ---- Settings sidebar ----
st.sidebar.subheader("⚙️ LLM Settings")
ollama_host = st.sidebar.text_input("Ollama host", value=os.getenv("OLLAMA_HOST", "http://localhost:11434"))
model = st.sidebar.text_input("Model", value="llama3.1")
temperature = st.sidebar.slider("Temperature", 0.0, 1.5, 0.2, 0.05)
max_tokens = st.sidebar.slider("Max tokens", 128, 2048, 600, 32)
if st.sidebar.button("Test connection"):
    try:
        r = requests.get(f"{ollama_host}/api/tags", timeout=3)
        if r.ok:
            st.sidebar.success("Ollama is reachable ✅")
        else:
            st.sidebar.error(f"Ollama responded with status {r.status_code}")
    except Exception as e:
        st.sidebar.error(f"Cannot reach Ollama: {e}")

st.sidebar.markdown("---")
st.sidebar.write("**Tips**")
st.sidebar.write("- Install Ollama → `https://ollama.com/download`")
st.sidebar.write("- Pull a model → `ollama pull llama3.1`")

# ---- Helpers ----
def calories_msj(sex, age, height_cm, weight_kg, activity="moderate"):
    sex = sex.lower().strip()
    if sex.startswith("m"):
        bmr = 10*weight_kg + 6.25*height_cm - 5*age + 5
    else:
        bmr = 10*weight_kg + 6.25*height_cm - 5*age - 161
    factors = {"sedentary":1.2,"light":1.375,"moderate":1.55,"active":1.725,"very":1.9}
    return round(bmr*factors.get(activity, 1.55))

def macro_targets(goal, weight_kg, calories):
    goal = goal.lower()
    if goal in ["muscle gain","bulk","gain"]:
        protein = 2.0 * weight_kg
        fat = 0.8 * weight_kg
    elif goal in ["weight loss","cut","fat loss"]:
        protein = 2.2 * weight_kg
        fat = 0.6 * weight_kg
    else:
        protein = 1.8 * weight_kg
        fat = 0.7 * weight_kg
    carbs = max(calories - protein*4 - fat*9, 0) / 4
    return {"protein_g": round(protein), "fat_g": round(fat), "carb_g": round(carbs)}

def best_match(query: str, collection: dict):
    # simple fuzzy: exact key or substring else token overlap
    q = query.lower()
    if q in collection: 
        return q, collection[q]
    # substring
    for k,v in collection.items():
        if k in q or q in k:
            return k, v
    # token overlap count
    tokens = set(re.findall(r"[a-zA-Z]+", q))
    best_k, best_v, best_score = None, None, 0
    for k,v in collection.items():
        kt = set(k.split())
        score = len(tokens & kt)
        if score > best_score:
            best_k, best_v, best_score = k, v, score
    return best_k, best_v

def build_context(query: str):
    # Decide which KB chunks are relevant
    q = query.lower()
    ctx = {}
    ex_k, ex_v = best_match(q, EXERCISES)
    if ex_v: ctx["exercise"] = ex_v
    if any(w in q for w in ["diet","meal","nutrition","eat","food","calorie deficit","surplus"]):
        di_k, di_v = best_match(q, DIETS)
        if di_v: ctx["diet"] = di_v
    if any(w in q for w in ["workout","routine","program","plan","split"]):
        wo_k, wo_v = best_match(q, WORKOUTS)
        if wo_v: ctx["workout"] = wo_v
    return ctx

SYSTEM_PROMPT = """You are a helpful fitness coach. Always be concise, practical, and safe.
If an answer depends on user specifics, state your assumption and continue.
When given JSON context, prefer it over world knowledge.
If you don't know, say so and suggest a close alternative.
Structure outputs with short sections and bullets. Include precautions for exercises.
"""

def call_ollama(messages):
    url = f"{ollama_host}/api/chat"
    payload = {
        "model": model,
        "messages": messages,
        "stream": True,
        "options": {"temperature": temperature}
    }
    try:
        with requests.post(url, json=payload, stream=True, timeout=60) as r:
            r.raise_for_status()
            full = ""
            for line in r.iter_lines():
                if not line: 
                    continue
                try:
                    data = json.loads(line.decode("utf-8"))
                except Exception:
                    continue
                delta = data.get("message", {}).get("content", "")
                full += delta
                yield delta
            # ensure final
            if not full:
                yield "I'm here, but the model returned no text."
    except Exception as e:
        yield f"(Local LLM not reachable or error: {e}. Using fallback template.)"

def deterministic_answer(query: str):
    # Fallback if Ollama not available
    q = query.lower()
    ctx = build_context(q)
    lines = []
    if "exercise" in ctx:
        ex = ctx["exercise"]
        lines.append(f"**{ex['name']}**")
        lines.append(ex["description"])
        if ex.get("steps"):
            lines.append("**Steps:**")
            for i,s in enumerate(ex["steps"],1):
                lines.append(f"{i}. {s}")
        if ex.get("benefits"):
            lines.append("**Benefits:** " + ", ".join(ex["benefits"]))
        if ex.get("precautions"):
            lines.append("**Precautions:** " + ", ".join(ex["precautions"]))
    elif any(w in q for w in ["diet","meal","nutrition"]):
        di_k, di_v = best_match(q, DIETS)
        if di_v:
            lines.append("**Diet Plan**")
            if di_v.get("overview"): lines.append(di_v["overview"])
            if di_v.get("guidelines"):
                lines.append("**Guidelines:**")
                lines += [f"- {g}" for g in di_v["guidelines"]]
            if di_v.get("sample_day"):
                lines.append("**Sample day:**")
                for meal, items in di_v["sample_day"].items():
                    lines.append(f"- {meal.title()}: {', '.join(items)}")
    elif any(w in q for w in ["workout","routine","program","plan","split"]):
        wo_k, wo_v = best_match(q, WORKOUTS)
        if wo_v:
            lines.append("**Workout Template**")
            if wo_v.get("overview"): lines.append(wo_v["overview"])
            for k,v in wo_v.items():
                if k=="overview": continue
                lines.append(f"- {k.title()}: " + ", ".join([f"{i['exercise']} {i['sets']}x{i['reps']}" for i in v]))

    else:
        # simple calorie pattern
        m = re.search(r"(male|female|m|f)?.*?(\\d{1,2})\\s*yo|age\\s*(\\d{1,2})", q)
        # skip complex; fallback message:
        lines.append("I can help with exercises, diets, workouts, calories/macros. Try: 'how to do romanian deadlift' or 'diet for muscle gain'.")
    return "\\n".join(lines)

# Chat state
if "history" not in st.session_state:
    st.session_state["history"] = [{"role":"assistant","content":"Hi! Ask me about exercises, diets, workouts, or calories/macros."}]

# Display history
for msg in st.session_state["history"]:
    with st.chat_message(msg["role"]):
        st.markdown(msg["content"])

# Chat input
if prompt := st.chat_input("Type your fitness question..."):
    st.session_state["history"].append({"role":"user","content":prompt})
    with st.chat_message("user"):
        st.markdown(prompt)

    # Build context and call LLM
    ctx = build_context(prompt)
    user_prompt = f"User question: {prompt}\\n\\nContext (JSON):\\n{json.dumps(ctx, ensure_ascii=False, indent=2)}\\n\\nRespond helpfully with sections and bullets."
    messages = [
        {"role":"system","content": SYSTEM_PROMPT},
        {"role":"user","content": user_prompt}
    ]

    with st.chat_message("assistant"):
        try_stream = st.checkbox("Stream from Ollama", value=True, help="Uncheck to use deterministic fallback")
        if try_stream:
            placeholder = st.empty()
            collected = ""
            for delta in call_ollama(messages):
                collected += delta
                placeholder.markdown(collected)
            final = collected.strip() if collected.strip() else deterministic_answer(prompt)
        else:
            final = deterministic_answer(prompt)
        st.session_state["history"].append({"role":"assistant","content":final})
        st.markdown(final)
