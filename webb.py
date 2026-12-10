import json, urllib.request
import streamlit as st

st.set_page_config(page_title="NeoShield AI", layout="centered")
st.markdown('<meta name="google-site-verification" content="a85qFd4uO3SeFhWrvVKTFbNoj3eO6nTzik0-lxxthYI" />', unsafe_allow_html=True)
st.title("NeoShield AI")

API_NYCKEL = st.secrets.get("GROQ_API_KEY", "")
MODELL = "openai/gpt-oss-120b"
URL = "".join(["https://", "api.", "groq.", "com/openai/v1/chat/completions"])

if "messages" not in st.session_state:
    st.session_state.messages = [{"role": "system", "content": "Du är NeoShield AI. Svara alltid på naturlig och tydlig svenska."}]

for m in st.session_state.messages[1:]:
    with st.chat_message(m["role"]):
        st.markdown(m["content"])

if fraga := st.chat_input("Skriv till NeoShield AI..."):
    st.session_state.messages.append({"role": "user", "content": fraga})
    with st.chat_message("user"):
        st.markdown(fraga)

    with st.chat_message("assistant"):
        ruta = st.empty()
        ruta.markdown("Tänker...")
        data = json.dumps({"model": MODELL, "messages": st.session_state.messages}).encode("utf-8")
        req = urllib.request.Request(URL, data=data, headers={"Content-Type": "application/json", "Authorization": f"Bearer {API_NYCKEL}", "User-Agent": "NeoShieldAI"})
        try:
            with urllib.request.urlopen(req, timeout=30) as r:
                svar = json.loads(r.read().decode("utf-8"))["choices"][0]["message"]["content"]
                ruta.markdown(svar)
                st.session_state.messages.append({"role": "assistant", "content": svar})
        except Exception as e:
            ruta.error(f"Fel: {e}")
