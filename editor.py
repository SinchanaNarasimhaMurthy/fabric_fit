from base64 import b64encode
from io import BytesIO
from pathlib import Path

import streamlit as st


def encode(image):
    buffer = BytesIO()
    image.save(buffer, format="PNG")
    return b64encode(buffer.getvalue()).decode("ascii")


def show_editor(image, original, source, brush=None):
    tile = ""
    if brush is not None:
        brush = brush.copy()
        brush.thumbnail((240,240))
        tile = encode(brush)
    editor = st.components.v2.component(
        "fabricfit_editor",
        html="""
        <div class="tools">
          <button id="print" aria-pressed="false" disabled>Fabric pen</button>
          <label>Weave size <input id="repeat" type="range" min="20" max="300" value="100"></label>
          <button id="pen" aria-pressed="true" title="Pencil">
            <svg viewBox="0 0 24 24"><path d="M3 21l5-1L21 7l-4-4L4 16zM14 6l4 4M4 16l4 4"/></svg>Pencil
          </button>
          <button id="fabric" aria-pressed="false" title="Reveal the original sketch">
            <svg viewBox="0 0 24 24"><path d="M3 15L15 3l7 7-11 11H9zM7 11l7 7M11 21h11"/></svg>Erase fabric
          </button>
          <button id="restore" aria-pressed="false">Restore fabric</button>
          <button id="erase" aria-pressed="false">Erase marks</button>
          <input id="ink" type="color" value="#332630" aria-label="Pencil color">
          <label>Size <input id="size" type="range" min="1" max="90" value="5"></label>
          <button id="undo">Undo</button><button id="redo">Redo</button>
          <button id="clear">Clear marks</button>
        </div>
        <p id="hint">Pick Fabric pen to paint with a material. Erase fabric reveals the original sketch.</p>
        <div class="stage"><img alt="Styled outfit"><canvas id="patch"></canvas><canvas id="drawing" aria-label="Draw on outfit"></canvas></div>
        <button id="save" disabled>Download preview</button>
        """,
        css="""
        .tools,button,label {display:flex;align-items:center;gap:6px}
        .tools {flex-wrap:wrap;margin:10px 0;font:14px system-ui}
        button {border:1px solid #dfcfd2;color:#422b35;background:white;border-radius:8px;
                padding:7px 9px;cursor:pointer;font:inherit}
        button[aria-pressed=true],#save {color:white;background:#953d59}
        button:disabled {opacity:.45;cursor:default}
        svg {width:17px;height:17px;stroke:currentColor;fill:none;stroke-width:1.8}
        input {cursor:pointer;accent-color:#953d59}
        #size {width:75px} #ink {width:32px;height:30px;padding:1px}
        p {font:13px system-ui;color:#65525c}
        .stage {position:relative} img {display:block;width:100%}
        canvas {position:absolute;inset:0;width:100%;height:100%;touch-action:none;cursor:crosshair}
        #save {width:100%;justify-content:center;margin-top:12px;font:16px system-ui}
        """,
        js=Path(__file__).with_name("editor.js").read_text(encoding="utf-8"),
    )
    editor(key="drawing_"+source, data=dict(source=source, width=image.width,
           height=image.height, png=encode(image), original=encode(original), tile=tile))
