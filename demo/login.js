/* 登录页原型交互：密码可见性、表单提示与氛围视频控制 */
(function () {
  'use strict';

  const form = document.getElementById('loginForm');
  const accountInput = document.getElementById('loginAccount');
  const passwordInput = document.getElementById('loginPassword');
  const passwordToggle = document.getElementById('passwordToggle');
  const rememberDevice = document.getElementById('rememberDevice');
  const forgotPassword = document.getElementById('forgotPassword');
  const submitButton = document.getElementById('loginSubmit');
  const demoEnter = document.getElementById('demoEnter');
  const status = document.getElementById('loginStatus');
  const video = document.querySelector('video[data-ambient]');
  const reducedMotion = window.matchMedia('(prefers-reduced-motion: reduce)');
  const rememberedKey = 'teacher-workbench-remembered-account';

  function setStatus(message, isError) {
    if (!status) return;
    status.textContent = message || '';
    status.classList.toggle('error', Boolean(isError));
  }

  function goToWorkbench() {
    let showDesk = true;
    try {
      showDesk = window.localStorage.getItem('teacherDeskHomeEnabled') !== '0';
    } catch (error) {
      showDesk = true;
    }
    window.location.href = showDesk ? 'desk/index.html' : 'index.html?view=today';
  }

  function readRememberedAccount() {
    try {
      return window.localStorage.getItem(rememberedKey) || '';
    } catch (error) {
      return '';
    }
  }

  function saveRememberedAccount(value) {
    try {
      if (value) window.localStorage.setItem(rememberedKey, value);
      else window.localStorage.removeItem(rememberedKey);
    } catch (error) {
      /* 本地存储不可用时，登录页仍可正常体验。 */
    }
  }

  const rememberedAccount = readRememberedAccount();
  if (rememberedAccount && accountInput) {
    accountInput.value = rememberedAccount;
    if (rememberDevice) rememberDevice.checked = true;
  }

  if (passwordToggle && passwordInput) {
    passwordToggle.addEventListener('click', function () {
      const shouldShow = passwordInput.type === 'password';
      passwordInput.type = shouldShow ? 'text' : 'password';
      passwordToggle.textContent = shouldShow ? '隐藏' : '显示';
      passwordToggle.setAttribute('aria-label', shouldShow ? '隐藏密码' : '显示密码');
      passwordToggle.setAttribute('aria-pressed', String(shouldShow));
      passwordInput.focus();
    });
  }

  if (forgotPassword) {
    forgotPassword.addEventListener('click', function () {
      setStatus('原型环境暂不提供找回流程；正式版将使用本机恢复码或二次验证。', false);
    });
  }

  if (demoEnter) {
    demoEnter.addEventListener('click', function () {
      setStatus('正在打开演示工作台…', false);
      window.setTimeout(goToWorkbench, 220);
    });
  }

  if (form) {
    form.addEventListener('submit', function (event) {
      event.preventDefault();
      const account = accountInput ? accountInput.value.trim() : '';
      const password = passwordInput ? passwordInput.value : '';

      if (!account || !password) {
        setStatus('请先填写账号和密码，或直接点击下方“免登录体验原型”。', true);
        if (!account && accountInput) accountInput.focus();
        else if (!password && passwordInput) passwordInput.focus();
        return;
      }

      saveRememberedAccount(rememberDevice && rememberDevice.checked ? account : '');
      setStatus('原型环境，正在进入工作台…', false);

      if (submitButton) {
        submitButton.disabled = true;
        const label = submitButton.querySelector('span');
        if (label) label.textContent = '正在进入…';
      }

      window.setTimeout(goToWorkbench, 650);
    });
  }

  function syncVideoPlayback() {
    if (!video) return;
    if (document.hidden || reducedMotion.matches) video.pause();
    else video.play().catch(function () {});
  }

  syncVideoPlayback();
  document.addEventListener('visibilitychange', syncVideoPlayback);
  if (typeof reducedMotion.addEventListener === 'function') {
    reducedMotion.addEventListener('change', syncVideoPlayback);
  } else if (typeof reducedMotion.addListener === 'function') {
    reducedMotion.addListener(syncVideoPlayback);
  }

  if (video) {
    video.addEventListener('error', function () {
      document.documentElement.classList.add('ambient-video-unavailable');
    });
  }
})();
