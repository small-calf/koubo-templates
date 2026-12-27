/* 口播剪辑模板库 · 首页脚本
   模板数据来自 templates.js（由 build.py 从 ../templates.json 生成），
   页面上的模板信息全部读自 window.KOUBO_TEMPLATES，不在页面里另写一份。 */
(function () {
  'use strict';

  const data = window.KOUBO_TEMPLATES;
  const COPY_LABEL = '复制指令';
  const VIDEO_TOKEN = '<视频路径>';
  const TEXT_TOKEN = '<文案路径>';
  const PACKS = [['rhythm', '转场节奏'], ['motion', '动效文字'], ['sound', '声音']];
  const SVG_NS = 'http://www.w3.org/2000/svg';
  const MAP = { x0: 64, y0: 36, x1: 452, y1: 408 };   // 地图绘图区（viewBox 480×456 里的坐标）

  const byId = (id) => document.getElementById(id);
  const clamp01 = (v) => Math.min(1, Math.max(0, Number(v) || 0));

  function el(tag, className, text) {
    const node = document.createElement(tag);
    if (className) node.className = className;
    if (text !== undefined && text !== null) node.textContent = text;
    return node;
  }

  function svg(tag, attrs, text) {
    const node = document.createElementNS(SVG_NS, tag);
    Object.keys(attrs || {}).forEach((key) => node.setAttribute(key, String(attrs[key])));
    if (text !== undefined && text !== null) node.textContent = text;
    return node;
  }

  function toList(value) {
    if (Array.isArray(value)) {
      return value.filter((item) => typeof item === 'string' && item.trim() !== '');
    }
    if (typeof value === 'string' && value.trim() !== '') return [value.trim()];
    return [];
  }

  // 把 prompt 里的 {repo} {name} {video} {text} 换成实际值
  function fill(template, values) {
    return String(template || '').replace(/\{(repo|name|video|text)\}/g, (match, key) =>
      Object.prototype.hasOwnProperty.call(values, key) && values[key] != null ? values[key] : match);
  }

  function promptValues(tpl) {
    return { repo: data.repo, name: tpl.name, video: VIDEO_TOKEN, text: TEXT_TOKEN };
  }

  async function copyText(text) {
    if (navigator.clipboard && window.isSecureContext) {
      try {
        await navigator.clipboard.writeText(text);
        return true;
      } catch (err) {
        // 继续走下面的兜底
      }
    }
    const area = document.createElement('textarea');
    area.value = text;
    area.setAttribute('readonly', '');
    area.style.position = 'fixed';
    area.style.top = '0';
    area.style.left = '-9999px';
    document.body.appendChild(area);
    const previous = document.activeElement;
    area.select();
    area.setSelectionRange(0, area.value.length);
    let ok = false;
    try {
      ok = document.execCommand('copy');
    } catch (err) {
      ok = false;
    }
    area.remove();
    if (previous && typeof previous.focus === 'function') previous.focus();
    return ok;
  }

  // 新版数据：每套都要有 id / previews / pack / map
  function isCurrent(tpl) {
    return Boolean(tpl) && typeof tpl.id === 'string' && Array.isArray(tpl.previews) &&
      Boolean(tpl.pack) && typeof tpl.pack === 'object' &&
      Array.isArray(tpl.map) && tpl.map.length === 2;
  }

  // ---------------------------------------------------------------- 选中状态
  const tabs = [];    // [{ id, tpl, tab, panel }]
  const dots = [];    // [{ id, node }]
  let selected = '';

  function select(id, focusTab) {
    if (!id || id === selected) return;
    const current = tabs.filter((item) => item.id === id)[0];
    if (!current) return;
    selected = id;
    tabs.forEach((item) => {
      const on = item.id === id;
      item.tab.setAttribute('aria-selected', on ? 'true' : 'false');
      item.tab.tabIndex = on ? 0 : -1;
      item.panel.hidden = !on;
    });
    dots.forEach((item) => item.node.setAttribute('aria-pressed', item.id === id ? 'true' : 'false'));
    byId('map-current').textContent = current.tpl.id + ' ' + current.tpl.name + (current.tpl.frame ? ' · ' + current.tpl.frame : '');
    if (focusTab) current.tab.focus();
  }

  // ---------------------------------------------------------------- 地图
  function buildMap(templates) {
    const root = byId('map-svg');
    const w = MAP.x1 - MAP.x0;
    const h = MAP.y1 - MAP.y0;
    const px = (v) => MAP.x0 + clamp01(v) * w;
    const py = (v) => MAP.y1 - clamp01(v) * h;

    root.appendChild(svg('rect', { x: MAP.x0, y: MAP.y0, width: w, height: h, rx: 10, class: 'map__plot' }));
    [0.25, 0.5, 0.75].forEach((v) => {
      const cls = v === 0.5 ? 'map__grid map__grid--mid' : 'map__grid';
      root.appendChild(svg('line', { x1: px(v), y1: MAP.y0, x2: px(v), y2: MAP.y1, class: cls }));
      root.appendChild(svg('line', { x1: MAP.x0, y1: py(v), x2: MAP.x1, y2: py(v), class: cls }));
    });
    root.appendChild(svg('line', { x1: MAP.x0, y1: MAP.y1, x2: MAP.x1 + 10, y2: MAP.y1, class: 'map__axis' }));
    root.appendChild(svg('path', { d: 'M' + (MAP.x1 + 20) + ' ' + MAP.y1 + 'l-10 -5v10z', class: 'map__axis' }));
    root.appendChild(svg('line', { x1: MAP.x0, y1: MAP.y1, x2: MAP.x0, y2: MAP.y0 - 10, class: 'map__axis' }));
    root.appendChild(svg('path', { d: 'M' + MAP.x0 + ' ' + (MAP.y0 - 20) + 'l-5 10h10z', class: 'map__axis' }));
    root.appendChild(svg('text', { x: MAP.x0, y: MAP.y1 + 28, class: 'map__label', 'text-anchor': 'start' }, '理性'));
    root.appendChild(svg('text', { x: MAP.x1, y: MAP.y1 + 28, class: 'map__label', 'text-anchor': 'end' }, '感性'));
    root.appendChild(svg('text', { x: MAP.x0 - 14, y: MAP.y0 + 6, class: 'map__label', 'text-anchor': 'end' }, '花哨'));
    root.appendChild(svg('text', { x: MAP.x0 - 14, y: MAP.y1, class: 'map__label', 'text-anchor': 'end' }, '克制'));

    templates.forEach((tpl) => {
      const cx = px(tpl.map[0]);
      const cy = py(tpl.map[1]);
      const onLeft = clamp01(tpl.map[0]) > 0.7;      // 靠右的点，名字写在左边，免得出框
      const node = svg('g', {
        class: 'map__dot',
        role: 'button',
        tabindex: '0',
        'data-id': tpl.id,
        'aria-pressed': 'false',
        'aria-label': tpl.id + ' ' + tpl.name + (tpl.frame ? '：' + tpl.frame : '')
      });
      node.appendChild(svg('circle', { cx: cx, cy: cy, r: 28, class: 'map__hit' }));
      node.appendChild(svg('circle', { cx: cx, cy: cy, r: 26, class: 'map__focus' }));
      node.appendChild(svg('circle', { cx: cx, cy: cy, r: 20, class: 'map__ring' }));
      node.appendChild(svg('circle', { cx: cx, cy: cy, r: 14, class: 'map__fill', fill: tpl.color || '' }));
      node.appendChild(svg('text', { x: cx, y: cy + 5, class: 'map__id', 'text-anchor': 'middle' }, tpl.id));
      node.appendChild(svg('text', {
        x: onLeft ? cx - 26 : cx + 26,
        y: cy + 5,
        class: 'map__name',
        'text-anchor': onLeft ? 'end' : 'start'
      }, tpl.name));
      node.addEventListener('click', () => select(tpl.id));
      node.addEventListener('keydown', (event) => {
        if (event.key !== 'Enter' && event.key !== ' ' && event.key !== 'Spacebar') return;
        event.preventDefault();
        select(tpl.id);
      });
      dots.push({ id: tpl.id, node: node });
      root.appendChild(node);
    });
  }

  function createLegendItem(tpl) {
    const item = el('li');
    const dot = el('span', 'legend__dot');
    dot.style.background = tpl.color || '';
    item.appendChild(dot);
    item.appendChild(el('span', 'legend__id', tpl.id));
    item.appendChild(el('span', 'legend__name', tpl.name));
    item.appendChild(el('span', 'legend__frame', tpl.frame || ''));
    return item;
  }

  // ---------------------------------------------------------------- 图集
  function toShots(tpl) {
    return (Array.isArray(tpl.previews) ? tpl.previews : [])
      .filter((src) => typeof src === 'string' && src.trim() !== '')
      .map((src) => src.trim());
  }

  function createGallery(tpl) {
    const figure = el('figure', 'preview');
    const placeholder = el('div', 'preview__ph');
    placeholder.appendChild(el('span', 'preview__icon'));
    placeholder.appendChild(el('span', 'preview__label', '预览图待补'));
    figure.appendChild(placeholder);

    const main = el('div', 'preview__main');
    const link = el('a', 'preview__link');
    link.target = '_blank';
    link.rel = 'noopener';
    const img = el('img', 'preview__img');
    img.decoding = 'async';
    link.appendChild(img);
    main.appendChild(link);
    figure.appendChild(main);

    const cap = el('figcaption', 'preview__cap');
    figure.appendChild(cap);

    const shots = toShots(tpl);
    if (!shots.length) {
      figure.classList.add('is-missing');
      cap.hidden = true;
      return figure;
    }

    const buttons = [];
    function show(i) {
      const alt = tpl.name + ' 预览图 ' + (i + 1) + '（共 ' + shots.length + ' 张）';
      img.alt = alt;
      link.href = shots[i];
      link.title = '打开原图';
      link.setAttribute('aria-label', '打开原图：' + alt);
      cap.textContent = (i + 1) + ' / ' + shots.length;
      buttons.forEach((button, k) => button.setAttribute('aria-pressed', k === i ? 'true' : 'false'));
      img.src = shots[i];
    }
    // 先挂好 load / error，再设 src，避免出现破图图标
    img.addEventListener('load', () => figure.classList.remove('is-missing'));
    img.addEventListener('error', () => figure.classList.add('is-missing'));

    if (shots.length > 1) {
      const thumbs = el('div', 'preview__thumbs');
      thumbs.setAttribute('role', 'group');
      thumbs.setAttribute('aria-label', tpl.name + ' 的预览图');
      shots.forEach((src, i) => {
        const name = '预览图 ' + (i + 1);
        const button = el('button', 'preview__thumb');
        button.type = 'button';
        button.title = name;
        button.setAttribute('aria-label', name);
        const thumb = el('img');
        thumb.alt = '';
        thumb.loading = 'lazy';
        thumb.decoding = 'async';
        thumb.addEventListener('error', () => {
          thumb.remove();
          button.classList.add('is-empty');
        });
        thumb.src = src;
        button.appendChild(thumb);
        button.addEventListener('click', () => show(i));
        button.addEventListener('keydown', (event) => {
          if (event.key !== 'ArrowLeft' && event.key !== 'ArrowRight') return;
          event.preventDefault();
          const next = (i + (event.key === 'ArrowRight' ? 1 : shots.length - 1)) % shots.length;
          buttons[next].focus();
          show(next);
        });
        buttons.push(button);
        thumbs.appendChild(button);
      });
      figure.appendChild(thumbs);
    }
    show(0);
    return figure;
  }

  // ---------------------------------------------------------------- 面板
  function createRow(label, content) {
    const row = el('div', 'row');
    row.appendChild(el('dt', null, label));
    const dd = el('dd');
    dd.appendChild(content);
    row.appendChild(dd);
    return row;
  }

  function createBullets(value, muted) {
    const list = el('ul', muted ? 'list list--no' : 'list');
    list.setAttribute('role', 'list');
    toList(value).forEach((item) => list.appendChild(el('li', null, item)));
    return list;
  }

  function createChips(value) {
    const box = el('span', 'chips');
    toList(value).forEach((item) => box.appendChild(el('span', 'chip', item)));
    return box;
  }

  // TEMPLATE.md 在仓库根目录，GitHub Pages 只发布 docs/，所以链接拼成仓库里的地址
  function specHref(spec) {
    const repo = String(data.repo || '').replace(/\/+$/, '');
    const path = String(spec || '').replace(/^\/+/, '');
    return repo ? repo + '/blob/main/' + path : '../' + path;
  }

  function createActions(tpl, status) {
    const box = el('div', 'panel__actions');
    const command = fill(data.prompt, promptValues(tpl));

    const button = el('button', 'btn', COPY_LABEL);
    button.type = 'button';

    const link = el('a', 'link', tpl.spec || '');
    link.href = specHref(tpl.spec);
    link.target = '_blank';
    link.rel = 'noopener';
    link.title = '在 GitHub 上打开';

    // 剪贴板不可用时显示出来，方便手动复制
    const manual = el('textarea', 'panel__cmd');
    manual.readOnly = true;
    manual.rows = 3;
    manual.value = command;
    manual.hidden = true;
    manual.setAttribute('aria-label', tpl.name + ' 的指令');

    let timer = 0;
    button.addEventListener('click', async () => {
      const ok = await copyText(command);
      window.clearTimeout(timer);
      button.textContent = ok ? '已复制' : '复制失败';
      status.textContent = ok
        ? '已复制「' + tpl.name + '」的指令'
        : '复制失败，指令已显示在按钮下方，请手动复制';
      if (!ok) manual.hidden = false;
      timer = window.setTimeout(() => {
        button.textContent = COPY_LABEL;
      }, 1800);
    });

    box.appendChild(button);
    box.appendChild(link);
    box.appendChild(manual);
    return box;
  }

  function createPanel(tpl, status) {
    const panel = el('div', 'panel');
    panel.id = 'panel-' + tpl.id;
    panel.setAttribute('role', 'tabpanel');
    panel.setAttribute('aria-labelledby', 'tab-' + tpl.id);
    panel.tabIndex = 0;
    panel.hidden = true;
    panel.style.setProperty('--accent', tpl.color || '');
    panel.appendChild(createGallery(tpl));

    const body = el('div', 'panel__body');
    const head = el('header', 'panel__head');
    head.appendChild(el('span', 'panel__id', tpl.id));
    head.appendChild(el('h3', 'panel__name', tpl.name));
    head.appendChild(el('span', 'panel__dot'));
    body.appendChild(head);
    body.appendChild(el('p', 'panel__tagline', tpl.tagline || ''));

    const meta = el('dl', 'panel__meta');
    if (tpl.frame) meta.appendChild(createRow('画面', el('p', null, tpl.frame)));
    if (tpl.summary) meta.appendChild(createRow('版式', el('p', null, tpl.summary)));
    if (toList(tpl['for']).length) meta.appendChild(createRow('适合', createBullets(tpl['for'], false)));
    if (toList(tpl.not_for).length) meta.appendChild(createRow('不适合', createBullets(tpl.not_for, true)));
    PACKS.forEach((pair) => {
      const items = toList(tpl.pack && tpl.pack[pair[0]]);
      if (items.length) meta.appendChild(createRow(pair[1], createChips(items)));
    });
    if (tpl.speed) meta.appendChild(createRow('耗时', el('p', null, tpl.speed)));
    body.appendChild(meta);

    body.appendChild(createActions(tpl, status));
    panel.appendChild(body);
    return panel;
  }

  function createTab(tpl) {
    const tab = el('button', 'tab');
    tab.type = 'button';
    tab.id = 'tab-' + tpl.id;
    tab.setAttribute('role', 'tab');
    tab.setAttribute('aria-controls', 'panel-' + tpl.id);
    tab.setAttribute('aria-selected', 'false');
    tab.setAttribute('aria-label', tpl.id + ' ' + tpl.name);
    tab.tabIndex = -1;
    tab.style.setProperty('--dot', tpl.color || '');
    tab.appendChild(el('span', 'tab__dot'));
    tab.appendChild(el('span', 'tab__id', tpl.id));
    tab.appendChild(el('span', 'tab__name', tpl.name));
    tab.addEventListener('click', () => select(tpl.id));
    return tab;
  }

  function onTablistKeydown(event) {
    if (['ArrowLeft', 'ArrowRight', 'Home', 'End'].indexOf(event.key) === -1) return;
    const index = tabs.map((item) => item.id).indexOf(selected);
    let next = index;
    if (event.key === 'ArrowLeft') next = (index - 1 + tabs.length) % tabs.length;
    if (event.key === 'ArrowRight') next = (index + 1) % tabs.length;
    if (event.key === 'Home') next = 0;
    if (event.key === 'End') next = tabs.length - 1;
    event.preventDefault();
    select(tabs[next].id, true);
  }

  // ---------------------------------------------------------------- 页面文字
  function renderExample(tpl) {
    const box = byId('example');
    const values = promptValues(tpl);
    String(data.prompt || '').split(/(\{video\}|\{text\})/).forEach((part) => {
      if (part === '{video}' || part === '{text}') {
        box.appendChild(el('mark', null, values[part.slice(1, -1)]));
        return;
      }
      box.appendChild(document.createTextNode(fill(part, values)));
    });
  }

  function renderMark(templates) {
    const mark = byId('hero-mark');
    templates.forEach((tpl) => {
      const seg = el('span');
      seg.style.background = tpl.color || '';
      mark.appendChild(seg);
    });
  }

  function init() {
    const templates = data && Array.isArray(data.templates) ? data.templates : [];
    if (!templates.length || !templates.every(isCurrent)) {
      const notice = byId('notice');
      notice.textContent = '没有读到新版模板数据。请确认 docs/build.py 按 templates.json 的新字段校验后，运行 python docs/build.py 生成 docs/templates.js，再刷新页面。';
      notice.hidden = false;
      byId('map').hidden = true;
      byId('example').hidden = true;
      byId('alias-note').hidden = true;
      return;
    }

    const status = byId('copy-status');
    const repo = typeof data.repo === 'string' ? data.repo : '';

    document.title = data.name || document.title;
    byId('lib-name').textContent = data.name || '';
    renderMark(templates);

    const repoLink = byId('repo-link');
    const footerRepo = byId('footer-repo');
    if (repo) {
      repoLink.href = repo;
      byId('repo-text').textContent = repo.replace(/^https?:\/\//, '');
      footerRepo.href = repo;
      footerRepo.textContent = repo;
    } else {
      repoLink.parentNode.hidden = true;
      footerRepo.hidden = true;
    }

    byId('canvas').textContent = data.canvas || '';
    byId('tpl-count').textContent = String(templates.length);

    buildMap(templates);
    const legend = byId('legend');
    templates.forEach((tpl) => legend.appendChild(createLegendItem(tpl)));

    const tablist = byId('tablist');
    const panels = byId('panels');
    templates.forEach((tpl) => {
      const tab = createTab(tpl);
      const panel = createPanel(tpl, status);
      tabs.push({ id: tpl.id, tpl: tpl, tab: tab, panel: panel });
      tablist.appendChild(tab);
      panels.appendChild(panel);
    });
    tablist.addEventListener('keydown', onTablistKeydown);

    select(templates[0].id);
    renderExample(templates[0]);

    const updated = byId('updated');
    updated.textContent = data.updated || '';
    if (data.updated) updated.setAttribute('datetime', data.updated);
  }

  init();
})();
