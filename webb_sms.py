import base64, hashlib, io, json, time, urllib.request
import streamlit as st
from PIL import Image

st.set_page_config(page_title="NeoSheildSMS", layout="wide")

st.markdown("""
<style>
    .stApp { background-color: #060b19; color: #f1f5f9; border: 2px solid #ef4444; }
    [data-testid="stSidebar"] { background-color: #111215; border-right: 2px solid #ef4444; }
    .stTextInput input, .stChatInput textarea {
        background-color: #0f172a !important;
        color: #ffffff !important;
        border: 1px solid #ef4444 !important;
    }
    [data-testid="stChatMessage"] {
        background-color: #0a1124;
        border: 1px solid #ef4444;
        border-radius: 10px;
        padding: 10px;
    }
</style>
""", unsafe_allow_html=True)

FIREBASE_URL = "".join(["https://", "neosheildsms-default-rtdb.", "europe-west1.", "firebasedatabase.app"])
FALLBACK_URL = "".join(["https://", "neosheildsms-default-rtdb.", "firebaseio.com"])
GROQ_NYCKEL = st.secrets.get("GROQ_API_KEY", "")
GROQ_URL = "".join(["https://", "api.", "groq.", "com/openai/v1/chat/completions"])
AI_MODELL = "openai/gpt-oss-120b"

def hash_losen(losen):
    return hashlib.sha256(losen.encode("utf-8")).hexdigest()

def api_anrop(path, method="GET", data=None):
    for bas_url in (FIREBASE_URL, FALLBACK_URL):
        url = f"{bas_url}{path}"
        body = json.dumps(data).encode("utf-8") if data is not None else None
        req = urllib.request.Request(url, data=body, method=method, headers={"Content-Type": "application/json"})
        try:
            with urllib.request.urlopen(req, timeout=8) as resp:
                raw = resp.read().decode("utf-8")
                return json.loads(raw) if raw else None
        except Exception:
            continue
    return "FEL"

def bild_till_b64(fil):
    img = Image.open(fil)
    img.thumbnail((420, 420))
    if img.mode in ("RGBA", "P"): img = img.convert("RGB")
    buf = io.BytesIO()
    img.save(buf, format="JPEG", quality=75)
    return base64.b64encode(buf.getvalue()).decode("utf-8")

if "user" not in st.session_state: st.session_state.user = None
if "aktiv_typ" not in st.session_state: st.session_state.aktiv_typ = "ai"
if "aktiv_id" not in st.session_state: st.session_state.aktiv_id = "ai"
if "aktiv_titel" not in st.session_state: st.session_state.aktiv_titel = "NeoShield AI"
if "ai_msgs" not in st.session_state:
    st.session_state.ai_msgs = [{"role": "system", "content": "Du är NeoShield AI i NeoSheildSMS. Svara alltid på naturlig och tydlig svenska."}]
if not st.session_state.user:
    st.title("NeoSheildSMS")
    st.caption("Logga in med samma konto som i appen eller skapa ett nytt")
    u_in = st.text_input("Användarnamn").strip().lower()
    p_in = st.text_input("Lösenord", type="password").strip()
    c1, c2 = st.columns(2)
    if c1.button("Logga in", use_container_width=True):
        konto = api_anrop(f"/konton/{u_in}.json")
        if isinstance(konto, dict) and konto.get("losenord") == hash_losen(p_in):
            st.session_state.user = u_in
            st.rerun()
        else:
            st.error("Fel användarnamn eller lösenord.")
    if c2.button("Skapa konto", use_container_width=True):
        if len(u_in) >= 3 and u_in.isalnum() and len(p_in) >= 4:
            if api_anrop(f"/konton/{u_in}.json") is None:
                api_anrop(f"/konton/{u_in}.json", "PUT", {"losenord": hash_losen(p_in), "skapad": time.strftime("%Y-%m-%d")})
                st.session_state.user = u_in
                st.rerun()
            else:
                st.error("Användarnamnet är upptaget.")
        else:
            st.error("Minst 3 tecken i användarnamn och 4 i lösenord.")
    st.stop()

me = st.session_state.user

