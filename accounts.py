"""Local accounts for the FabricFit prototype."""
from contextlib import closing
from hashlib import scrypt
from pathlib import Path
import hmac
import re
import secrets
import sqlite3
import time

import streamlit as st

DB = Path(__file__).resolve().parent / ".fabricfit" / "accounts.sqlite3"


def password_hash(password, salt):
    return scrypt(password.encode("utf-8"), salt=salt, n=2**15, r=8, p=3,
                  dklen=32, maxmem=64*1024*1024)


def authenticate(name, password, register=False):
    username = name.strip().lower()
    DB.parent.mkdir(exist_ok=True)
    with closing(sqlite3.connect(DB)) as db, db:
        db.execute("""CREATE TABLE IF NOT EXISTS accounts (
            username TEXT PRIMARY KEY, salt BLOB NOT NULL, digest BLOB NOT NULL
        )""")
        if register:
            if not re.fullmatch(r"[a-z0-9._-]{3,32}", username):
                return "Use 3 to 32 letters, numbers, dots, underscores or hyphens."
            if len(password) < 12 or not password.strip():
                return "Choose a password with at least 12 characters."
            salt = secrets.token_bytes(16)
            try:
                db.execute("INSERT INTO accounts VALUES (?, ?, ?)",
                           (username, salt, password_hash(password, salt)))
            except sqlite3.IntegrityError:
                return "That username is taken. Sign in or choose another."
        else:
            row = db.execute("SELECT salt, digest FROM accounts WHERE username = ?",
                             (username,)).fetchone()
            candidate = password_hash(password, row[0] if row else bytes(16))
            if not row or not hmac.compare_digest(candidate, row[1]):
                return "Incorrect username or password."
    return None


def sign_out():
    st.session_state.clear()


def require_account():
    if st.session_state.get("account"):
        with st.sidebar:
            st.text("Signed in as " + st.session_state.account)
            st.button("Sign out", key="logout", on_click=sign_out, width="stretch")
        return st.session_state.drawing_session

    st.markdown("""
    <style>
    .block-container {max-width:970px;padding-top:clamp(3rem,10vh,8rem)}
    .brand {font:52px Georgia,serif;letter-spacing:-2px;color:#332630}
    .brand em {color:#953d59}
    .eyebrow {letter-spacing:.2em;font-size:11px;font-weight:700;color:#953d59}
    </style>""", unsafe_allow_html=True)
    left, right = st.columns([1,1], gap="large", vertical_alignment="center")
    with left:
        st.markdown('<div class="eyebrow">DESIGN STUDIO</div>'
                    '<div class="brand">Fabric<em>Fit</em></div>', unsafe_allow_html=True)
        st.write("Explore fabrics, colours and patterns on your own sketches.")
        st.image(str(Path(__file__).with_name("tailoring-tools.png")), width="stretch")
    with right:
        mode = st.radio("Account", ["Sign in", "Create account"], horizontal=True,
                        label_visibility="collapsed", key="access_mode")
        new = mode == "Create account"
        with st.form("register" if new else "login", clear_on_submit=True):
            st.subheader("Create your account" if new else "Welcome back")
            name = st.text_input("Username", max_chars=32, autocomplete="username")
            password = st.text_input("Password", type="password", max_chars=256,
                                     autocomplete="new-password" if new else "current-password")
            if new:
                st.caption("Use at least 12 characters.")
                repeat = st.text_input("Confirm password", type="password",
                                       max_chars=256, autocomplete="new-password")
            submitted = st.form_submit_button(mode, type="primary", width="stretch")
        st.caption("Accounts are local to this installation. Download your design before signing out.")
        if submitted:
            if time.time() < st.session_state.get("retry_at", 0):
                st.error("Please wait a few seconds before trying again.")
            elif new and password != repeat:
                st.error("The passwords do not match.")
            else:
                try:
                    error = authenticate(name,password,new)
                except (OSError, sqlite3.Error):
                    st.error("Cannot access local accounts. Check the project folder permissions.")
                    st.stop()
                if error:
                    if not new:
                        failures = st.session_state.get("failures", 0)+1
                        st.session_state.failures = failures
                        if failures >= 5:
                            st.session_state.retry_at = time.time()+30
                    st.error(error)
                else:
                    st.session_state.account = name.strip().lower()
                    st.session_state.drawing_session = secrets.token_hex(16)
                    st.session_state.failures = 0
                    st.rerun()
    st.stop()

