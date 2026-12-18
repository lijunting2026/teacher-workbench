/* 教师工作台 · 桌面主页交互：风格切换、整理桌面、点击进入功能窗 */
(function () {
  'use strict';

  const STYLE_KEY = 'teacherDeskStyle';
  const LAYOUT_KEY = 'teacherDeskLayout_v1';
  const DEMO_WEATHER_KEY = 'teacherDeskDemoWeather';
  const HOME_PREF_KEY = 'teacherDeskHomeEnabled';

  const STYLE_KEYS = ['real', 'comic'];
  const STYLE_LABELS = { real: '实物版', comic: '漫画版' };
  const WEATHER_LABELS = { auto: '自动', sun: '晴天', cloud: '多云', rain: '雨天', snow: '雪天', night: '夜晚' };
  const WEATHER_KEYS = ['auto', 'sun', 'cloud', 'rain', 'snow', 'night'];

  const ITEMS = [
    { key: 'monitor', elName: '显示器', title: '今日工作台', sub: '下一节课 · 待办 · 天气', target: '../index.html?view=today' },
    { key: 'tumbler', elName: '保温杯', title: '今日 · 健康提醒', sub: '喝水 · 久坐 · 深夜提醒', target: '../index.html?view=today' },
    { key: 'calendar', elName: '台历', title: '教学 · 课表', sub: '个人 / 班级 / 年级课表', target: '../index.html?view=teaching&navId=timetable' },
    { key: 'notebook', elName: '教案本', title: '教学 · 备课', sub: '教案 · 学案 · 课后复盘', target: '../index.html?view=lesson' },
    { key: 'penholder', elName: '笔筒', title: '教学 · 作业与考试', sub: '作业 · 考试 · 学情', target: '../index.html?view=assignments' },
    { key: 'bookstack', elName: '书堆（两本叠放）', title: '班级', sub: '学生名册 · 座位表 · 班级工作', target: '../index.html?view=classwork&navId=seating&scroll=seatChartCard' },
    { key: 'plant', elName: '绿植', title: '成长', sub: '成长档案 · 教育活动 · 总结', target: '../index.html?view=growth' },
    { key: 'folder', elName: '牛皮纸档案袋', title: '申报', sub: '职称 · 评优 · 推荐材料包', target: '../index.html?view=application' },
    { key: 'bookshelf', elName: '敞开式书架', title: '知识库', sub: '资料 · 模板 · 检索', target: '../index.html?view=knowledge' },
    { key: 'lamp', elName: '台灯', title: '设置 · 外观与主题', sub: '界面风格 · 浅色 / 深色', target: '../index.html?view=settings' },
    { key: 'mouse', elName: '鼠标', title: '设置', sub: '偏好 · 快捷键 · 隐私', target: '../index.html?view=settings' },
    { key: 'keyboard', elName: '键盘', title: '全局搜索', sub: '材料 · 学生 · 工作项', target: '../index.html?view=today&focus=search' }
  ];
  const ITEM_MAP = {};
  ITEMS.forEach(item => { ITEM_MAP[item.key] = item; });

  const stage = document.getElementById('stage');
  const scene = document.getElementById('scene');
  const plane = document.getElementById('deskPlane');
  const bgEls = [...document.querySelectorAll('.bg')];
  const allEls = [...document.querySelectorAll('.el')];
  const interactive = allEls.filter(el => el.dataset.key !== 'deskmat');
  const styleButtons = [...document.querySelectorAll('[data-style-choice]')];
  const weatherButtons = [...document.querySelectorAll('[data-weather-choice]')];
  const editToggle = document.getElementById('editToggle');
  const editToggleText = document.getElementById('editToggleText');
  const editBar = document.getElementById('editBar');
  const finishEdit = document.getElementById('finishEdit');
  const resetLayoutBtn = document.getElementById('resetLayout');
  const guideToggle = document.getElementById('guideToggle');
  const guidePanel = document.getElementById('guidePanel');
  const guideClose = document.getElementById('guideClose');
  const guideList = document.getElementById('guideList');
  const showDeskPref = document.getElementById('showDeskPref');
  const hint = document.getElementById('deskHint');
  const toast = document.getElementById('toast');

  let currentStyle = 'real';
  let appliedStyle = null;
  let styleToken = 0;
  let demoWeather = 'auto';
  let sceneNow = 'sun';
  let editing = false;
  let navigating = false;
  let zTop = 100;
  let dragState = null;
  let saveTimer = null;
  let toastTimer = null;
  let hintTimer = null;

  function clamp(value, min, max) {
    return Math.max(min, Math.min(max, value));
  }

  function asset(style, name) {
    return 'assets/' + style + '/' + name + '.webp';
  }

  function notify(message) {
    toast.textContent = message;
    toast.classList.add('show');
    clearTimeout(toastTimer);
    toastTimer = setTimeout(() => toast.classList.remove('show'), 1900);
  }

  function hideHint() {
    clearTimeout(hintTimer);
    hint.classList.add('is-hidden');
  }

  function readStored(key, fallback) {
    try {
      const value = localStorage.getItem(key);
      return value === null ? fallback : value;
    } catch (error) {
      return fallback;
    }
  }

  function store(key, value) {
    try { localStorage.setItem(key, value); } catch (error) { /* 本地存储不可用时保持当前会话可用 */ }
  }

  /* 为元件生成悬停标签与无障碍名称 */
  interactive.forEach(el => {
    const item = ITEM_MAP[el.dataset.key];
    if (!item) return;
    el.dataset.target = item.target;
    el.setAttribute('aria-label', item.elName + '：' + item.title + '，' + item.sub);
    const tag = document.createElement('span');
    tag.className = 'el-tag';
    const strong = document.createElement('strong');
    strong.textContent = item.title;
    const small = document.createElement('small');
    small.textContent = item.sub;
    tag.append(strong, small);
    el.appendChild(tag);
  });

  /* 功能导览 */
  function renderGuide() {
    guideList.innerHTML = '';
    ITEMS.forEach(item => {
      const button = document.createElement('button');
      button.type = 'button';
      button.className = 'guide-item';
      const main = document.createElement('span');
      main.className = 'guide-item-main';
      const fn = document.createElement('span');
      fn.className = 'guide-item-fn';
      fn.textContent = item.title;
      const meta = document.createElement('span');
      meta.className = 'guide-item-el';
      meta.textContent = item.elName + ' · ' + item.sub;
      main.append(fn, meta);
      const arrow = document.createElement('span');
      arrow.className = 'guide-item-arrow';
      arrow.setAttribute('aria-hidden', 'true');
      arrow.textContent = '→';
      button.append(main, arrow);
      button.addEventListener('click', () => {
        closeGuide();
        const el = document.querySelector('.el[data-key="' + item.key + '"]');
        navigate(item.target, el);
      });
      guideList.appendChild(button);
    });
  }

  function openGuide() {
    if (editing) setEditing(false);
    hideHint();
    guidePanel.hidden = false;
    guideToggle.setAttribute('aria-expanded', 'true');
  }

  function closeGuide() {
    guidePanel.hidden = true;
    guideToggle.setAttribute('aria-expanded', 'false');
  }

  function toggleGuide() {
    if (guidePanel.hidden) openGuide();
    else closeGuide();
  }

  /* 风格切换 */
  function updateStyleButtons() {
    styleButtons.forEach(button => {
      const active = button.dataset.styleChoice === currentStyle;
      button.classList.toggle('active', active);
      button.setAttribute('aria-pressed', String(active));
    });
  }

  function preloadPack(style) {
    const urls = new Set();
    bgEls.forEach(bg => urls.add(asset(style, 'bg-' + bg.dataset.w)));
    allEls.forEach(el => {
      urls.add(asset(style, el.dataset.key));
    });
    urls.add(asset(style, 'lamp-on'));
    return Promise.all([...urls].map(url => new Promise(resolve => {
      const img = new Image();
      img.onload = () => resolve(url);
      img.onerror = () => resolve(url);
      img.src = url;
    })));
  }

  function updateLampSrc() {
    const lampImg = document.querySelector('.el[data-key="lamp"] img');
    if (lampImg) lampImg.src = asset(currentStyle, sceneNow === 'night' ? 'lamp-on' : 'lamp');
  }

  function applyStyleImages() {
    bgEls.forEach(bg => { bg.src = asset(currentStyle, 'bg-' + bg.dataset.w); });
    allEls.forEach(el => {
      const key = el.dataset.key;
      if (key === 'lamp') return;
      const img = el.querySelector('img');
      if (img) img.src = asset(currentStyle, key);
    });
    updateLampSrc();
    scene.style.setProperty('--scene-bg', 'url("' + asset(currentStyle, 'bg-' + sceneNow) + '")');
  }

  async function setStyle(style, options) {
    const initial = Boolean(options && options.initial);
    if (!STYLE_KEYS.includes(style)) return;
    if (style === currentStyle && appliedStyle === style) {
      updateStyleButtons();
      return;
    }
    const token = ++styleToken;
    if (!initial) {
      notify('正在切换为' + STYLE_LABELS[style] + '…');
      plane.classList.add('is-switching');
    }
    await preloadPack(style);
    if (token !== styleToken) return;
    currentStyle = style;
    appliedStyle = style;
    document.body.dataset.style = style;
    applyStyleImages();
    plane.classList.remove('is-switching');
    if (!initial) store(STYLE_KEY, style);
    updateStyleButtons();
    if (!initial) notify('已切换为' + STYLE_LABELS[style]);
  }

  /* 天气与昼夜 */
  function autoScene() {
    const hour = new Date().getHours();
    return (hour >= 19 || hour < 6) ? 'night' : 'sun';
  }

  function resolveScene(choice) {
    return choice === 'auto' ? autoScene() : choice;
  }

  function applyWeatherChoice(choice, options) {
    const persist = !options || options.persist !== false;
    const silent = Boolean(options && options.silent);
    if (!WEATHER_KEYS.includes(choice)) choice = 'auto';
    demoWeather = choice;
    if (persist) store(DEMO_WEATHER_KEY, choice);
    sceneNow = resolveScene(choice);
    bgEls.forEach(bg => bg.classList.toggle('on', bg.dataset.w === sceneNow));
    scene.style.setProperty('--scene-bg', 'url("' + asset(currentStyle, 'bg-' + sceneNow) + '")');
    updateLampSrc();
    weatherButtons.forEach(button => {
      const active = button.dataset.weatherChoice === choice;
      button.classList.toggle('active', active);
      button.setAttribute('aria-pressed', String(active));
    });
    if (!silent) {
      notify(choice === 'auto'
        ? '天气：自动（当前' + WEATHER_LABELS[sceneNow] + '）'
        : '演示天气：' + WEATHER_LABELS[choice]);
    }
  }

  /* 布局持久化 */
  function currentLayout() {
    const state = {};
    interactive.forEach(el => {
      state[el.dataset.key] = {
        left: el.style.left,
        top: el.style.top,
        width: el.style.width,
        z: el.style.zIndex
      };
    });
    return state;
  }

  function applyLayout(state) {
    if (!state || typeof state !== 'object') return;
    interactive.forEach(el => {
      const saved = state[el.dataset.key];
      if (!saved) return;
      const left = parseFloat(saved.left);
      const top = parseFloat(saved.top);
      const width = parseFloat(saved.width);
      const z = parseInt(saved.z, 10);
      if (Number.isFinite(left)) el.style.left = clamp(left, 0, 100) + '%';
      if (Number.isFinite(top)) el.style.top = clamp(top, 0, 100) + '%';
      if (Number.isFinite(width)) el.style.width = clamp(width, 2, 120) + '%';
      if (Number.isFinite(z)) {
        el.style.zIndex = String(z);
        zTop = Math.max(zTop, z);
      }
    });
  }

  function loadLayout() {
    const raw = readStored(LAYOUT_KEY, '');
    if (!raw) return;
    try { applyLayout(JSON.parse(raw)); } catch (error) { /* 忽略损坏的布局数据 */ }
  }

  function saveLayoutNow() {
    clearTimeout(saveTimer);
    store(LAYOUT_KEY, JSON.stringify(currentLayout()));
  }

  function saveLayoutSoon() {
    clearTimeout(saveTimer);
    saveTimer = setTimeout(saveLayoutNow, 240);
  }

  function resetLayout() {
    interactive.forEach(el => {
      el.style.left = el.dataset.x + '%';
      el.style.top = el.dataset.y + '%';
      el.style.width = el.dataset.w + '%';
      el.style.zIndex = el.dataset.z;
    });
    zTop = 100;
    try { localStorage.removeItem(LAYOUT_KEY); } catch (error) { /* 忽略 */ }
    notify('已恢复默认布局');
  }

  /* 整理桌面：拖动与缩放 */
  function bringFront(el) {
    zTop += 1;
    el.style.zIndex = String(zTop);
  }

  function zoomElement(el, event) {
    const stageRect = stage.getBoundingClientRect();
    const mx = (event.clientX - stageRect.left) / stageRect.width * 100;
    const my = (event.clientY - stageRect.top) / stageRect.height * 100;
    const left = parseFloat(el.style.left) || 0;
    const top = parseFloat(el.style.top) || 0;
    const oldWidth = parseFloat(el.style.width) || 10;
    const oldHeight = el.getBoundingClientRect().height / stageRect.height * 100;
    const factor = event.deltaY < 0 ? 1.08 : 1 / 1.08;
    const newWidth = clamp(oldWidth * factor, 3, 120);
    const ratio = newWidth / oldWidth;
    const newHeight = oldHeight * ratio;
    const focusX = oldWidth ? (mx - left) / oldWidth : 0.5;
    const focusY = oldHeight ? (my - top) / oldHeight : 0.5;
    el.style.width = newWidth + '%';
    el.style.left = clamp(mx - focusX * newWidth, 0, 100) + '%';
    el.style.top = clamp(my - focusY * newHeight, 0, 100) + '%';
  }

  function setEditing(value) {
    if (editing === value) return;
    editing = value;
    document.body.classList.toggle('editing', editing);
    editToggle.setAttribute('aria-pressed', String(editing));
    editToggle.classList.toggle('active', editing);
    editToggleText.textContent = editing ? '完成整理' : '整理桌面';
    editBar.hidden = !editing;
    if (editing) {
      closeGuide();
      hideHint();
      notify('整理模式：拖动移动，滚轮缩放，布局自动保存');
    } else {
      saveLayoutNow();
      notify('已退出整理，布局已保存');
    }
  }

  /* 点击元件：镜头推近后进入对应功能窗 */
  function navigate(target, el) {
    if (!target || navigating) return;
    navigating = true;
    hideHint();
    const reducedMotion = window.matchMedia('(prefers-reduced-motion: reduce)').matches;
    if (reducedMotion || !el) {
      window.location.href = target;
      return;
    }
    const stageRect = stage.getBoundingClientRect();
    const rect = el.getBoundingClientRect();
    const ox = clamp((rect.left + rect.width / 2 - stageRect.left) / stageRect.width * 100, 0, 100);
    const oy = clamp((rect.top + rect.height / 2 - stageRect.top) / stageRect.height * 100, 0, 100);
    plane.style.transformOrigin = ox.toFixed(2) + '% ' + oy.toFixed(2) + '%';
    plane.style.transform = 'translate(' + (50 - ox).toFixed(2) + '%, ' + (50 - oy).toFixed(2) + '%) scale(2.1)';
    plane.style.opacity = '0';
    plane.style.filter = 'blur(2px)';
    window.setTimeout(() => { window.location.href = target; }, 460);
  }

  /* 事件绑定 */
  styleButtons.forEach(button => {
    button.addEventListener('click', () => setStyle(button.dataset.styleChoice));
  });

  weatherButtons.forEach(button => {
    button.addEventListener('click', () => applyWeatherChoice(button.dataset.weatherChoice));
  });

  editToggle.addEventListener('click', () => setEditing(!editing));
  finishEdit.addEventListener('click', () => setEditing(false));
  resetLayoutBtn.addEventListener('click', resetLayout);

  guideToggle.addEventListener('click', event => {
    event.stopPropagation();
    toggleGuide();
  });
  guideClose.addEventListener('click', closeGuide);
  document.addEventListener('click', event => {
    if (guidePanel.hidden) return;
    if (guidePanel.contains(event.target) || guideToggle.contains(event.target)) return;
    closeGuide();
  });

  showDeskPref.addEventListener('change', () => {
    store(HOME_PREF_KEY, showDeskPref.checked ? '1' : '0');
    notify(showDeskPref.checked ? '已设置：登录后先显示桌面主页' : '已设置：登录后直接进入工作台首页');
  });

  interactive.forEach(el => {
    el.addEventListener('click', event => {
      if (editing) {
        event.preventDefault();
        return;
      }
      navigate(el.dataset.target, el);
    });

    el.addEventListener('pointerdown', event => {
      if (!editing) return;
      if (event.pointerType === 'mouse' && event.button !== 0) return;
      event.preventDefault();
      bringFront(el);
      try { el.setPointerCapture(event.pointerId); } catch (error) { /* 忽略 */ }
      const stageRect = stage.getBoundingClientRect();
      dragState = {
        el,
        pointerId: event.pointerId,
        startX: event.clientX,
        startY: event.clientY,
        originLeft: parseFloat(el.style.left) || 0,
        originTop: parseFloat(el.style.top) || 0,
        stageWidth: stageRect.width,
        stageHeight: stageRect.height,
        moved: false
      };
    });

    el.addEventListener('pointermove', event => {
      if (!dragState || dragState.el !== el || dragState.pointerId !== event.pointerId) return;
      const dx = (event.clientX - dragState.startX) / dragState.stageWidth * 100;
      const dy = (event.clientY - dragState.startY) / dragState.stageHeight * 100;
      if (Math.abs(event.clientX - dragState.startX) + Math.abs(event.clientY - dragState.startY) > 3) {
        dragState.moved = true;
        el.classList.add('dragging');
      }
      el.style.left = clamp(dragState.originLeft + dx, 0, 100) + '%';
      el.style.top = clamp(dragState.originTop + dy, 0, 100) + '%';
    });

    function finishDrag(event) {
      if (!dragState || dragState.el !== el) return;
      const moved = dragState.moved;
      dragState = null;
      el.classList.remove('dragging');
      try { el.releasePointerCapture(event.pointerId); } catch (error) { /* 忽略 */ }
      if (moved) {
        saveLayoutNow();
        notify('位置已保存');
      }
    }
    el.addEventListener('pointerup', finishDrag);
    el.addEventListener('pointercancel', finishDrag);

    el.addEventListener('wheel', event => {
      if (!editing) return;
      event.preventDefault();
      zoomElement(el, event);
      saveLayoutSoon();
    }, { passive: false });
  });

  document.addEventListener('keydown', event => {
    if (event.key !== 'Escape') return;
    if (editing) {
      setEditing(false);
    } else if (!guidePanel.hidden) {
      closeGuide();
    }
  });

  window.addEventListener('beforeunload', () => {
    if (editing) saveLayoutNow();
  });

  /* 初始化 */
  renderGuide();

  let homePref = true;
  try { homePref = localStorage.getItem(HOME_PREF_KEY) !== '0'; } catch (error) { homePref = true; }
  showDeskPref.checked = homePref;

  const urlWeather = new URLSearchParams(window.location.search).get('weather');
  const storedWeather = readStored(DEMO_WEATHER_KEY, 'auto');
  if (urlWeather && WEATHER_KEYS.includes(urlWeather)) {
    applyWeatherChoice(urlWeather, { persist: false, silent: true });
  } else {
    applyWeatherChoice(storedWeather, { persist: false, silent: true });
  }

  const urlStyle = new URLSearchParams(window.location.search).get('style');
  const storedStyle = urlStyle && STYLE_KEYS.includes(urlStyle) ? urlStyle : readStored(STYLE_KEY, 'real');
  currentStyle = STYLE_KEYS.includes(storedStyle) ? storedStyle : 'real';
  updateStyleButtons();
  if (currentStyle === 'real') {
    appliedStyle = 'real';
    document.body.dataset.style = 'real';
    applyStyleImages();
  } else {
    setStyle(currentStyle, { initial: true });
  }

  loadLayout();

  hintTimer = setTimeout(() => hint.classList.add('is-hidden'), 7000);

  setInterval(() => {
    if (demoWeather !== 'auto') return;
    if (resolveScene('auto') !== sceneNow) {
      applyWeatherChoice('auto', { persist: false, silent: true });
    }
  }, 60000);
})();
