"""Theme-aware presentation for native Streamlit controls and path diagrams."""

CSS = """
<style>
.stMainBlockContainer { max-width: 1050px; padding: 3.5rem clamp(1rem, 3vw, 2.5rem) 2rem; }
[data-testid="stSidebarContent"] { padding-top: .3rem; }
[data-testid="stSidebar"] [data-testid="stVerticalBlock"] { gap: .7rem; }
.stButton button[kind="primary"], .stFormSubmitButton button[kind="primary"] {
  background-color: #087a73; color: #fff; border-color: #087a73; font-weight: 600;
}
.stButton button[kind="primary"]:hover, .stFormSubmitButton button[kind="primary"]:hover {
  background-color: #06665f;
}
.brand { display:flex; align-items:center; gap:.7rem; padding-bottom:.6rem; }
.brand strong { font-size:1.15rem; letter-spacing:-.025em; }
.brand small { display:block; font-size:.83rem; opacity:.8; line-height:1.4; }
.brand svg { flex:none; color:white; background:#087a73; border-radius:12px; padding:8px; }
.stSidebar .brand { padding-top: .2rem; }
.stMainBlockContainer .stButton button[kind="secondary"] { justify-content:flex-start; text-align:left; }
.stMainBlockContainer [class*="st-key-home"] button { justify-content:flex-start; padding-inline:1rem; }
.stMainBlockContainer [class*="st-key-home"] button p { text-align:left; }
.stSidebar [data-testid="stRadio"] [role="radiogroup"] { gap:.35rem; }
.stSidebar [data-testid="stRadio"] label p { font-size:1rem; }
.stSidebar [data-testid="stRadio"] label:has(input:checked) p { color:var(--st-primary-color); font-weight:600; }
.stSidebar [data-testid="stRadio"] label { padding:.25rem 0; }
.st-key-navigation label { padding:.3rem 0; }
.st-key-navigation label:has(input:checked) p { font-weight: 650; color: var(--st-primary-color); }
.st-key-navigation label:has(input:checked) { background: #16b9a519; border-radius:9px; }
.st-key-navigation label { padding-left:.45rem; }
.st-key-navigation [role="radiogroup"] { gap:.15rem; }
.st-key-navigation label > div:first-child { width:0; min-width:0; border:0; visibility:hidden; }
.st-key-navigation label:focus-within { outline:2px solid #18a79d; }
.stChatMessage { border:1px solid var(--st-border-color, #71839a55); border-radius:16px; padding:1.15rem; }
.stChatMessage:has([data-testid="chatAvatarIcon-user"]) { background:var(--st-secondary-background-color); }
.stChatMessage [data-testid="stChatMessageContent"] { min-width:0; }
.stText, .stText div, .stText p, .stText pre { white-space:pre-wrap !important; overflow-wrap:anywhere; font-family:inherit; }
.stChatMessage .stText { font-size:1.03rem; line-height:1.65; }
.stChatInput { border-radius:16px; }
.stChatInput button { color:var(--st-primary-color); }
.answer-head, .status-line { display:flex; align-items:center; justify-content:space-between; gap:.5rem; flex-wrap:wrap; }
.answer-head strong { font-size:1.1rem; }
.good, .warn, .bad, .refs span { font-size:.83rem; font-weight:600; padding:.2rem .64rem; border-radius:1.2rem; }
.good { color:#008752; background:#16c48718; }
.warn { color:#ac6500; background:#edaf2521; }
.bad { color:#c63c4b; background:#ee4b5d19; }
.refs { display:flex; gap:.4rem; flex-wrap:wrap; padding-bottom:1rem; border-bottom:1px solid var(--st-border-color,#71839a55); }
.refs span { color:#186aba; background:#328bf31a; }
.path-map { display:flex; align-items:center; margin:1.4rem 0; }
.path-node { padding:1.2rem .45rem; flex:1 1 0; min-width:0; text-align:center;
  background:#4997ff1c; border:1.5px solid #5699f1; color:#215ca9; border-radius:15px; overflow-wrap:anywhere; }
.path-node strong { font-size:clamp(1rem, 1.65vw, 1.35rem); display:block; }
.path-node small { font-size:.95rem; display:block; margin-top:.18rem; }
.path-node.relay { background:#14bd8022; border-color:#1bad80; color:#067351; }
.path-edge { flex:0 1 26%; min-width:0; height:2px; background:#19b7aa; position:relative; color:#00796f; }
.path-edge::after { content:""; position:absolute; right:2px; top:50%; transform:translateY(-50%) rotate(45deg);
  width:10px; height:10px; border-right:2px solid #19b7aa; border-top:2px solid #19b7aa; }
.path-edge span { position:absolute; top:10px; left:0; width:100%; font-size:.7rem; font-weight:600; text-align:center; overflow-wrap:anywhere; }
.path-edge.negative { background:#df545c; color:#df545c; }
.path-edge.negative::after { border-color:#df545c; }
.st-key-suggestions button, [class*="st-key-home"] button { justify-content:flex-start; text-align:left; padding:.65rem .85rem; }
[class*="st-key-home"] button p { font-size:1rem; }
.st-key-suggestions button p { font-size:.88rem; }
.st-key-suggestions button { height:auto; }
.stApp:has([data-testid="stSidebar"]) .stMainBlockContainer { container-type:inline-size; }
@container (max-width:600px) {
  .path-map { flex-direction:column; gap:0; margin:0; }
  .path-node { width:100%; padding:.65rem; }
  .path-edge { flex:0 0 50px; width:2px; }
  .path-edge::after { right:-4px; top:auto; bottom:1px; transform:rotate(135deg); }
  .path-edge span { left:12px; width:42cqw; text-align:left; top:12px; }
}
@media (max-width:650px) {
  .stChatMessage { padding:.85rem; }
  .stMainBlockContainer { padding-inline:1rem; }
  .stChatMessage [data-testid="stChatMessageAvatar"] { display:none; }
}
</style>
"""
DARK = """
<style>
.good { color:#52e8a9; } .warn { color:#ffcd6c; } .bad { color:#ff929b; }
.refs span { color:#79baff; }
.path-node { color:#c0dcff; background:#1d3859; }
.path-node.relay { color:#96f3d6; background:#104b40; }
.path-edge { color:#6bded9; } .path-edge.negative { color:#ff929b; }
</style>
"""
BRAND = """
<div class="brand">
<svg viewBox="0 0 24 24" width="40" height="40" fill="none" stroke="currentColor" stroke-width="1.8" aria-hidden="true">
<circle cx="12" cy="5" r="2.7"/><circle cx="5" cy="19" r="2.7"/><circle cx="19" cy="19" r="2.7"/>
<path d="M12 8v4H5v4M12 12h7v4"/>
</svg>
<div><strong>TrueAlarm GraphRAG</strong><small>AI-Powered Technical Datasheet Assistant</small></div>
</div>
"""
