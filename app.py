from io import BytesIO
from editor import show_editor
from accounts import require_account
from layers import LAYERS, design, train, predict

import streamlit as st
train_model = st.cache_resource(show_spinner='Learning garment panels...')(train)

from PIL import Image, ImageOps

from fabric import render, sample, silhouette, BLENDS, ignore_frame, flatten_paper

st.set_page_config(page_title="FabricFit | Design studio", layout="wide")
drawing_session = require_account()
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


from outfit import dress_mask, connected_regions, PARTS, MATERIALS, menswear, panels, waist, separate, guide, compose
from hashlib import sha256


@st.cache_data(max_entries=4, show_spinner=False)
def prepare(data, example, threshold, gap, skirt_start=None, colored=False, exclude_skin=True):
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
    detection = ignore_frame(image if colored else flatten_paper(image), threshold) if data is not None else image
    if colored:
        from detect import dress_mask as illustration_mask
        mask = illustration_mask(detection, exclude_skin)
        # Recover pale interiors and open folds on line drawings.
        if mask is None or skirt_start is not None or image.convert("HSV").getchannel("S").getextrema()[1]<40:
            outline = silhouette(detection, threshold, gap)
            if mask is None:
                mask = outline
            elif outline is not None:
                from PIL import ImageChops
                mask = ImageChops.lighter(mask, outline)
    else:
        mask = silhouette(detection, threshold, gap)
    if skirt_start is not None:
        mask = dress_mask(detection, mask, threshold, gap, skirt_start)
    if mask is None:
        return image, None, None, None
    labels = panels(image, mask, threshold, min(gap,8))
    if colored:
        # Dark coloured fabric can fall entirely below the line threshold.
        import numpy as np
        regions = connected_regions(np.asarray(mask)>127)
        missing = np.bincount(regions[labels>0], minlength=int(regions.max())+1)==0
        missing[0] = False
        labels += np.cumsum(missing,dtype=np.int32)[regions] * missing[regions]
    return image, mask, labels, waist(image,mask)


with st.sidebar:
    st.subheader("Your sketch")
    upload = st.file_uploader("Upload an outfit", type=["png","jpg","jpeg"],
                              label_visibility="collapsed")
    colored = bool(upload) and st.checkbox("Coloured illustration",
        help="Use colour to find a centred outfit on plain paper. Warm fabric colours may be mistaken for skin.")
    exclude_skin = colored and st.checkbox("Exclude skin tones",True,
        help="Turn off for peach, beige or light brown clothing.")
    example = st.selectbox("Sample outfit", ["Shirt & pants","Dress",*LAYERS], disabled=bool(upload))
    layout = st.radio("Outfit type",["Basic",*LAYERS,"Manual only"],horizontal=True) if upload else example
    layered = layout in LAYERS
    figure = layered and bool(upload) and st.checkbox("Full figure with head and shoes")
    if layered:
        st.caption("Panel suggestions use synthetic training examples. Check sleeves, skin and accessories.")
        limits = st.slider("Shoulders to trouser hems (%)",0,100,(15,93) if figure else (0,100))
    
    one_piece = False
    skirt_start = None
    if not layered and layout!="Manual only":
        one_piece = st.checkbox("One-piece dress",not upload and example=="Dress",
                                help="Style the whole dress with the Top controls.")
        if one_piece and st.checkbox("Fill open skirt",True,
                                      help="For cropped hems and draped folds. Disable for a real slit."):
            skirt_start = st.slider("Start filling at (%)",0,95,15,
                                    help="Measured from the top of the dress. Move down to protect arm gaps.")
    with st.expander("Outline settings"):
        st.caption("Use dark closed outlines on white. Increase sensitivity for faint lines.")
        threshold = st.slider("Line sensitivity", 40, 245, 175)
        gap = st.slider("Close outline gaps (px)", 0, 20, 2,
                        help="Raise this if part of the dress stays uncolored.")

data = upload.getvalue() if upload else None
try:
    image, mask, labels, estimate = prepare(data, example, threshold, gap, skirt_start, colored, exclude_skin)
except (OSError, ValueError, Image.DecompressionBombError):
    st.error("Choose a readable PNG or JPEG up to 20 megapixels.")
    st.stop()
detected = mask is not None
if mask is None:
    import numpy as np
    if colored:
        st.warning("No garment found. Try cropping around the outfit or turn off Coloured illustration.")
    st.info("No closed panels detected. Use the Fabric pen or pencil, or adjust Outline settings.")
    layout,layered = "Manual only",False
    mask = Image.new("L",image.size,255)
    labels = np.zeros((image.height,image.width),dtype=np.int32)
    estimate = (42,46)

identity = sha256(data or example.encode()).hexdigest()[:16]+f"-{threshold}-{gap}-{layout}-{skirt_start}-{colored}-{exclude_skin}"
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
    st.caption("Upload a pattern or photograph fabric, then choose where to apply it.")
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
    pattern_controls = st.container()

with st.sidebar:
    st.subheader("Fabric pen")
    pen = st.selectbox("Pen fabric",[*MATERIALS,*library],index=MATERIALS.index("Silk"))
    if pen in library:
        brush = library[pen]
    else:
        tone = st.color_picker("Pen color","#953D59")
        brush = render(Image.new("RGB",(120,120),"white"),Image.new("L",(120,120),255),pen,tone,100,100,0)
st.caption("Uploaded sketch" if upload else "Sample outfit · "+example)
edit = st.toggle("Adjust waist and assign panels",value=layout=="Manual only")
with st.expander("Part boundaries",expanded=edit):
    bounds,follow = estimate,True
    if not layered and layout!="Manual only" and not one_piece:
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

