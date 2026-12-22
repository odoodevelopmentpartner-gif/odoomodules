(function () {
    const id = Number(document.body.dataset.id);
    const nodes = [...document.querySelectorAll('.stage [data-key]')];
    const items = new Map(nodes.map((n) => [n, JSON.parse(n.dataset.item)]));
    const $ = (s) => document.getElementById(s);
    const colors = {};
    let current = null, dirty = false;

    function draw(node) {
        const item = items.get(node);
        Object.assign(node.style, {
            left: item.x + 'px', top: item.y + 'px', width: item.w + 'px', height: item.h + 'px',
            opacity: item.hidden ? 0.2 : 1,
        });
        if (item.kind === 'text' || item.kind === 'head') {
            Object.assign(node.style, {color: item.color, fontSize: item.size + 'px', lineHeight: item.h + 'px'});
        } else if (item.kind === 'block' || item.kind === 'sign') {
            Object.assign(node.style, {color: item.color, fontSize: item.size + 'px', lineHeight: item.size + 3 + 'px'});
        } else if (item.kind === 'photo') {
            const img = node.querySelector('img');
            Object.assign(img.style, {width: item.w - 4 + 'px', height: item.h - 4 + 'px', objectFit: 'cover'});
        }
    }

    function select(node) {
        if (current) current.classList.remove('sel');
        current = node;
        node.classList.add('sel');
        const item = items.get(node);
        $('props').style.display = 'block';
        $('hint').textContent = node.dataset.key;
        for (const key of ['color', 'size', 'w', 'h']) $('p-' + key).value = item[key];
        $('p-hidden').checked = item.hidden;
    }

    function change(values) {
        Object.assign(items.get(current), values);
        dirty = true;
        draw(current);
    }

    for (const node of nodes) {
        node.addEventListener('pointerdown', (start) => {
            start.preventDefault();
            select(node);
            document.activeElement.blur();
            const {x, y} = items.get(node);
            const card = node.closest('.id-card');
            const scale = card.getBoundingClientRect().width / card.offsetWidth;
            node.setPointerCapture(start.pointerId);
            node.onpointermove = (e) => change({
                x: Math.round(x + (e.clientX - start.clientX) / scale),
                y: Math.round(y + (e.clientY - start.clientY) / scale),
            });
            node.onpointerup = node.onpointercancel = () => (node.onpointermove = null);
        });
    }

    document.addEventListener('keydown', (e) => {
        const step = {ArrowLeft: [-1, 0], ArrowRight: [1, 0], ArrowUp: [0, -1], ArrowDown: [0, 1]}[e.key];
        if (!current || !step || e.target.matches('input, select')) return;
        e.preventDefault();
        const item = items.get(current);
        change({x: item.x + step[0], y: item.y + step[1]});
    });
    for (const key of ['color', 'size', 'w', 'h']) {
        $('p-' + key).onchange = (e) => change({[key]: key === 'color' ? e.target.value : Number(e.target.value)});
    }
    $('p-hidden').onchange = (e) => change({hidden: e.target.checked});
    document.querySelectorAll('[data-color]').forEach((input) => {
        input.onchange = () => { colors[input.dataset.color] = input.value; dirty = true; };
    });

    async function save(extra) {
        const layout = {};
        items.forEach((item, node) => (layout[node.dataset.key] = item));
        const response = await fetch('/id_card/studio/save', {
            method: 'POST',
            headers: {'Content-Type': 'application/json'},
            body: JSON.stringify({jsonrpc: '2.0', method: 'call',
                params: {design_id: id, items: layout, colors, ...extra}}),
        });
        const data = await response.json();
        if (data.result) {
            dirty = false;
            if (extra.new_design) {
                location.href = '/id_card/studio/' + data.result;
            } else {
                location.reload();
            }
        } else {
            $('hint').textContent = 'Not saved. Check your access and try again.';
        }
    }

    const add = (kind) => save({add_item: {kind, side: $('side').value, value: $('text').value}});
    $('add-text').onclick = () => add('text');
    $('add-shape').onclick = () => add('shape');
    $('delete').onclick = () => {
        if (!current || !/^(b_)?c_/.test(current.dataset.key)) return;
        items.delete(current);
        current.remove();
        current = null;
        dirty = true;
        $('props').style.display = 'none';
    };
    $('bg').onchange = (e) => {
        const reader = new FileReader();
        reader.onload = () => { colors.background = reader.result.split(',')[1]; save({}); };
        if (e.target.files[0]) reader.readAsDataURL(e.target.files[0]);
    };
    $('bg-clear').onclick = () => { colors.background = ''; save({}); };
    $('copy').onclick = () => save({new_design: 'copy'});
    $('blank').onclick = () => save({new_design: 'blank'});
    $('save').onclick = () => save({});
    $('add').onchange = (e) => save({add_field: e.target.value});
    $('reset').onclick = () => { $('reset').textContent = 'Click again to reset'; $('reset').onclick = () => save({reset: true}); };
    window.onbeforeunload = () => (dirty ? true : undefined);
})();