with st.sidebar:
    st.title("NeoSheildSMS")
    st.success(f"Konto: @{me}")
    if st.button("NeoShield AI", use_container_width=True):
        st.session_state.aktiv_typ, st.session_state.aktiv_id, st.session_state.aktiv_titel = "ai", "ai", "NeoShield AI"
        st.rerun()

    with st.expander("+ Adda vän"):
        ny_van = st.text_input("Användarnamn", key="add_v").strip().lower().lstrip("@")
        if st.button("Lägg till") and ny_van and ny_van != me:
            if isinstance(api_anrop(f"/konton/{ny_van}.json"), dict):
                api_anrop(f"/vanner/{me}/{ny_van}.json", "PUT", True)
                api_anrop(f"/vanner/{ny_van}/{me}.json", "PUT", True)
                st.rerun()
            else:
                st.error("Kontot finns inte.")

    moln_vanner = api_anrop(f"/vanner/{me}.json")
    vanner = sorted(moln_vanner.keys()) if isinstance(moln_vanner, dict) else []

    with st.expander("+ Ny grupp"):
        gnamn = st.text_input("Gruppnamn", key="grp_n").strip()
        valda = st.multiselect("Välj vänner", vanner)
        if st.button("Skapa grupp") and gnamn and valda:
            gid = f"grp_{int(time.time() * 1000)}"
            api_anrop(f"/grupper/{gid}.json", "PUT", {"namn": gnamn, "medlemmar": [me] + valda})
            st.rerun()

    st.subheader("Vänner")
    for v in vanner:
        if st.button(f"@{v}", key=f"v_{v}", use_container_width=True):
            st.session_state.aktiv_typ, st.session_state.aktiv_id, st.session_state.aktiv_titel = "dm", "_".join(sorted([me, v])), f"@{v}"
            st.rerun()

    st.subheader("Grupper")
    moln_grupper = api_anrop("/grupper.json")
    if isinstance(moln_grupper, dict):
        for gid, ginfo in moln_grupper.items():
            if isinstance(ginfo, dict) and me in ginfo.get("medlemmar", []):
                if st.button(f"# {ginfo['namn']}", key=f"g_{gid}", use_container_width=True):
                    st.session_state.aktiv_typ, st.session_state.aktiv_id, st.session_state.aktiv_titel = "grupp", gid, f"# {ginfo['namn']}"
                    st.rerun()

    st.divider()
    if st.button("Uppdatera chatt", use_container_width=True): st.rerun()
    if st.button("Logga ut", use_container_width=True):
        st.session_state.user = None
        st.rerun()

st.header(st.session_state.aktiv_titel)

if st.session_state.aktiv_typ == "ai":
    for m in st.session_state.ai_msgs[1:]:
        with st.chat_message(m["role"]): st.markdown(m["content"])
    if fraga := st.chat_input("Fråga NeoShield AI..."):
        st.session_state.ai_msgs.append({"role": "user", "content": fraga})
        with st.chat_message("user"): st.markdown(fraga)
        with st.chat_message("assistant"):
            req = urllib.request.Request(GROQ_URL, data=json.dumps({"model": AI_MODELL, "messages": st.session_state.ai_msgs}).encode("utf-8"), headers={"Content-Type": "application/json", "Authorization": f"Bearer {GROQ_NYCKEL}", "User-Agent": "NeoShieldAI"})
            try:
                with urllib.request.urlopen(req, timeout=30) as r:
                    svar = json.loads(r.read().decode("utf-8"))["choices"][0]["message"]["content"]
                    st.markdown(svar)
                    st.session_state.ai_msgs.append({"role": "assistant", "content": svar})
            except Exception as e:
                st.error(f"AI-fel: {e}")
else:
    path = f"/dm/{st.session_state.aktiv_id}.json" if st.session_state.aktiv_typ == "dm" else f"/grupp_msg/{st.session_state.aktiv_id}.json"
    msgs = api_anrop(path)
    if isinstance(msgs, dict):
        for _, m in msgs.items():
            with st.chat_message("user" if m.get("avsandare") == me else "assistant"):
                st.caption(f"@{m.get('avsandare')} • {m.get('tid')}")
                if m.get("text"): st.markdown(m["text"])
                if m.get("bild"): st.image(base64.b64decode(m["bild"]), width=280)

    with st.expander("Kamera / Bifoga bild"):
        tab1, tab2 = st.tabs(["Ta kort (Kamera)", "Ladda upp bild"])
        cam_bild = tab1.camera_input("Ta en bild")
        up_bild = tab2.file_uploader("Välj bild", type=["png", "jpg", "jpeg", "webp"])
        vald_fil = cam_bild or up_bild

    if text := st.chat_input("Skriv ett meddelande..."):
        b64 = bild_till_b64(vald_fil) if vald_fil else ""
        api_anrop(path, "POST", {"avsandare": me, "text": text, "tid": time.strftime("%H:%M"), "bild": b64})
        st.rerun()
