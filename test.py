display_labels = [
    f'{a.get("label","Asset") } (x{int(a.get("replicas",1))})'
    for a in st.session_state.assets
]
st.session_state.asset_sel = st.selectbox(
    "Select asset",
    options=list(range(len(st.session_state.assets))),
    format_func=lambda i: display_labels[i],
    key="asset_select"
)
