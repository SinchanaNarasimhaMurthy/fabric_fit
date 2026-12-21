export default function({parentElement, data}) {
  const get = selector => parentElement.querySelector(selector);
  const canvas = get('#drawing'), photo = get('img'), save = get('#save');
  const patch = get('#patch'), original = new Image();
  const ink = canvas.getContext('2d'), fabric = patch.getContext('2d');
  let pattern = null;
  patch.width = data.width;
  patch.height = data.height;
  const key = 'fabricfit-marks-v1-' + data.source;
  canvas.width = data.width;
  canvas.height = data.height;
  save.disabled = true;
  const ready = () => {
    if (original.naturalWidth && photo.naturalWidth && original.complete && photo.complete) {
      pattern = fabric.createPattern(original, 'no-repeat');
      refresh();

    }
  };
  original.onload = photo.onload = ready;
  original.src = 'data:image/png;base64,' + data.original;
  photo.src = 'data:image/png;base64,' + data.png;
  let history = [], future = [], active = null;
  try { history = JSON.parse(sessionStorage.getItem(key) || '[]'); } catch {}
  const prints = new Map();
  if (!Array.isArray(history)) {
    const {tiles,strokes} = history;
    history = strokes.map(s=>typeof s.tile==='number' ? {...s,tile:tiles[s.tile]} : s);
  }
  function texture(url, size) {
    const id = url + ':' + size;
    if (prints.has(id)) return prints.get(id);
    prints.set(id,null);
    const src = new Image();
    src.onload = () => {
      const tile = document.createElement('canvas');
      const scale = size / Math.max(src.width,src.height);
      tile.width = Math.max(1,Math.round(src.width*scale));
      tile.height = Math.max(1,Math.round(src.height*scale));
      tile.getContext('2d').drawImage(src,0,0,tile.width,tile.height);
      const layer = document.createElement('canvas');
      layer.width = data.width;
      layer.height = data.height;
      const c = layer.getContext('2d');
      c.drawImage(original,0,0);
      c.globalCompositeOperation = 'multiply';
      c.fillStyle = c.createPattern(tile,'repeat');
      c.fillRect(0,0,data.width,data.height);
      prints.set(id,ink.createPattern(layer,'no-repeat'));
      refresh();
    };
    src.src = 'data:image/png;base64,' + url;
  }
  get('#print').disabled = !data.tile;
  if (data.tile) get('#hint').textContent = 'Select Fabric pen and drag to paint the material, including any area that was missed. Erase marks removes it.';
  function paint(stroke, i) {
    const fill = stroke.tool === 'print' ? texture(stroke.tile,stroke.repeat) : stroke.color;
    if (!fill) return;
    const p = stroke.points[i];
    const onFabric = stroke.tool === 'fabric' || stroke.tool === 'restore';
    const ctx = onFabric ? fabric : ink;
    ctx.globalCompositeOperation = stroke.erase || stroke.tool === 'restore' || stroke.tool === 'erase' ? 'destination-out' : 'source-over';
    ctx.lineCap = 'round';
    ctx.lineWidth = stroke.size;
    ctx.strokeStyle = ctx.fillStyle = onFabric ? pattern : fill;
    ctx.beginPath();
    if (i === 0) {
      ctx.arc(...p, stroke.size/2, 0, Math.PI*2);
      ctx.fill();
    } else {
      ctx.moveTo(...stroke.points[i-1]);
      ctx.lineTo(...p);
      ctx.stroke();
    }
  }
  function refresh() {
    ink.clearRect(0,0,canvas.width,canvas.height);
    fabric.clearRect(0,0,canvas.width,canvas.height);
    for (const s of history) {
      if (s.clear) ink.clearRect(0,0,canvas.width,canvas.height);
      else s.points.forEach((_,i) => paint(s,i));
    }
    get('#undo').disabled = !history.length;
    get('#redo').disabled = !future.length;
    get('#clear').disabled = !history.slice(history.findLastIndex(s => s.clear)+1).some(s => !s.tool || ['pen','print'].includes(s.tool));
    if (active) active.points.forEach((_,i) => paint(active,i));
    save.disabled = !pattern || [...prints.values()].includes(null);
    try {
      const tiles = [...new Set(history.filter(s=>s.tile).map(s=>s.tile))];
      const strokes = history.map(s=>s.tile ? {...s,tile:tiles.indexOf(s.tile)} : s);
      sessionStorage.setItem(key,JSON.stringify({tiles,strokes}));
    } catch { get('#hint').textContent = 'Drawing storage full. Download before changing settings.'; }
  }
  const tools = ['pen','fabric','restore','erase','print'];
  let selected = tools.find(t => get('#'+t).getAttribute('aria-pressed')==='true') || 'pen';
  function tool(name) {
    selected = name;
    for (const t of tools) get('#'+t).setAttribute('aria-pressed',String(t===name));
  }
  if (selected==='print' && !data.tile) tool('pen');
  for (const name of tools) get('#'+name).onclick = () => tool(name);
  get('#ink').oninput = () => tool('pen');
  get('#undo').onclick = () => { future.push(history.pop()); refresh(); };
  get('#redo').onclick = () => { history.push(future.pop()); refresh(); };
  get('#clear').onclick = () => { history.push({clear:true}); future=[]; refresh(); };
  function add(e) {
    if (!active || e.pointerId !== active.id) return;
    const rect = canvas.getBoundingClientRect();
    active.points.push([Math.round((e.clientX-rect.left)*canvas.width/rect.width),
                        Math.round((e.clientY-rect.top)*canvas.height/rect.height)]);
    paint(active,active.points.length-1);
  }
  canvas.onpointerdown = e => {
    if (!pattern || active || e.button !== 0) return;
    canvas.setPointerCapture(e.pointerId);
    active = {id:e.pointerId, tool:selected,
              size:+get('#size').value,color:get('#ink').value,points:[]};
    if (selected === 'print') {
      active.tile = data.tile;
      active.repeat = +get('#repeat').value;
    }
    add(e);
  };
  canvas.onpointermove = add;
  canvas.onlostpointercapture = e => {
    if (!active || e.pointerId !== active.id) return;
    history.push(active);
    active=null;
    future=[];
    refresh();
  };
  save.onclick = () => {
    const out = document.createElement('canvas');
    out.width=canvas.width;
    out.height=canvas.height;
    const c = out.getContext('2d');
    c.drawImage(photo,0,0);
    c.drawImage(patch,0,0);
    c.drawImage(canvas,0,0);
    const link = document.createElement('a');
    link.download='FabricFit-outfit.png';
    link.href=out.toDataURL('image/png');
    link.click();
  };
  return () => { original.onload = photo.onload = null; };
}
