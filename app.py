from io import BytesIO
from editor import show_editor
from layers import LAYERS, design, train, predict

import streamlit as st
train_model = st.cache_resource(show_spinner='Learning garment panels...')(train)

from PIL import Image, ImageOps

from fabric import render, sample, silhouette

st.set_page_config(page_title="FabricFit | Design studio", layout="wide")
st.markdown("""
<style>
.block-container {max-width:1170px;padding-top:3.3rem}
h1 {font: normal 3.4rem Georgia,serif!important;letter-spacing:-.04em!important}
h1 em {color:#953D59}
.kicker {font-size:11px;font-weight:700;letter-spacing:.18em;color:#953D59}
</style>
<div class="kicker">DESIGN STUDIO</div>
<h1>Fabric<em>Fit</em></h1>
""", unsafe_allow_html=True)


from outfit import PARTS, MATERIALS, menswear, panels, waist, separate, guide, compose
from hashlib import sha256


@st.cache_data(max_entries=4, show_spinner=False)
def prepare(data, example, threshold, gap):
    if data is None:
        image = design(example)[0] if example in LAYERS else (menswear() if example == "Shirt & pants" else sample())
    else:
        with Image.open(BytesIO(data)) as source:
            if source.width*source.height > 20_000_000:
                raise ValueError
            source.thumbnail((960,1100))
            layer = ImageOps.exif_transpose(source).convert("RGBA")
            image = Image.new("RGB", layer.size, "white")
            image.paste(layer, mask=layer.getchannel("A"))
    mask = silhouette(image, threshold, gap)
    if mask is None:
        return image, None, None, None
    return image, mask, panels(image, mask, threshold, gap), waist(image,mask)


with st.sidebar:
    st.subheader("Your sketch")
    upload = st.file_uploader("Upload an outfit", type=["png","jpg","jpeg"],
                              label_visibility="collapsed")
    example = st.selectbox("Sample outfit", ["Shirt & pants","Dress",*LAYERS], disabled=bool(upload))
    layout = st.radio("Outfit type",["Basic",*LAYERS,"Manual only"],horizontal=True) if upload else example
    layered = layout in LAYERS
    figure = layered and bool(upload) and st.checkbox("Full figure with head and shoes")
    if layered:
        st.caption("Panel suggestions use synthetic training examples. Check sleeves, skin and accessories.")
        limits = st.slider("Shoulders to trouser hems (%)",0,100,(15,93) if figure else (0,100))
    
    with st.expander("Outline settings"):
        st.caption("Use dark closed outlines on white. Increase sensitivity for faint lines.")
        threshold = st.slider("Line sensitivity", 40, 245, 175)
        gap = st.slider("Close small gaps (px)", 0, 8, 2)

data = upload.getvalue() if upload else None
try:
    image, mask, labels, estimate = prepare(data, example, threshold, gap)
except (OSError, ValueError, Image.DecompressionBombError):
    st.error("Choose a readable PNG or JPEG up to 20 megapixels.")
    st.stop()
if mask is None:
    import numpy as np
    st.info("No closed panels detected. Use the photo brush or pencil, or adjust Outline settings.")
    layout,layered = "Manual only",False
    mask = Image.new("L",image.size,255)
    labels = np.zeros((image.height,image.width),dtype=np.int32)
    estimate = (42,46)

identity = sha256(data or example.encode()).hexdigest()[:16]+f"-{threshold}-{gap}-{layout}"
if st.session_state.get("source") != identity:
    st.session_state.update(source=identity, assignments={})
overrides = st.session_state.assignments
styles = []
names = ["Top / Shirt","Belt","Bottom / Pants or skirt",*PARTS[3:]]
defaults = [("Cotton","#429594"),("Leather","#995734"),("Denim","#30466D"),None,("Wool","#364968"),("Linen","#926649"),("Wool","#977048"),("Wool","#525E53"),("Silk","#A43751"),("Leather","#BA8741")]
if layered:
    defaults[0] = ("Plain","#F1ECE6")
    defaults[2] = ("Wool","#444B5C")
