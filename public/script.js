/* =========================================================
   树洞前端逻辑
   与 Flask 后端通过 /api/messages、/api/messages/<id>/like 通信
   所有请求都用相对路径，因此页面挂在 /学号/ 下也能正常工作
   ========================================================= */

const API = {
  messages: 'api/messages',
  meta: 'api/meta',
  like: (id) => `api/messages/${id}/like`,
};

const dom = {
  composer: document.getElementById('composer'),
  nickInput: document.getElementById('nickInput'),
  msgInput: document.getElementById('msgInput'),
  sendBtn: document.getElementById('sendBtn'),
  msgList: document.getElementById('msgList'),
  charCount: document.getElementById('charCount'),
  formError: document.getElementById('formError'),
  emptyState: document.getElementById('emptyState'),
  msgCount: document.getElementById('msgCount'),
  refreshBtn: document.getElementById('refreshBtn'),
  idBadge: document.getElementById('idBadge'),
  ownerName: document.getElementById('ownerName'),
  toast: document.getElementById('toast'),
};

const MAX_CONTENT = 200;
let messages = [];
let sending = false;

/* ---------------- 工具函数 ---------------- */

let toastTimer = null;
function toast(text) {
  dom.toast.textContent = text;
  dom.toast.classList.add('is-show');
  clearTimeout(toastTimer);
  toastTimer = setTimeout(() => dom.toast.classList.remove('is-show'), 2000);
}

function showError(text) {
  dom.formError.textContent = text || '';
  dom.formError.classList.toggle('is-show', Boolean(text));
  if (text) {
    dom.composer.classList.remove('is-invalid');
    // 强制回流，保证抖动动画能重复触发
    void dom.composer.offsetWidth;
    dom.composer.classList.add('is-invalid');
  } else {
    dom.composer.classList.remove('is-invalid');
  }
}

function clearFieldError() {
  dom.nickInput.classList.remove('is-error');
  dom.msgInput.classList.remove('is-error');
}

/* ---------------- 渲染 ---------------- */

function createLikeButton(msg) {
  const btn = document.createElement('button');
  btn.className = 'like-btn';
  btn.type = 'button';
  btn.dataset.id = String(msg.id);
  btn.setAttribute('aria-label', `给这条留言点赞，当前 ${msg.likes} 个赞`);

  const icon = document.createElement('span');
  icon.className = 'like-btn__icon';
  icon.textContent = '👍';

  const count = document.createElement('span');
  count.className = 'like-btn__count';
  count.textContent = String(msg.likes ?? 0);

  btn.append(icon, count);
  btn.addEventListener('click', () => likeMessage(msg.id, btn));
  return btn;
}

function buildCard(msg) {
  const li = document.createElement('li');
  li.className = 'message-card';
  li.dataset.id = String(msg.id);

  // 头部：头像 + 昵称 + 时间
  const head = document.createElement('div');
  head.className = 'msg-head';

  const avatar = document.createElement('span');
  avatar.className = 'avatar';
  const nickname = msg.nickname || '匿名';
  avatar.textContent = [...nickname][0].toUpperCase();

  const author = document.createElement('span');
  author.className = 'msg-author';
  author.textContent = nickname;

  const time = document.createElement('time');
  time.className = 'msg-time';
  time.textContent = msg.time || '';

  head.append(avatar, author, time);

  // 正文：一律用 textContent，天然防 XSS
  const content = document.createElement('p');
  content.className = 'msg-content';
  content.textContent = msg.content;

  // 底部：省份标签 + 点赞 + 删除
  const foot = document.createElement('div');
  foot.className = 'msg-foot';

  const place = document.createElement('span');
  place.className = 'tag';
  const province = msg.province || '未知';
  place.textContent = `📍 来自 ${province}`;
  place.title = msg.ip_masked ? `IP：${msg.ip_masked}` : 'IP 已隐藏';

  const del = document.createElement('button');
  del.className = 'btn-delete';
  del.type = 'button';
  del.textContent = '删除';
  del.addEventListener('click', () => deleteMessage(msg.id));

  foot.append(place, createLikeButton(msg), del);

  li.append(head, content, foot);
  return li;
}

