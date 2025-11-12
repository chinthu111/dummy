# app/models/options.py
import streamlit as st

DEFAULT_TEMPLATES = [
    "Linux-ubuntu-20.04lts-v24.01.template",
    "Linux-ubuntu-22.04lts-v24.01.template",
    "SODENS-VYOS-1.5-v23.11.28.11.13.template",
]
DEFAULT_OSTYPES = ["linux", "windows", "bsd", "other"]

def get_template_options():
    if "template_options" not in st.session_state:
        st.session_state.template_options = list(DEFAULT_TEMPLATES)
    return st.session_state.template_options

def add_template_option(val: str):
    if not val:
        return
    opts = get_template_options()
    if val not in opts:
        opts.append(val)

def get_os_options():
    if "os_options" not in st.session_state:
        st.session_state.os_options = list(DEFAULT_OSTYPES)
    return st.session_state.os_options

def add_os_option(val: str):
    if not val:
        return
    opts = get_os_options()
    if val not in opts:
        opts.append(val)
