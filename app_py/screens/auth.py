"""Authentication screen (Log in / Sign up)."""
import tkinter as tk
from theme import C, FONTS, make_button, make_card, make_header


def build_auth(container, app, mode: str = "login") -> tk.Frame:
    frame = tk.Frame(container, bg=C["bg"])
    is_signup = tk.BooleanVar(value=(mode == "signup"))

    header_title = tk.StringVar(value="Creează cont" if is_signup.get() else "Log in")

    bar = make_header(frame, "", on_back=app.go_back)
    for w in bar.winfo_children():
        if isinstance(w, tk.Label):
            w.configure(textvariable=header_title)

    body = tk.Frame(frame, bg=C["bg"], padx=24, pady=24)
    body.pack(fill="both", expand=True)

    wrapper = tk.Frame(body, bg=C["bg"], width=420)
    wrapper.pack(pady=30)

    card = make_card(wrapper, padx=22, pady=20)
    card.pack(fill="x")

    tk.Label(card, text="Nume / organizație", bg=C["white"], fg=C["dark"], font=FONTS["bold"]).pack(anchor="w")
    name_entry = tk.Entry(card, font=FONTS["body"], relief="solid", bd=1)
    name_entry.insert(0, "Crucea Roșie – Filiala Timiș")
    name_entry.pack(fill="x", ipady=7, pady=(4, 14))

    tk.Label(card, text="Parolă", bg=C["white"], fg=C["dark"], font=FONTS["bold"]).pack(anchor="w")
    pw_entry = tk.Entry(card, font=FONTS["body"], show="•", relief="solid", bd=1)
    pw_entry.insert(0, "demo1234")
    pw_entry.pack(fill="x", ipady=7, pady=(4, 4))

    btn_text = tk.StringVar(value="Sign up" if is_signup.get() else "Log in")
    toggle_text = tk.StringVar(
        value="Ai deja cont? Log in" if is_signup.get() else "Nu ai cont? Sign up"
    )

    def submit():
        app.state.user = {"name": name_entry.get().strip() or "Organizație Demo"}
        target = "Plans" if is_signup.get() else "Dashboard"
        app.reset_to(target)

    action_btn = make_button(wrapper, "", command=submit)
    action_btn.configure(textvariable=btn_text)
    action_btn.pack(fill="x", pady=(16, 10))

    toggle_lbl = tk.Label(
        wrapper,
        textvariable=toggle_text,
        bg=C["bg"],
        fg=C["dark"],
        font=FONTS["bold"],
        cursor="hand2",
    )
    toggle_lbl.pack()

    def toggle_mode(_e=None):
        val = not is_signup.get()
        is_signup.set(val)
        header_title.set("Creează cont" if val else "Log in")
        btn_text.set("Sign up" if val else "Log in")
        toggle_text.set("Ai deja cont? Log in" if val else "Nu ai cont? Sign up")

    toggle_lbl.bind("<Button-1>", toggle_mode)
    return frame