function render() {
  if (!messages.length) {
    dom.msgList.replaceChildren();
    dom.emptyState.hidden = false;
  } else {
    dom.emptyState.hidden = true;
    const frag = document.createDocumentFragment();
    messages.forEach((msg, index) => {
      const card = buildCard(msg);
      // 逐条错开入场，避免整屏同时弹出来
      card.style.animationDelay = `${Math.min(index * 55, 380)}ms`;
      frag.appendChild(card);
    });
    dom.msgList.replaceChildren(frag);
  }
  dom.msgCount.textContent = `共 ${messages.length} 条`;
}

/* ---------------- 数据请求 ---------------- */

async function loadMessages() {
  try {
    const res = await fetch(API.messages, { headers: { Accept: 'application/json' } });
    if (!res.ok) throw new Error(`HTTP ${res.status}`);
    messages = await res.json();
    render();
  } catch (err) {
    console.error('加载留言失败', err);
    dom.msgList.replaceChildren();
    dom.emptyState.hidden = true;
    dom.msgCount.textContent = '加载失败';
    showError('留言加载失败，请检查后端服务是否已启动');
  }
}

async function loadMeta() {
  try {
    const res = await fetch(API.meta);
    if (!res.ok) return;
    const meta = await res.json();
    if (meta.student_id) {
      dom.idBadge.textContent = `树洞 #${meta.student_id}`;
      document.title = `树洞 · ${meta.student_id}`;
    }
    if (meta.student_name) {
      dom.ownerName.textContent = meta.student_name;
    }
    if (meta.max_content) {
      dom.msgInput.maxLength = meta.max_content;
      dom.charCount.textContent = `0 / ${meta.max_content}`;
    }
  } catch (err) {
    console.warn('读取站点信息失败', err);
  }
}

/* ---------------- 发送留言 ---------------- */

function validate(nickname, content) {
  clearFieldError();
  if (!nickname) {
    dom.nickInput.classList.add('is-error');
    dom.nickInput.focus();
    showError('请先给自己起个昵称，再投进树洞');
    return false;
  }
  if (!content) {
    dom.msgInput.classList.add('is-error');
    dom.msgInput.focus();
    showError('树洞不能收下空白的心事，先写点什么吧');
    return false;
  }
  if (content.length > MAX_CONTENT) {
    showError(`留言最多 ${MAX_CONTENT} 字，现在有 ${content.length} 字`);
    return false;
  }
  showError('');
  return true;
}

async function sendMessage() {
  if (sending) return;

  const nickname = dom.nickInput.value.trim();
  const content = dom.msgInput.value.trim();

  // 前端校验：不通过就不发请求
  if (!validate(nickname, content)) return;

  sending = true;
  dom.sendBtn.disabled = true;
  const label = dom.sendBtn.querySelector('span');
  if (label) label.textContent = '投递中…';

  try {
    const res = await fetch(API.messages, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ nickname, content }),
    });
    const data = await res.json().catch(() => ({}));
    if (!res.ok) throw new Error(data.error || `HTTP ${res.status}`);

    dom.msgInput.value = '';
    updateCharCount();
    messages.unshift(data);
    render();
    toast('心事已经放进树洞了');
  } catch (err) {
    console.error('发送失败', err);
    showError(`发送失败：${err.message}`);
  } finally {
    sending = false;
    dom.sendBtn.disabled = false;
    if (label) label.textContent = '投进树洞';
  }
}

/* ---------------- 点赞（AJAX，局部更新） ---------------- */

function findLikeUI(id) {
  const card = dom.msgList.querySelector(`.message-card[data-id="${id}"]`);
  if (!card) return null;
  return {
    btn: card.querySelector('.like-btn'),
    count: card.querySelector('.like-btn__count'),
  };
}

async function likeMessage(id, btn) {
  if (btn.dataset.busy === '1') return;
  btn.dataset.busy = '1';

  const countEl = btn.querySelector('.like-btn__count');
  const before = Number(countEl.textContent) || 0;

  // 乐观更新：先 +1，失败再回滚
  countEl.textContent = String(before + 1);
  btn.classList.add('is-liked', 'is-pop');
  burstSparks(btn);
  setTimeout(() => btn.classList.remove('is-pop'), 420);

  try {
    const res = await fetch(API.like(id), { method: 'POST' });
    const data = await res.json().catch(() => ({}));
    if (!res.ok) throw new Error(data.error || `HTTP ${res.status}`);
    countEl.textContent = String(data.likes);
    const item = messages.find((m) => m.id === id);
    if (item) item.likes = data.likes;
  } catch (err) {
    console.error('点赞失败', err);
    countEl.textContent = String(before);
    btn.classList.remove('is-liked');
    toast('点赞失败，请稍后再试');
  } finally {
    btn.dataset.busy = '0';
  }
}

