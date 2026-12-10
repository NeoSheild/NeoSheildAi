import base64, json, mimetypes, os, re, threading, time, traceback, urllib.request, tkinter as tk
from tkinter import filedialog, messagebox

API_NYCKEL ="DIN_NYCKEL_HAR" 
MODELL_TEXT = "openai/gpt-oss-120b"
MODELL_BILD = "qwen/qwen3.8-27b"
GROQ_URL = "".join(["https://", "api.", "groq.", "com/openai/v1/chat/completions"])
MAPP = os.path.dirname(os.path.abspath(__file__))
HISTORIK_FIL = os.path.join(MAPP, "chatt_historik_moln.json")

SYSTEM_PROMPT = {
    "role": "system",
    "content": (
        "Du är NeoShield AI, en smart, varm och hjälpsam AI-assistent. "
        "Svara alltid på naturlig och tydlig svenska. "
        "VIKTIGT: Skriv vanlig, ren text utan markdown-tecken. Använd ALDRIG tecken som **, ##, ###, --- eller konstiga symboler."
    )
}

BG_HUVUD = "#131824"
BG_SIDO = "#1a2030"
BG_KORT = "#1e2638"
BG_INPUT = "#252f45"
ACCENT = "#38bdf8"
ACCENT_HOVER = "#0ea5e9"
TEXT_PRIMAR = "#f1f5f9"
TEXT_SEKUNDAR = "#94a3b8"
AI_FARG = "#34d399"
FEL_FARG = "#fb7185"

class RundKnapp(tk.Canvas):
    def __init__(self, parent, text, command, bg=ACCENT, hover_bg=ACCENT_HOVER, fg="#0f172a", width=160, height=42, radius=16, font=("Segoe UI", 11, "bold")):
        super().__init__(parent, width=width, height=height, bg=parent["bg"], highlightthickness=0, cursor="hand2")
        self.command, self.bg, self.hover_bg, self.fg, self.radius, self.text, self.font = command, bg, hover_bg, fg, radius, text, font
        self.disabled = False
        self.bind("<Configure>", lambda e: self.rita(self.bg))
        self.bind("<Enter>", lambda e: not self.disabled and self.rita(self.hover_bg))
        self.bind("<Leave>", lambda e: not self.disabled and self.rita(self.bg))
        self.bind("<Button-1>", lambda e: not self.disabled and self.command())

    def rita(self, color):
        self.delete("all")
        w, h, r = self.winfo_width() or int(self["width"]), self.winfo_height() or int(self["height"]), self.radius
        pts = [r, 0, w-r, 0, w, 0, w, r, w, h-r, w, h, w-r, h, r, h, 0, h, 0, h-r, 0, r, 0, 0]
        self.create_polygon(pts, smooth=True, fill=color, outline="")
        self.create_text(w/2, h/2, text=self.text, fill=self.fg, font=self.font)

    def set_state(self, state):
        self.disabled = (state == "disabled")
        self.rita("#334155" if self.disabled else self.bg)

