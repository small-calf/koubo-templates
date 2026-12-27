/* 口播剪辑模板库 · 首页脚本
   模板数据来自 templates.js（由 build.py 从 ../templates.json 生成），
   页面上的模板信息全部读自 window.KOUBO_TEMPLATES，不在页面里另写一份。 */
(function () {
  'use strict';

  const data = window.KOUBO_TEMPLATES;
  const COPY_LABEL = '复制指令';
  const VIDEO_TOKEN = '<视频路径>';
  const TEXT_TOKEN = '<文案路径>';

  const byId = (id) => document.getElementById(id);

  function el(tag, className, text) {
    const node = document.createElement(tag);
    if (className) node.className = className;
    if (text !== undefined && text !== null) node.textContent = text;
    return node;
  }

  // needs 在数据里可能是数组，也可能是空字符串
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

  // 图集：gallery 里每一项是一张示例图（src + label）；没有 gallery 就退回单张 preview
  function toShots(tpl) {
    const shots = [];
    (Array.isArray(tpl.gallery) ? tpl.gallery : []).forEach((item) => {
      if (!item || typeof item.src !== 'string' || item.src.trim() === '') return;
      shots.push({ src: item.src.trim(), label: typeof item.label === 'string' ? item.label.trim() : '' });
    });
    if (!shots.length && typeof tpl.preview === 'string' && tpl.preview.trim() !== '') {
      shots.push({ src: tpl.preview.trim(), label: '' });
    }
    return shots;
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
      const shot = shots[i];
      img.alt = tpl.name + (shot.label ? '：' + shot.label : ' 预览图');
      link.href = shot.src;
      link.title = '打开原图';
      cap.textContent = shot.label;
      cap.hidden = !shot.label;
      buttons.forEach((button, k) => button.setAttribute('aria-pressed', k === i ? 'true' : 'false'));
      img.src = shot.src;
    }
    // 先挂好 load / error，再设 src，避免出现破图图标
    img.addEventListener('load', () => figure.classList.remove('is-missing'));
    img.addEventListener('error', () => figure.classList.add('is-missing'));

    if (shots.length > 1) {
      const thumbs = el('div', 'preview__thumbs');
      thumbs.setAttribute('role', 'group');
      thumbs.setAttribute('aria-label', tpl.name + ' 的示例图');
      shots.forEach((shot, i) => {
        const name = shot.label || '示例图 ' + (i + 1);
        const button = el('button', 'preview__thumb');
        button.type = 'button';
        button.title = name;
        button.setAttribute('aria-label', name);
        const thumb = el('img');
        thumb.src = shot.src;
        thumb.alt = '';
        thumb.loading = 'lazy';
        thumb.decoding = 'async';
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

  function createChips(value) {
    const items = toList(value);
    if (!items.length) return el('span', null, '无');
    const box = el('span', 'chips');
    items.forEach((item) => box.appendChild(el('span', 'chip', item)));
    return box;
  }

  function createBullets(value, muted) {
    const list = el('ul', muted ? 'card__list card__list--no' : 'card__list');
    list.setAttribute('role', 'list');
    toList(value).forEach((item) => list.appendChild(el('li', null, item)));
    return list;
  }

  function createRow(label, content) {
    const row = el('div', 'card__row');
    row.appendChild(el('dt', null, label));
    const dd = el('dd');
    dd.appendChild(content);
    row.appendChild(dd);
    return row;
  }

  function createActions(tpl, status) {
    const box = el('div', 'card__actions');
    const command = fill(data.prompt, promptValues(tpl));

    const button = el('button', 'btn', COPY_LABEL);
    button.type = 'button';

    // 剪贴板不可用时显示出来，方便手动复制
    const manual = el('textarea', 'card__cmd');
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
      button.dataset.state = ok ? 'copied' : 'failed';
      status.textContent = ok
        ? '已复制「' + tpl.name + '」的指令'
        : '复制失败，指令已显示在按钮下方，请手动复制';
      if (!ok) manual.hidden = false;
      timer = window.setTimeout(() => {
        button.textContent = COPY_LABEL;
        delete button.dataset.state;
      }, 1800);
    });

    box.appendChild(button);
    box.appendChild(manual);
    return box;
  }

  function createCard(tpl, status) {
    const card = el('article', 'card');
    const titleId = 'tpl-' + String(tpl.id).replace(/[^\w-]/g, '');
    card.setAttribute('aria-labelledby', titleId);
    card.appendChild(createGallery(tpl));

    const body = el('div', 'card__body');
    const head = el('header', 'card__head');
    head.appendChild(el('span', 'card__id', tpl.id));
    const name = el('h3', 'card__name', tpl.name);
    name.id = titleId;
    head.appendChild(name);
    body.appendChild(head);
    body.appendChild(el('p', 'card__tagline', tpl.tagline));

    const meta = el('dl', 'card__meta');
    if (tpl.style) meta.appendChild(createRow('风格', el('p', null, tpl.style)));
    if (toList(tpl.best_for).length) meta.appendChild(createRow('适合', createBullets(tpl.best_for, false)));
    if (toList(tpl.not_for).length) meta.appendChild(createRow('不适合', createBullets(tpl.not_for, true)));
    meta.appendChild(createRow('依赖', createChips(tpl.needs)));
    if (tpl.speed) meta.appendChild(createRow('耗时', el('p', null, tpl.speed)));
    body.appendChild(meta);

    body.appendChild(createActions(tpl, status));
    card.appendChild(body);
    return card;
  }

  // 示例句：把 <视频路径>、<文案路径> 标出来，提示这两处要换成实际路径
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

  function renderAliasNote(tpl) {
    const aliases = toList(tpl.aliases)
      .filter((alias) => alias !== tpl.id && alias !== tpl.name && alias.indexOf(' ') === -1)
      .slice(0, 3);
    const parts = [];
    if (aliases.length) parts.push('模板名也可以写别名，例如「' + aliases.join('」「') + '」');
    parts.push('或直接写编号 ' + tpl.id + '。');
    byId('alias-note').textContent = parts.join('，');
  }

  // 连续编号写成 T1–T3，不连续就用顿号分开
  function formatIds(ids) {
    const numbers = ids.map((id) => Number(String(id).replace(/\D+/g, '')));
    const consecutive = numbers.length > 1 && numbers.every((n, i) => i === 0 || n === numbers[i - 1] + 1);
    return consecutive ? ids[0] + '–' + ids[ids.length - 1] : ids.join('、');
  }

  function renderEnv(templates) {
    const needsMatte = (tpl) => toList(tpl.needs).indexOf('抠图') !== -1;
    const matte = templates.filter(needsMatte).map((tpl) => tpl.id);
    const plain = templates.filter((tpl) => !needsMatte(tpl)).map((tpl) => tpl.id);
    byId('env-matte').textContent = matte.length ? formatIds(matte) : '需要抠图的模板';
    byId('env-nomatte').textContent = plain.length ? plain.join(' / ') : '其余模板';
  }

  function init() {
    if (!data || !Array.isArray(data.templates)) {
      const notice = byId('notice');
      notice.textContent = '没有读到模板数据。请先在仓库根目录运行 python docs/build.py 生成 docs/templates.js，再刷新页面。';
      notice.hidden = false;
      byId('example').hidden = true;
      byId('alias-note').hidden = true;
      return;
    }

    const templates = data.templates;
    const status = byId('copy-status');
    const repo = typeof data.repo === 'string' ? data.repo : '';

    document.title = data.name || document.title;
    byId('lib-name').textContent = data.name || '';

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

    const cards = byId('cards');
    templates.forEach((tpl) => cards.appendChild(createCard(tpl, status)));

    if (templates.length) {
      renderExample(templates[0]);
      renderAliasNote(templates[0]);
    }
    renderEnv(templates);

    const updated = byId('updated');
    updated.textContent = data.updated || '';
    if (data.updated) updated.setAttribute('datetime', data.updated);
  }

  init();
})();