/* ---------------- 删除 ---------------- */

async function deleteMessage(id) {
  if (!window.confirm('确定要删除这条树洞留言吗？')) return;
  try {
    const res = await fetch(`api/messages/${id}`, { method: 'DELETE' });
    if (!res.ok && res.status !== 404) throw new Error(`HTTP ${res.status}`);
    messages = messages.filter((m) => m.id !== id);
    render();
    toast('留言已删除');
  } catch (err) {
    console.error('删除失败', err);
    toast('删除失败，请稍后再试');
  }
}

/* ---------------- 交互绑定 ---------------- */

function updateCharCount() {
  const len = dom.msgInput.value.length;
  dom.charCount.textContent = `${len} / ${MAX_CONTENT}`;
  dom.charCount.classList.toggle('is-limit', len >= MAX_CONTENT);
}

dom.msgInput.addEventListener('input', () => {
  updateCharCount();
  dom.msgInput.classList.remove('is-error');
  if (dom.formError.textContent) showError('');
});

dom.nickInput.addEventListener('input', () => {
  dom.nickInput.classList.remove('is-error');
  if (dom.formError.textContent) showError('');
});

dom.sendBtn.addEventListener('click', sendMessage);

// Ctrl / Cmd + Enter 快捷发送
dom.msgInput.addEventListener('keydown', (event) => {
  if ((event.ctrlKey || event.metaKey) && event.key === 'Enter') {
    event.preventDefault();
    sendMessage();
  }
});

dom.nickInput.addEventListener('keydown', (event) => {
  if (event.key === 'Enter') {
    event.preventDefault();
    dom.msgInput.focus();
  }
});

dom.refreshBtn.addEventListener('click', async () => {
  dom.refreshBtn.disabled = true;
  await loadMessages();
  dom.refreshBtn.disabled = false;
  toast('已刷新');
});

/* ---------------- 动态背景：星点与萤火虫 ---------------- */

function initBackdrop() {
  const starField = document.getElementById('starField');
  const fireflyField = document.getElementById('fireflyField');
  if (!starField) return;

  const narrow = window.innerWidth < 720;
  const starCount = narrow ? 34 : 58;
  const fireflyCount = narrow ? 8 : 15;

  const stars = document.createDocumentFragment();
  for (let i = 0; i < starCount; i += 1) {
    const star = document.createElement('span');
    star.className = 'star';
    const size = (0.8 + Math.random() * 1.8).toFixed(2);
    star.style.cssText = [
      `left:${(Math.random() * 100).toFixed(2)}%`,
      `top:${(Math.random() * 74).toFixed(2)}%`,
      `width:${size}px`,
      `height:${size}px`,
      `--dur:${(2.6 + Math.random() * 4).toFixed(2)}s`,
      `--delay:${(Math.random() * 5).toFixed(2)}s`,
    ].join(';');
    stars.appendChild(star);
  }
  starField.replaceChildren(stars);

  if (!fireflyField) return;
  const flies = document.createDocumentFragment();
  for (let i = 0; i < fireflyCount; i += 1) {
    const fly = document.createElement('span');
    fly.className = 'firefly';
    const scale = 0.7 + Math.random() * 0.9;
    fly.style.cssText = [
      `left:${(4 + Math.random() * 92).toFixed(2)}%`,
      `top:${(50 + Math.random() * 46).toFixed(2)}%`,
      `--dur:${(14 + Math.random() * 12).toFixed(1)}s`,
      `--delay:${(Math.random() * 15).toFixed(1)}s`,
      `width:${(5 * scale).toFixed(1)}px`,
      `height:${(5 * scale).toFixed(1)}px`,
    ].join(';');
    flies.appendChild(fly);
  }
  fireflyField.replaceChildren(flies);
}

/* ---------------- 质感增强：吸顶、视差、流星、卡片高光 ---------------- */

const supportsHover = window.matchMedia('(hover: hover) and (pointer: fine)').matches;