if one_piece:
    bounds,follow = (100,100),True
groups,centers,cuts = separate(mask,labels,bounds,overrides,follow)
if layered or layout=="Manual only":
    if layered:
        groups = predict(labels,mask,train_model(layout),limits,figure)
    else:
        groups.fill(3)
    for number,part in overrides.items():
        groups[labels==number] = part
    cuts = ()
found = [i for i in range(len(names)) if i!=3 and ((groups==i) & (labels>0)).any()]
if library:
    with pattern_controls:
        pattern = st.selectbox("Fabric pattern", list(library), key="pattern_source")
        targets = {"Whole outfit": found}
        targets.update({names[i]: [i] for i in found})
        destination = st.selectbox("Apply to", list(targets), key="pattern_target")
        tiling = st.radio("Pattern layout", ["Repeat", "Single image"], horizontal=True)
        st.caption("Applies the picture at full opacity with Plain material. Adjust texture size under each part.")
        if st.button("Apply fabric", key="apply_pattern", type="primary",
                     width="stretch", disabled=not found):
            for i in targets[destination]:
                st.session_state[f"picture{i}"] = pattern
                st.session_state[f"enabled{i}"] = True
                st.session_state[f"material{i}"] = "Plain"
                st.session_state[f"opacity{i}"] = 100
                st.session_state[f"repeat{i}"] = tiling == "Repeat"
            st.success("Fabric applied to " + destination.lower() + ".")
        if not found:
            st.warning("No garment selected. Assign a panel or use the Fabric pen for an open outline.")
with st.sidebar:
    st.subheader("Style each part")
    st.caption("Found in your sketch: " + (", ".join(PARTS[i] for i in found) or "nothing yet"))
    styles = [None]*len(names)
    first = LAYERS.get(layout,0)
    for i in [first]+[n for n in range(len(names)) if n!=first]:
        name = names[i]
        if i not in found:
            continue
        material,tone = defaults[i]
        with st.expander(name,expanded=i==first):
            enabled = st.checkbox("Apply to "+PARTS[i].lower(), f"enabled{i}" not in st.session_state,key=f"enabled{i}")
            color = st.color_picker(PARTS[i]+" color",tone)
            fabric = st.selectbox(PARTS[i]+" material",MATERIALS,index=None if f"material{i}" in st.session_state else MATERIALS.index(material),key=f"material{i}")
            opacity = st.slider("Opacity",0,100,None if f"opacity{i}" in st.session_state else 100,format="%d%%",key=f"opacity{i}")
            scale = st.slider("Texture size",60,200,100,5,format="%d%%",key=f"scale{i}")
            ruffles = 0 if i==1 else st.slider("Hem ruffles",0,100,0,key=f"ruffles{i}")
            photo = None
            repeat = True
            if library:
                chosen = st.selectbox(PARTS[i]+" picture",["No picture",*library],key=f"picture{i}")
                photo = library.get(chosen)
                if photo is not None:
                    repeat = st.checkbox("Repeat pattern",f"repeat{i}" not in st.session_state,key=f"repeat{i}")
                    st.caption("Texture size scales repeats. Turn off repeat for one centered crop. Color fills transparent areas.")
            blend = None
            if photo is None and st.checkbox("Blend shades",key=f"blend{i}"):
                shades = [st.color_picker(PARTS[i]+" second shade","#E7A3B5",key=f"second{i}")]
                if st.checkbox("Add a third shade",key=f"third{i}"):
                    shades.append(st.color_picker(PARTS[i]+" third shade","#6E4A8E",key=f"shade3_{i}"))
                blend = (shades,st.selectbox(PARTS[i]+" blend direction",BLENDS,key=f"direction{i}"))
            styles[i] = (fabric,color,opacity,scale,ruffles,photo,repeat,blend) if enabled else None
output = compose(image,mask,groups,styles,render)
used = [i for i in range(len(styles)) if i!=3 and ((groups==i) & (labels>0)).any()]
if not used:
    st.info("Assign panels or use the Fabric pen directly on the sketch.")
for j,i in enumerate(used):
    if j%3==0:
        columns = st.columns(3)
    col,name,style = columns[j%3],PARTS[i],styles[i]
    if style:
        col.markdown(f'<span style="color:{style[1]}">■</span> **{name}** · {style[0]} {" + ".join([style[1], *(style[7][0] if style[7] else [])])}',unsafe_allow_html=True)
    else:
        col.write(name+" · Original")
before, after = st.columns(2)
with before.container(border=True):
    show_mask = detected and not edit and st.checkbox("Show detected area",help="Teal highlights the detected outline before styling.")
    title = "PANEL MAP" if edit else "BEFORE &nbsp; / &nbsp; SKETCH"
    if show_mask:
        title = "DETECTED AREA"
    st.markdown(f'<div class="kicker">{title}</div>', unsafe_allow_html=True)
    preview = guide(image,groups,labels,centers,cuts) if edit else image
    if show_mask:
        tint = Image.blend(image,Image.new("RGB",image.size,"#00b8aa"),.55)
        preview = Image.composite(tint,image,mask)
    st.image(preview,width="stretch")
with after.container(border=True):
    st.markdown('<div class="kicker">AFTER &nbsp; / &nbsp; OUTFIT</div>',unsafe_allow_html=True)
    show_editor(output, image, drawing_session + sha256(data or example.encode()).hexdigest(),brush)
before.caption("Grouping uses closed seams and the selected outfit type. Check the panel map for sleeves, accessories and skin.")