with st.sidebar:
    st.subheader("Fabric photos")
    photos = st.file_uploader("Add pictures", type=["jpg","jpeg","png"],
                              accept_multiple_files=True, key="swatches")
    st.caption("Take a close-up of fabric or upload a pattern. Pick Photo brush in the preview to paint by hand.")
    camera = st.camera_input("Photograph your fabric") if st.toggle("Use camera",key="camera_enabled") else None
    if camera:
        photos = [*photos,camera]
    library = {}
    for number, file in enumerate(photos,1):
        try:
            with Image.open(BytesIO(file.getvalue())) as photo:
                if photo.width*photo.height > 20_000_000:
                    raise ValueError
                photo.thumbnail((1200,1200))
                swatch = ImageOps.exif_transpose(photo).convert("RGBA")
            library[f"{number}. {file.name}"] = swatch
            st.image(swatch,width=90,caption=f"{number}. {file.name}")
        except (OSError,ValueError,Image.DecompressionBombError):
            st.warning("Use a PNG or JPEG up to 20 megapixels.")
    brush = None
    if library:
        brush = library[st.selectbox("Photo brush source",list(library))]
        st.caption("Choose a picture under each part. Use Plain to keep the original colors.")
    st.subheader("Style each part")
    styles = [None]*len(names)
    first = LAYERS.get(layout,0)
    for i in [first]+[n for n in range(len(names)) if n!=first]:
        name = names[i]
        if i==3:
            continue
        material,tone = defaults[i]
        with st.expander(name,expanded=i==first):
            enabled = st.checkbox("Apply to "+PARTS[i].lower(), True)
            color = st.color_picker(PARTS[i]+" color",tone)
            fabric = st.selectbox(PARTS[i]+" material",MATERIALS,index=MATERIALS.index(material))
            opacity = st.slider("Opacity",0,100,100,format="%d%%",key=f"opacity{i}")
            scale = st.slider("Texture size",60,200,100,5,format="%d%%",key=f"scale{i}")
            ruffles = 0 if i==1 else st.slider("Hem ruffles",0,100,0,key=f"ruffles{i}")
            photo = None
            repeat = True
            if library:
                chosen = st.selectbox(PARTS[i]+" picture",["No picture",*library])
                photo = library.get(chosen)
                if photo is not None:
                    repeat = st.checkbox("Repeat pattern",True,key=f"repeat{i}")
                    st.caption("Texture size scales repeats. Turn off repeat for one centered crop. Color fills transparent areas.")
            styles[i] = (fabric,color,opacity,scale,ruffles,photo,repeat) if enabled else None

st.caption("Uploaded sketch" if upload else "Sample outfit · "+example)
edit = st.toggle("Adjust waist and assign panels",value=layout=="Manual only")
with st.expander("Part boundaries",expanded=edit):
    bounds,follow = estimate,True
    if not layered and layout!="Manual only":
        bounds = st.slider("Belt edges · % from the top",0,100,estimate,key="waist"+identity)
        st.caption("Move both handles together for an outfit without a belt. Use 100 and 100 for a single top.")
        follow = st.checkbox("Follow enclosed seams", True)
    if edit:
        st.caption("Select panel numbers from the map below. Assign skin and hair to Uncolored.")
        selected = st.multiselect("Panel numbers",list(range(1,int(labels.max())+1)),key="ids"+identity)
        target = st.selectbox("Assign to",PARTS+["Automatic"])
        a,b = st.columns(2)
        if a.button("Assign panels",disabled=not selected):
            for n in selected:
                if target=="Automatic":
                    overrides.pop(n,None)
                else:
                    overrides[n] = PARTS.index(target)
        if b.button("Clear panel assignments"):
            overrides.clear()
    if overrides:
        st.caption("Manual assignments · "+", ".join(f"{n} → {PARTS[v]}" for n,v in sorted(overrides.items())))

groups,centers,cuts = separate(mask,labels,bounds,overrides,follow)
if layered or layout=="Manual only":
    if layered:
        groups = predict(labels,mask,train_model(layout),limits,figure)
    else:
        groups.fill(3)
    for number,part in overrides.items():
        groups[labels==number] = part
    cuts = ()
output = compose(image,mask,groups,styles,render)
used = [i for i in range(len(styles)) if i!=3 and ((groups==i) & (labels>0)).any()]
if not used:
    st.info("Assign panels or use the photo brush directly on the sketch.")
for j,i in enumerate(used):
    if j%3==0:
        columns = st.columns(3)
    col,name,style = columns[j%3],PARTS[i],styles[i]
    if style:
        col.markdown(f'<span style="color:{style[1]}">■</span> **{name}** · {style[0]} {style[1]}',unsafe_allow_html=True)
    else:
        col.write(name+" · Original")
before, after = st.columns(2)
with before.container(border=True):
    title = "PANEL MAP" if edit else "BEFORE &nbsp; / &nbsp; SKETCH"
    st.markdown(f'<div class="kicker">{title}</div>', unsafe_allow_html=True)
    st.image(guide(image,groups,labels,centers,cuts) if edit else image,width="stretch")
with after.container(border=True):
    st.markdown('<div class="kicker">AFTER &nbsp; / &nbsp; OUTFIT</div>',unsafe_allow_html=True)
    show_editor(output, image, sha256(data or example.encode()).hexdigest(),brush)
before.caption("Grouping uses closed seams and the selected outfit type. Check the panel map for sleeves, accessories and skin.")