// 顶部导航滚过一屏后加磨砂底
function initMasthead() {
  const head = document.getElementById('masthead');
  if (!head) return;
  const sync = () => head.classList.toggle('is-stuck', window.scrollY > 14);
  sync();
  window.addEventListener('scroll', sync, { passive: true });
}

// 星空与萤火虫随鼠标轻微视差位移，制造纵深
function initParallax() {
  if (!supportsHover) return;
  const layers = [
    { el: document.getElementById('starField'), depth: 10 },
    { el: document.getElementById('fireflyField'), depth: -16 },
  ].filter((layer) => layer.el);
  if (!layers.length) return;

  let targetX = 0;
  let targetY = 0;
  let currentX = 0;
  let currentY = 0;
  let rafId = null;

  const tick = () => {
    currentX += (targetX - currentX) * 0.07;
    currentY += (targetY - currentY) * 0.07;
    layers.forEach(({ el, depth }) => {
      el.style.transform = `translate3d(${(currentX * depth).toFixed(2)}px, ${(
        currentY * depth
      ).toFixed(2)}px, 0)`;
    });
    const moving = Math.abs(targetX - currentX) + Math.abs(targetY - currentY) > 0.0008;
    rafId = moving ? requestAnimationFrame(tick) : null;
  };

  window.addEventListener(
    'pointermove',
    (event) => {
      targetX = event.clientX / window.innerWidth - 0.5;
      targetY = event.clientY / window.innerHeight - 0.5;
      if (!rafId) rafId = requestAnimationFrame(tick);
    },
    { passive: true }
  );
}

// 跟随光标的柔光
function initSpotlight() {
  const spot = document.getElementById('spotlight');
  if (!spot) return;
  if (!supportsHover) {
    spot.style.opacity = '0.55';
    return;
  }
  window.addEventListener(
    'pointermove',
    (event) => {
      spot.style.setProperty('--sx', `${event.clientX}px`);
      spot.style.setProperty('--sy', `${event.clientY}px`);
    },
    { passive: true }
  );
}

// 不定时划过的流星
function initMeteors() {
  const field = document.getElementById('meteorField');
  if (!field) return;

  const spawn = () => {
    if (document.hidden) return;
    const meteor = document.createElement('span');
    meteor.className = 'meteor';
    meteor.style.left = `${22 + Math.random() * 68}%`;
    meteor.style.top = `${Math.random() * 30}%`;
    meteor.style.setProperty('--len', `${90 + Math.random() * 120}px`);
    meteor.style.setProperty('--fly', `${1.5 + Math.random() * 0.9}s`);
    field.appendChild(meteor);
    setTimeout(() => meteor.remove(), 3200);
  };

  const loop = () => {
    spawn();
    if (Math.random() > 0.55) setTimeout(spawn, 800 + Math.random() * 600);
    setTimeout(loop, 8000 + Math.random() * 10000);
  };

  setTimeout(loop, 3500);
}

// 卡片上跟随光标的高光
function initCardHighlight() {
  if (!supportsHover || !dom.msgList) return;
  dom.msgList.addEventListener(
    'pointermove',
    (event) => {
      const card = event.target.closest('.message-card');
      if (!card) return;
      const rect = card.getBoundingClientRect();
      card.style.setProperty('--mx', `${event.clientX - rect.left}px`);
      card.style.setProperty('--my', `${event.clientY - rect.top}px`);
    },
    { passive: true }
  );
}

// 点赞时迸出几点暖光
function burstSparks(btn) {
  if (!btn) return;
  for (let i = 0; i < 7; i += 1) {
    const spark = document.createElement('span');
    spark.className = 'spark';
    const angle = (Math.PI * 2 * i) / 7 + Math.random() * 0.6;
    const distance = 14 + Math.random() * 16;
    spark.style.setProperty('--sx', `${(Math.cos(angle) * distance).toFixed(1)}px`);
    spark.style.setProperty('--sy', `${(Math.sin(angle) * distance).toFixed(1)}px`);
    spark.style.setProperty('--spark-dur', `${(0.45 + Math.random() * 0.35).toFixed(2)}s`);
    btn.appendChild(spark);
    setTimeout(() => spark.remove(), 900);
  }
}

/* ---------------- 启动 ---------------- */
initBackdrop();
initMasthead();
initParallax();
initSpotlight();
initMeteors();
initCardHighlight();
loadMeta();
loadMessages();