class AIApp:
    def __init__(self, r):
        self.r = r
        r.title("NeoShield AI")
        r.geometry("1060x680")
        r.configure(bg=BG_HUVUD)
        r.minsize(820, 520)

        ico_vag = os.path.join(MAPP, "ikon.ico")
        if os.path.exists(ico_vag):
            try: r.iconbitmap(ico_vag)
            except Exception: pass

        self.tanker = False
        self.chattar = self.ladda_alla_chattar()
        self.aktiv_id = None
        self.vald_bild = None

        # === SIDOPANEL ===
        sido = tk.Frame(r, bg=BG_SIDO, width=260)
        sido.pack(side="left", fill="y")
        sido.pack_propagate(False)

        tk.Label(sido, text="NeoShield AI", font=("Segoe UI", 18, "bold"), bg=BG_SIDO, fg=ACCENT, pady=22).pack()

        ny_knapp = RundKnapp(sido, text="+ Ny chatt", command=self.ny_chatt, width=220, height=44, radius=18)
        ny_knapp.pack(padx=20, pady=(0, 18))

        tk.Label(sido, text="TIDIGARE SAMTAL", font=("Segoe UI", 9, "bold"), bg=BG_SIDO, fg=TEXT_SEKUNDAR, anchor="w").pack(fill="x", padx=22, pady=(0, 6))

        self.lista = tk.Listbox(sido, bg=BG_SIDO, fg=TEXT_PRIMAR, selectbackground=BG_INPUT, selectforeground=ACCENT, font=("Segoe UI", 12), bd=0, highlightthickness=0, activestyle="none")
        self.lista.pack(fill="both", expand=True, padx=18, pady=(0, 12))
        self.lista.bind("<<ListboxSelect>>", self.valj_chatt)

        radera_knapp = RundKnapp(sido, text="Radera chatt", command=self.radera_chatt, bg="#282232", hover_bg="#3b2638", fg=FEL_FARG, width=220, height=40, radius=16, font=("Segoe UI", 10, "bold"))
        radera_knapp.pack(padx=20, pady=(0, 20))

        # === HUVUDYTA ===
        huvud = tk.Frame(r, bg=BG_HUVUD)
        huvud.pack(side="right", fill="both", expand=True)

        top = tk.Frame(huvud, bg=BG_HUVUD, height=56)
        top.pack(fill="x", padx=28, pady=(14, 4))

        self.chatt_titel = tk.Label(top, text="Ny konversation", font=("Segoe UI", 16, "bold"), bg=BG_HUVUD, fg=TEXT_PRIMAR)
        self.chatt_titel.pack(side="left")

        self.status = tk.Label(top, text="Redo", font=("Segoe UI", 11, "bold"), bg=BG_HUVUD, fg=AI_FARG)
        self.status.pack(side="right")

        # Rundat chattkort
        kort_canvas = tk.Canvas(huvud, bg=BG_HUVUD, highlightthickness=0)
        kort_canvas.pack(fill="both", expand=True, padx=26, pady=8)

        self.chatt = tk.Text(kort_canvas, bg=BG_KORT, fg=TEXT_PRIMAR, font=("Segoe UI", 14), bd=0, padx=26, pady=22, wrap="word", state="disabled", spacing1=5, spacing2=5, spacing3=10)
        self.chatt.place(relx=0.015, rely=0.02, relwidth=0.97, relheight=0.96)

        def rita_kort(event=None):
            kort_canvas.delete("kort_bg")
            w, h, rad = kort_canvas.winfo_width(), kort_canvas.winfo_height(), 24
            pts = [rad, 0, w-rad, 0, w, 0, w, rad, w, h-rad, w, h, w-rad, h, rad, h, 0, h, 0, h-rad, 0, rad, 0, 0]
            kort_canvas.create_polygon(pts, smooth=True, fill=BG_KORT, tags="kort_bg")
            kort_canvas.tag_lower("kort_bg")
        kort_canvas.bind("<Configure>", rita_kort)

        self.chatt.tag_configure("du_namn", foreground=ACCENT, font=("Segoe UI", 14, "bold"))
        self.chatt.tag_configure("ai_namn", foreground=AI_FARG, font=("Segoe UI", 14, "bold"))
        self.chatt.tag_configure("bild_tagg", foreground="#fbbf24", font=("Segoe UI", 12, "italic"))
        self.chatt.tag_configure("fel", foreground=FEL_FARG, font=("Segoe UI", 14, "bold"))

        # Indikator för bifogad bild
        self.bild_rad = tk.Frame(huvud, bg=BG_HUVUD)
        self.bild_label = tk.Label(self.bild_rad, text="", font=("Segoe UI", 11, "bold"), bg=BG_HUVUD, fg="#fbbf24")
        self.bild_label.pack(side="left", padx=(30, 10))
        tk.Button(self.bild_rad, text="Ta bort bild", bg="#334155", fg="#f87171", font=("Segoe UI", 9, "bold"), bd=0, padx=10, pady=2, command=self.ta_bort_bild).pack(side="left")

        # Rundat skrivfält + Bildknapp + Skickaknapp
        botten = tk.Frame(huvud, bg=BG_HUVUD)
        botten.pack(fill="x", padx=26, pady=(6, 22))

        self.bild_btn = RundKnapp(botten, text="+ Bild", command=self.valj_bild, bg="#252f45", hover_bg="#334155", fg=ACCENT, width=88, height=54, radius=22, font=("Segoe UI", 11, "bold"))
        self.bild_btn.pack(side="left", padx=(0, 10))

        input_canvas = tk.Canvas(botten, bg=BG_HUVUD, height=54, highlightthickness=0)
        input_canvas.pack(side="left", fill="x", expand=True, padx=(0, 12))

        self.input_falt = tk.Entry(input_canvas, bg=BG_INPUT, fg="#ffffff", insertbackground="#ffffff", font=("Segoe UI", 13), bd=0)
        self.input_falt.place(relx=0.025, rely=0.16, relwidth=0.95, relheight=0.68)
        self.input_falt.bind("<Return>", lambda e: self.skicka())
        self.input_falt.focus()

        def rita_input(event=None):
            input_canvas.delete("inp_bg")
            w, h, rad = input_canvas.winfo_width(), input_canvas.winfo_height(), 22
            pts = [rad, 0, w-rad, 0, w, 0, w, rad, w, h-rad, w, h, w-rad, h, rad, h, 0, h, 0, h-rad, 0, rad, 0, 0]
            input_canvas.create_polygon(pts, smooth=True, fill=BG_INPUT, tags="inp_bg")
            input_canvas.tag_lower("inp_bg")
        input_canvas.bind("<Configure>", rita_input)

        self.skicka_btn = RundKnapp(botten, text="Skicka", command=self.skicka, width=105, height=54, radius=22, font=("Segoe UI", 12, "bold"))
        self.skicka_btn.pack(side="right")

        self.ny_chatt(spara=False)
    def rensa_tecken(self, text):
        text = re.sub(r"[*#_`~]+", "", text)
        text = re.sub(r"\n{3,}", "\n\n", text)
        return text.strip()

    def valj_bild(self):
        if self.tanker: return
        sokvag = filedialog.askopenfilename(title="Välj en bild", filetypes=[("Bilder", "*.png *.jpg *.jpeg *.webp *.bmp")])
        if sokvag:
            self.vald_bild = sokvag
            self.bild_label.configure(text=f"Bifogad bild: {os.path.basename(sokvag)}")
            self.bild_rad.pack(fill="x", before=self.skicka_btn.master, pady=(2, 0))

    def ta_bort_bild(self):
        self.vald_bild = None
        self.bild_rad.pack_forget()

    def koda_bild(self, sokvag):
        mime, _ = mimetypes.guess_type(sokvag)
        if not mime: mime = "image/jpeg"
        with open(sokvag, "rb") as f:
            b64 = base64.b64encode(f.read()).decode("utf-8")
        return f"data:{mime};base64,{b64}"

    def ladda_alla_chattar(self):
        if os.path.exists(HISTORIK_FIL):
            try:
                with open(HISTORIK_FIL, "r", encoding="utf-8") as f:
                    return json.load(f)
            except Exception:
                pass
        return {}

    def spara_alla_chattar(self):
        try:
            with open(HISTORIK_FIL, "w", encoding="utf-8") as f:
                json.dump(self.chattar, f, ensure_ascii=False, indent=2)
        except Exception:
            pass

    def uppdatera_lista(self):
        self.lista.delete(0, "end")
        self.chatt_ids = sorted(self.chattar.keys(), reverse=True)
        for cid in self.chatt_ids:
            self.lista.insert("end", f"  {self.chattar[cid]['titel']}")
        if self.aktiv_id in self.chatt_ids:
            idx = self.chatt_ids.index(self.aktiv_id)
            self.lista.selection_set(idx)

    def ny_chatt(self, spara=True):
        if self.tanker: return
        self.ta_bort_bild()
        cid = str(int(time.time() * 1000))
        self.chattar[cid] = {"titel": "Ny chatt", "messages": [SYSTEM_PROMPT.copy()]}
        self.aktiv_id = cid
        if spara: self.spara_alla_chattar()
        self.uppdatera_lista()
        self.ladda_chatt_vy(cid)

    def valj_chatt(self, event):
        if self.tanker: return
        val = self.lista.curselection()
        if not val: return
        cid = self.chatt_ids[val[0]]
        if cid != self.aktiv_id:
            self.ta_bort_bild()
            self.aktiv_id = cid
            self.ladda_chatt_vy(cid)

    def radera_chatt(self):
        if self.tanker or not self.aktiv_id: return
        if self.aktiv_id in self.chattar:
            del self.chattar[self.aktiv_id]
            self.spara_alla_chattar()
        if self.chattar:
            self.aktiv_id = sorted(self.chattar.keys(), reverse=True)[0]
            self.uppdatera_lista()
            self.ladda_chatt_vy(self.aktiv_id)
        else:
            self.ny_chatt(spara=False)

    def ladda_chatt_vy(self, cid):
        chatt_data = self.chattar[cid]
        self.chatt_titel.configure(text=chatt_data["titel"])
        self.chatt.configure(state="normal")
        self.chatt.delete("1.0", "end")
        self.chatt.configure(state="disabled")
        meddelanden = chatt_data["messages"][1:]
        if not meddelanden:
            self.skriv_chatt("NeoShield AI", "Hej! Skriv en fråga eller tryck på + Bild om du vill att jag ska titta på en bild.\n\n", "ai_namn")
        else:
            for m in meddelanden:
                if m["role"] == "user":
                    if m.get("bild_namn"):
                        self.skriv_chatt("Du", f"[Bild: {m['bild_namn']}]\n", "du_namn")
                        self.skriv_chatt("", f"{m['content']}\n\n")
                    else:
                        self.skriv_chatt("Du", f"{m['content']}\n\n", "du_namn")
                elif m["role"] == "assistant":
                    self.skriv_chatt("NeoShield AI", f"{m['content']}\n\n", "ai_namn")

    def skriv_chatt(self, avsandare, text, tagg=None):
        self.chatt.configure(state="normal")
        if avsandare: self.chatt.insert("end", f"{avsandare}\n", tagg)
        self.chatt.insert("end", text)
        self.chatt.see("end")
        self.chatt.configure(state="disabled")

    def skicka(self):
        if self.tanker: return
        fraga = self.input_falt.get().strip()
        bild_sokvag = self.vald_bild
        if not fraga and not bild_sokvag: return
        if not fraga and bild_sokvag:
            fraga = "Beskriv och hjälp mig med vad som visas på den här bilden."

        self.input_falt.delete(0, "end")
        self.ta_bort_bild()

        if bild_sokvag:
            self.skriv_chatt("Du", f"[Bild: {os.path.basename(bild_sokvag)}]\n", "du_namn")
            self.skriv_chatt("", f"{fraga}\n\n")
        else:
            self.skriv_chatt("Du", f"{fraga}\n\n", "du_namn")

        chatt_data = self.chattar[self.aktiv_id]
        if len(chatt_data["messages"]) == 1:
            ny_titel = fraga[:22] + ("..." if len(fraga) > 22 else "")
            chatt_data["titel"] = ny_titel
            self.chatt_titel.configure(text=ny_titel)
            self.uppdatera_lista()

        self.tanker = True
        self.skicka_btn.set_state("disabled")
        self.bild_btn.set_state("disabled")
        self.status.configure(text="Tänker...", fg="#facc15")
        threading.Thread(target=self.hamta_svar, args=(self.aktiv_id, fraga, bild_sokvag), daemon=True).start()

    def hamta_svar(self, cid, fraga, bild_sokvag):
        chatt_data = self.chattar[cid]
        sparat_msg = {"role": "user", "content": fraga}
        if bild_sokvag:
            sparat_msg["bild_namn"] = os.path.basename(bild_sokvag)
        chatt_data["messages"].append(sparat_msg)
        self.spara_alla_chattar()

        api_messages = []
        for idx, m in enumerate(chatt_data["messages"]):
            if idx == len(chatt_data["messages"]) - 1 and bild_sokvag:
                data_url = self.koda_bild(bild_sokvag)
                api_messages.append({
                    "role": "user",
                    "content": [
                        {"type": "text", "text": fraga},
                        {"type": "image_url", "image_url": {"url": data_url}}
                    ]
                })
            else:
                api_messages.append({"role": m["role"], "content": m["content"]})

        vald_modell = MODELL_BILD if bild_sokvag else MODELL_TEXT
        payload = {"model": vald_modell, "messages": api_messages}
        data = json.dumps(payload).encode("utf-8")
        req = urllib.request.Request(
            GROQ_URL,
            data=data,
            headers={
                "Content-Type": "application/json",
                "Authorization": f"Bearer {API_NYCKEL}",
                "User-Agent": "NeoShieldAI"
            }
        )

        try:
            with urllib.request.urlopen(req, timeout=45) as resp:
                res = json.loads(resp.read().decode("utf-8"))
                svar = self.rensa_tecken(res["choices"][0]["message"]["content"])
                chatt_data["messages"].append({"role": "assistant", "content": svar})
                self.spara_alla_chattar()
                if self.aktiv_id == cid:
                    self.r.after(0, lambda: self.skriv_chatt("NeoShield AI", f"{svar}\n\n", "ai_namn"))
        except urllib.error.HTTPError as e:
            chatt_data["messages"].pop()
            detalj = ""
            try: detalj = e.read().decode("utf-8")[:120]
            except Exception: pass
            self.r.after(0, lambda: self.skriv_chatt("Fel", f"API-fel ({e.code}): {detalj}\n\n", "fel"))
        except Exception as e:
            chatt_data["messages"].pop()
            self.r.after(0, lambda: self.skriv_chatt("Fel", f"Kunde inte nå servern: {e}\n\n", "fel"))
        finally:
            self.r.after(0, self.aterstall)

    def aterstall(self):
        self.tanker = False
        self.skicka_btn.set_state("normal")
        self.bild_btn.set_state("normal")
        self.status.configure(text="Redo", fg=AI_FARG)

if __name__ == "__main__":
    try:
        root = tk.Tk(); AIApp(root); root.mainloop()
    except Exception:
        err = tk.Tk(); err.withdraw(); messagebox.showerror("Fel", traceback.format_exc())
