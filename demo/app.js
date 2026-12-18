const labels = {
  today: '今日工作台',
  teaching: '一周课表',
  lesson: '备课中心',
  term: '学期计划',
  assignments: '作业中心',
  exams: '考试与学情',
  research: '教学教研',
  resources: '资源库',
  roster: '学生名册',
  classwork: '班级工作',
  growth: '成长档案',
  activities: '教育活动',
  application: '申报中心',
  knowledge: '知识库',
  settings: '设置'
};

const groupLabels = { teaching: '教学', class: '班级', growth: '成长' };
const navLabels = { seating: '座位表', family: '家校沟通', dynamics: '学生动态', weekly: '班级周报' };
const viewGroups = {
  teaching: 'teaching', lesson: 'teaching', term: 'teaching', assignments: 'teaching',
  exams: 'teaching', research: 'teaching', resources: 'teaching',
  roster: 'class', classwork: 'class', growth: 'growth', activities: 'growth'
};

const appShell = document.querySelector('.app-shell');
const sidebar = document.getElementById('appSidebar');
const sidebarToggle = document.getElementById('sidebarToggle');
const sidebarReveal = document.getElementById('sidebarReveal');
const mobileMenuToggle = document.getElementById('mobileMenuToggle');
const sidebarStorageKey = 'teacherWorkbenchSidebarCollapsed';

function setSidebarCollapsed(collapsed, persist = true) {
  if (!appShell) return;
  appShell.classList.toggle('sidebar-collapsed', collapsed);
  if (sidebar) {
    sidebar.setAttribute('aria-hidden', String(collapsed));
    sidebar.inert = collapsed;
  }
  [sidebarToggle, sidebarReveal, mobileMenuToggle].forEach(button => {
    if (!button) return;
    button.setAttribute('aria-expanded', String(!collapsed));
  });
  if (sidebarToggle) {
    sidebarToggle.setAttribute('aria-label', collapsed ? '显示菜单' : '隐藏菜单');
    sidebarToggle.title = collapsed ? '显示菜单' : '隐藏菜单';
  }
  if (persist) {
    try { localStorage.setItem(sidebarStorageKey, collapsed ? '1' : '0'); } catch (error) {}
  }
}

const mobileSidebarQuery = window.matchMedia('(max-width: 720px)');
let sidebarCollapsed = mobileSidebarQuery.matches;
try {
  const storedSidebarState = localStorage.getItem(sidebarStorageKey);
  if (!mobileSidebarQuery.matches) sidebarCollapsed = storedSidebarState === '1';
} catch (error) {
  sidebarCollapsed = mobileSidebarQuery.matches;
}
setSidebarCollapsed(sidebarCollapsed, false);
mobileSidebarQuery.addEventListener('change', event => {
  if (event.matches) setSidebarCollapsed(true, false);
});
sidebarToggle?.addEventListener('click', () => setSidebarCollapsed(true));
sidebarReveal?.addEventListener('click', () => setSidebarCollapsed(false));
mobileMenuToggle?.addEventListener('click', () => setSidebarCollapsed(false));

const sectionNames = {
  cover: '封面',
  toc: '目录',
  list: '材料清单',
  profile: '个人简介',
  career: '工作经历',
  education: '学历学位',
  title: '职称与任职',
  honor: '综合荣誉',
  award: '教学获奖',
  activity: '教育活动佐证',
  research: '科研学术',
  training: '培训研修',
  custom: '自定义章节'
};

const windowLabels = {
  rolling5: '近五年 · 滚动',
  rolling3: '近三年 · 滚动',
  since_title: '任现职以来',
  all: '全部材料'
};

const emphasisLabels = {
  teaching: '教学型',
  research: '科研型',
  education: '育人型',
  balanced: '综合型'
};

let toastTimer = null;
function showToast(message) {
  const toast = document.getElementById('toast');
  toast.textContent = message;
  toast.classList.add('show');
  clearTimeout(toastTimer);
  toastTimer = setTimeout(() => toast.classList.remove('show'), 2600);
}

function ensureNavGroupOpen(group) {
  const item = document.querySelector('.nav-group[data-group="' + group + '"]');
  if (!item || item.classList.contains('open')) return;
  item.classList.add('open');
  item.querySelector('[data-group-toggle]')?.setAttribute('aria-expanded', 'true');
}

function switchView(view, options = {}) {
  const target = document.getElementById('view-' + view);
  if (!target) return;
  document.querySelectorAll('.view').forEach(el => el.classList.toggle('active', el === target));
  const navId = options.navId || (view === 'teaching' ? 'timetable' : view);
  document.querySelectorAll('.nav-item, .nav-child').forEach(el => el.classList.toggle('active', el.dataset.navId === navId));
  const group = viewGroups[view];
  if (group) ensureNavGroupOpen(group);
  const pageLabel = navLabels[navId] || labels[view] || '教师工作台';
  document.getElementById('crumbText').textContent = group ? groupLabels[group] + ' / ' + pageLabel : pageLabel;
  window.scrollTo({ top: 0, behavior: options.instant ? 'auto' : 'smooth' });
  if (options.scroll) {
    setTimeout(() => document.getElementById(options.scroll)?.scrollIntoView({ behavior: 'smooth', block: 'start' }), 120);
  }
  if (window.matchMedia('(max-width: 720px)').matches) setSidebarCollapsed(true);
  try { history.replaceState(null, '', '#' + view + (navId !== view ? '@' + navId : '')); } catch (error) {}
}

document.querySelectorAll('.nav-child').forEach(btn => {
  btn.addEventListener('click', event => {
    event.stopPropagation();
    switchView(btn.dataset.view, { navId: btn.dataset.navId, scroll: btn.dataset.scroll });
  });
});

document.querySelectorAll('.nav-item:not(.nav-group-toggle)').forEach(btn => {
  btn.addEventListener('click', () => switchView(btn.dataset.view, { navId: btn.dataset.navId }));
});

document.querySelectorAll('.nav-group-toggle').forEach(btn => {
  btn.addEventListener('click', () => {
    if (window.innerWidth <= 1000 && window.innerWidth > 720) {
      switchView(btn.dataset.firstView, { navId: btn.dataset.firstView });
      return;
    }
    const group = btn.closest('.nav-group');
    const open = !group.classList.contains('open');
    group.classList.toggle('open', open);
    btn.setAttribute('aria-expanded', String(open));
  });
});

document.addEventListener('click', event => {
  const nav = event.target.closest('[data-nav]');
  if (nav) {
    switchView(nav.dataset.nav);
    return;
  }
  const toast = event.target.closest('[data-toast]');
  if (toast) {
    showToast(toast.dataset.toast);
  }
});

const growthFilters = document.getElementById('growthFilters');
if (growthFilters) {
  const notes = {
    recent3: '当前口径：2023-01-01 至 2026-12-02 · 滚动三年',
    recent5: '当前口径：2021-12-03 至 2026-12-02 · 滚动五年',
    all: '当前口径：任现职以来 · 2018-09-01 至今',
    custom: '当前口径：自定义区间 · 演示视图显示全部材料'
  };
  const updateGrowth = windowKey => {
    const rows = [...document.querySelectorAll('.record-row')];
    const visible = rows.filter(row => {
      const scopes = (row.dataset.window || '').split(/\s+/);
      return windowKey === 'custom' || scopes.includes(windowKey);
    });
    rows.forEach(row => row.classList.toggle('hidden', !visible.includes(row)));
    document.getElementById('growthCount').textContent = '显示 ' + visible.length + ' / ' + rows.length + ' 项';
    document.getElementById('growthNote').textContent = notes[windowKey];
  };
  growthFilters.addEventListener('click', event => {
    const button = event.target.closest('.chip');
    if (!button) return;
    growthFilters.querySelectorAll('.chip').forEach(chip => chip.classList.remove('active'));
    button.classList.add('active');
    updateGrowth(button.dataset.window);
  });
  updateGrowth('recent3');
}

document.querySelectorAll('.category-row').forEach(row => {
  row.addEventListener('click', () => {
    document.querySelectorAll('.category-row').forEach(item => item.classList.remove('active'));
    row.classList.add('active');
    showToast('演示：已切换到「' + row.querySelector('span').textContent + '」分类');
  });
});

function updateComposer() {
  const sections = [...document.querySelectorAll('[data-section]')].filter(input => input.checked);
  const materials = [...document.querySelectorAll('[data-material]')].filter(input => input.checked);
  const windowValue = document.getElementById('timeWindow')?.value || 'rolling5';
  const emphasis = document.querySelector('#emphasisChips .chip.active')?.dataset.emphasis || 'teaching';

  const sectionsBadge = document.getElementById('previewSections');
  if (sectionsBadge) sectionsBadge.textContent = sections.length + ' 个板块';
  const materialCount = document.getElementById('previewMaterials');
  if (materialCount) materialCount.textContent = materials.length + ' 项';
  const windowText = document.getElementById('previewWindow');
  if (windowText) windowText.textContent = windowLabels[windowValue] || windowValue;

  const toc = document.getElementById('previewToc');
  if (toc) {
    toc.innerHTML = sections.slice(0, 9).map((input, index) => {
      const key = input.dataset.section;
      const page = 1 + index * 3;
      return '<div><span>' + (index + 1) + '. ' + (sectionNames[key] || key) + '</span><b>' + page + '</b></div>';
    }).join('');
  }

  const hint = document.querySelector('.preview-warning p');
  if (hint) {
    hint.textContent = '当前侧重「' + (emphasisLabels[emphasis] || emphasis) + '」，已选 ' + materials.length + ' 项材料；有 2 项日期待确认。';
  }
}

document.querySelectorAll('[data-section]').forEach(input => {
  input.addEventListener('change', () => {
    const item = input.closest('.section-item');
    item?.classList.toggle('checked', input.checked);
    updateComposer();
  });
});

document.querySelectorAll('[data-material]').forEach(input => {
  input.addEventListener('change', updateComposer);
});

document.getElementById('timeWindow')?.addEventListener('change', updateComposer);

document.querySelectorAll('#emphasisChips .chip').forEach(button => {
  button.addEventListener('click', () => {
    document.querySelectorAll('#emphasisChips .chip').forEach(chip => chip.classList.remove('active'));
    button.classList.add('active');
    updateComposer();
  });
});

updateComposer();

const generateModal = document.getElementById('generateModal');
const generationSteps = document.getElementById('generationSteps');
const genResult = document.getElementById('genResult');
const startGenerate = document.getElementById('startGenerate');
const cancelGenerate = document.getElementById('cancelGenerate');
const closeGenerate = document.getElementById('closeGenerate');
let generating = false;

function resetGeneration() {
  generating = false;
  startGenerate.disabled = false;
  startGenerate.textContent = '开始生成';
  genResult.classList.remove('show');
  document.querySelectorAll('.gen-step').forEach(step => step.classList.remove('done'));
}

function openGenerateModal() {
  resetGeneration();
  generateModal.classList.add('open');
  generateModal.setAttribute('aria-hidden', 'false');
}
function closeGenerateModal() {
  if (generating) return;
  generateModal.classList.remove('open');
  generateModal.setAttribute('aria-hidden', 'true');
}

document.getElementById('openGenerate')?.addEventListener('click', openGenerateModal);
document.getElementById('generateFromPreview')?.addEventListener('click', openGenerateModal);
closeGenerate?.addEventListener('click', closeGenerateModal);
cancelGenerate?.addEventListener('click', closeGenerateModal);
generateModal?.addEventListener('click', event => {
  if (event.target === generateModal) closeGenerateModal();
});

startGenerate?.addEventListener('click', () => {
  if (startGenerate.textContent === '完成') {
    closeGenerateModal();
    return;
  }
  if (generating) return;
  generating = true;
  startGenerate.disabled = true;
  startGenerate.textContent = '生成中…';
  genResult.classList.remove('show');
  const steps = [...document.querySelectorAll('.gen-step')];
  steps.forEach(step => step.classList.remove('done'));
  steps.forEach((step, index) => {
    setTimeout(() => {
      step.classList.add('done');
      if (index === steps.length - 1) {
        setTimeout(() => {
          genResult.classList.add('show');
          startGenerate.textContent = '完成';
          generating = false;
          startGenerate.disabled = false;
        }, 450);
      }
    }, 650 * (index + 1));
  });
});

const aiToggle = document.getElementById('aiToggle');
const aiPanel = document.getElementById('aiPanel');
aiToggle?.addEventListener('change', () => {
  aiPanel?.classList.toggle('enabled', aiToggle.checked);
  showToast(aiToggle.checked ? '演示：AI 已启用，请确认 API 配置' : '演示：AI 已关闭，核心功能不受影响');
});

document.querySelectorAll('#aiProviderTabs .tab').forEach(tab => {
  tab.addEventListener('click', () => {
    document.querySelectorAll('#aiProviderTabs .tab').forEach(item => item.classList.remove('active'));
    tab.classList.add('active');
    const school = tab.dataset.aiProvider === 'school';
    const inputs = document.querySelectorAll('#aiPanel .field input');
    if (school) {
      inputs[1].value = 'https://ai.school.example/v1';
      inputs[2].value = 'school-token-demo';
      inputs[3].value = 'school-chat-model';
      showToast('演示：学校统一 API 为预留模式');
    } else {
      inputs[1].value = 'https://api.example.com/v1';
      inputs[2].value = 'sk-demo-1234567890';
      inputs[3].value = 'chat-model';
    }
  });
});

document.getElementById('testAi')?.addEventListener('click', () => {
  showToast('演示：连接测试通过，模型可用');
});

document.getElementById('connectIma')?.addEventListener('click', () => {
  showToast('演示：请先在设置中配置腾讯 ima 接入方式');
});

const classCards = [...document.querySelectorAll('.class-card')];
classCards.forEach(card => {
  card.addEventListener('click', () => {
    classCards.forEach(item => item.classList.toggle('active', item === card));
    document.getElementById('classDetailTitle').textContent = card.dataset.className;
    document.getElementById('classDetailMeta').textContent = card.dataset.classMeta;
  });
});

const classTabs = document.getElementById('classTabs');
if (classTabs) {
  classTabs.addEventListener('click', event => {
    const tab = event.target.closest('[data-class-tab]');
    if (!tab) return;
    classTabs.querySelectorAll('[data-class-tab]').forEach(item => item.classList.toggle('active', item === tab));
    document.querySelectorAll('[data-class-panel]').forEach(panel => {
      panel.classList.toggle('active', panel.dataset.classPanel === tab.dataset.classTab);
    });
  });
}

const importModal = document.getElementById('importModal');
function openImportModal() {
  closeGenerateModal();
  importModal?.classList.add('open');
  importModal?.setAttribute('aria-hidden', 'false');
}
function closeImportModal() {
  importModal?.classList.remove('open');
  importModal?.setAttribute('aria-hidden', 'true');
}

document.getElementById('openImportStudents')?.addEventListener('click', openImportModal);
document.getElementById('openImportStudents2')?.addEventListener('click', openImportModal);
document.getElementById('closeImport')?.addEventListener('click', closeImportModal);
document.getElementById('cancelImport')?.addEventListener('click', closeImportModal);
document.getElementById('startImport')?.addEventListener('click', () => {
  closeImportModal();
  showToast('演示：学生名单导入完成，共 46 条记录');
});
importModal?.addEventListener('click', event => {
  if (event.target === importModal) closeImportModal();
});

const PROTOTYPE_TODAY = '2026-12-02';
const pad = value => String(value).padStart(2, '0');
const escapeHtml = value => String(value).replace(/[&<>"']/g, char => ({
  '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;'
}[char]));

const timetablePeriods = [
  { label: '早测', time: '07:10—07:50', type: 'morning-test' },
  { label: '第 1 节', time: '08:00—08:40', type: 'regular' },
  { label: '第 2 节', time: '08:50—09:30', type: 'regular' },
  { label: '第 3 节', time: '10:00—10:40', type: 'regular' },
  { label: '第 4 节', time: '10:50—11:30', type: 'regular' },
  { label: '第 5 节', time: '14:20—15:00', type: 'regular' },
  { label: '第 6 节', time: '15:10—15:50', type: 'regular' },
  { label: '第 7 节', time: '16:00—16:40', type: 'regular' },
  { label: '晚修', time: '19:00—20:30', type: 'evening-study' }
];
const timetableWeekdays = ['周一', '周二', '周三', '周四', '周五', '周日'];
const timetableClasses = [
  { name: '高一（1）班', short: '高一1班', room: '301' },
  { name: '高一（2）班', short: '高一2班', room: '302' },
  { name: '高一（3）班', short: '高一3班', room: '302' },
  { name: '高一（4）班', short: '高一4班', room: '304' },
  { name: '高一（5）班', short: '高一5班', room: '305' },
  { name: '高一（6）班', short: '高一6班', room: '306' }
];
const timetablePatterns = [
  ['语文', '数学', '英语', '物理', '化学', '政治', '体育'],
  ['数学', '语文', '英语', '化学', '生物', '历史', '自习'],
  ['英语', '物理', '语文', '数学', '地理', '体育', '信息技术'],
  ['数学', '化学', '语文', '英语', '生物', '政治', '自习'],
  ['语文', '英语', '数学', '物理', '历史', '体育', '艺术']
];
const timetableSubjectTeachers = {
  数学: '张老师', 英语: '李老师', 物理: '王老师', 化学: '赵老师',
  生物: '周老师', 政治: '陈老师', 历史: '孙老师', 地理: '吴老师',
  体育: '郑老师', 信息技术: '许老师', 艺术: '刘老师'
};
const timetableChineseAlternates = ['黄老师', '许老师', '何老师', '刘老师'];
const timetableToday = new Date(PROTOTYPE_TODAY + 'T00:00:00');
const timetableWeekday = timetableToday.getDay();
const timetableTodayIndex = timetableWeekday === 0 ? 5 : (timetableWeekday === 6 ? -1 : timetableWeekday - 1);
const timetableBaseMonday = new Date(timetableToday);
timetableBaseMonday.setDate(timetableBaseMonday.getDate() - (timetableWeekday === 0 ? 6 : timetableWeekday - 1));

const timetableRegularPeriods = timetablePeriods.filter(period => period.type === 'regular');

function timetableSpecialTeacher(periodType, classIndex, dayIndex) {
  if (periodType === 'morning-test') {
    if ((classIndex === 2 && dayIndex === 0) || (classIndex === 4 && dayIndex === 2)) return '林老师';
    return '班主任';
  }
  if (periodType === 'evening-study') {
    if ((classIndex === 2 && dayIndex === 5) || (classIndex === 4 && dayIndex === 3)) return '林老师';
    return '值班教师';
  }
  return '';
}

const timetableEntries = [];
timetableClasses.forEach((cls, classIndex) => {
  timetableWeekdays.forEach((day, dayIndex) => {
    const pattern = timetablePatterns[dayIndex];
    timetablePeriods.forEach((period, periodIndex) => {
      if (dayIndex === 5 && period.type !== 'evening-study') return;
      const special = period.type !== 'regular';
      const regularIndex = timetableRegularPeriods.indexOf(period);
      const subject = special
        ? (period.type === 'morning-test' ? '早测' : '晚修')
        : pattern[(regularIndex + classIndex * 2) % pattern.length];
      const teacher = special
        ? timetableSpecialTeacher(period.type, classIndex, dayIndex)
        : subject === '自习'
          ? ''
          : subject === '语文'
            ? ((classIndex === 2 || classIndex === 4) ? '林老师' : timetableChineseAlternates[classIndex % timetableChineseAlternates.length])
            : (timetableSubjectTeachers[subject] || '任课教师');
      timetableEntries.push({
        classIndex, className: cls.name, classShort: cls.short, room: cls.room,
        dayIndex, periodIndex, periodType: period.type, subject, teacher
      });
    });
  });
});

let timetableScope = 'personal';
let timetableClassIndex = 2;
let timetableGradeDay = timetableTodayIndex;
let timetableWeekOffset = 0;

const timetableGrid = document.getElementById('timetableGrid');
const timetableScopes = document.getElementById('timetableScopes');
const timetableTarget = document.getElementById('timetableTarget');
const timetableSummary = document.getElementById('timetableSummary');
const timetableDayRow = document.getElementById('timetableDayRow');
const timetableDays = document.getElementById('timetableDays');
const timetableWeekLabel = document.getElementById('timetableWeekLabel');
const timetableDateLabel = document.getElementById('timetableDateLabel');

function timetableDateText(date) {
  return pad(date.getMonth() + 1) + '.' + pad(date.getDate());
}

function updateTimetableWeek() {
  const monday = new Date(timetableBaseMonday);
  monday.setDate(monday.getDate() + timetableWeekOffset * 7);
  const sunday = new Date(monday);
  sunday.setDate(sunday.getDate() + 6);
  if (timetableWeekLabel) timetableWeekLabel.textContent = '第 ' + (14 + timetableWeekOffset) + ' 周';
  if (timetableDateLabel) timetableDateLabel.textContent = timetableDateText(monday) + '—' + timetableDateText(sunday);
}

function timetableCourse(entry, context) {
  if (!entry) return '<span class="tt-empty">—</span>';
  const own = entry.teacher === '林老师';
  const teacher = entry.teacher || '自主学习';
  const meta = context === 'personal' ? entry.classShort : teacher;
  const extra = context === 'class' ? entry.room : (context === 'personal' ? entry.room : '');
  const special = entry.periodType && entry.periodType !== 'regular';
  return '<div class="tt-course' + (special ? ' special' : '') + '"><strong>' + escapeHtml(entry.subject) + '</strong><span>' + escapeHtml(meta) + '</span>' + (extra ? '<small>' + escapeHtml(extra) + '</small>' : '') + (own && context !== 'personal' ? '<small>我的课</small>' : '') + '</div>';
}

function renderTimetableTarget() {
  if (!timetableTarget) return;
  timetableTarget.hidden = timetableScope === 'personal';
  if (timetableScope === 'class') {
    timetableTarget.innerHTML = timetableClasses.map((cls, index) => '<option value="' + index + '">' + escapeHtml(cls.name) + '</option>').join('');
    timetableTarget.value = String(timetableClassIndex);
  } else if (timetableScope === 'grade') {
    timetableTarget.innerHTML = '<option value="grade1">高一年级</option>';
  }
}

function renderTimetableSummary() {
  if (!timetableSummary) return;
  if (timetableScope === 'personal') {
    const mine = timetableEntries.filter(entry => entry.teacher === '林老师');
    const mineRegular = mine.filter(entry => entry.periodType === 'regular');
    const mineEarly = mine.filter(entry => entry.periodType === 'morning-test');
    const mineEvening = mine.filter(entry => entry.periodType === 'evening-study');
    const class3 = mineRegular.filter(entry => entry.classIndex === 2).length;
    const class5 = mineRegular.filter(entry => entry.classIndex === 4).length;
    timetableSummary.innerHTML = '<span class="summary-pill"><i></i>常规 <strong>' + mineRegular.length + '</strong> 节</span><span class="summary-pill amber"><i></i>早测 <strong>' + mineEarly.length + '</strong> 次</span><span class="summary-pill amber"><i></i>晚修 <strong>' + mineEvening.length + '</strong> 次</span><span class="summary-pill"><i></i>高一3班 <strong>' + class3 + '</strong> 节 · 高一5班 <strong>' + class5 + '</strong> 节</span>';
    return;
  }
  if (timetableScope === 'class') {
    const cls = timetableClasses[timetableClassIndex];
    const classEntries = timetableEntries.filter(entry => entry.classIndex === timetableClassIndex);
    const classRegular = classEntries.filter(entry => entry.periodType === 'regular').length;
    const classEarly = classEntries.filter(entry => entry.periodType === 'morning-test').length;
    const classEvening = classEntries.filter(entry => entry.periodType === 'evening-study').length;
    const mine = classEntries.filter(entry => entry.teacher === '林老师').length;
    timetableSummary.innerHTML = '<span class="summary-pill"><i></i>' + escapeHtml(cls.name) + ' · 常规 <strong>' + classRegular + '</strong> 节</span><span class="summary-pill amber"><i></i>早测 <strong>' + classEarly + '</strong> 次</span><span class="summary-pill amber"><i></i>晚修 <strong>' + classEvening + '</strong> 次</span><span class="summary-pill"><i></i>我的课 <strong>' + mine + '</strong> 节</span>';
    return;
  }
  const dayName = timetableWeekdays[timetableGradeDay];
  const mine = timetableEntries.filter(entry => entry.dayIndex === timetableGradeDay && entry.teacher === '林老师');
  const mineSpecial = mine.filter(entry => entry.periodType !== 'regular').length;
  timetableSummary.innerHTML = '<span class="summary-pill"><i></i>高一年级 · <strong>6</strong> 个班</span><span class="summary-pill amber"><i></i>' + dayName + '我的课 <strong>' + mine.length + '</strong> 节</span><span class="summary-pill amber"><i></i>早测/晚修 <strong>' + mineSpecial + '</strong> 节</span>';
}

function renderTimetableDays() {
  if (!timetableDays) return;
  timetableDays.innerHTML = timetableWeekdays.map((day, index) => '<button class="' + (index === timetableGradeDay ? 'active' : '') + '" data-timetable-day="' + index + '">' + day + '</button>').join('');
}

function renderTimetable() {
  if (!timetableGrid) return;
  updateTimetableWeek();
  renderTimetableTarget();
  renderTimetableSummary();
  renderTimetableDays();
  if (timetableDayRow) timetableDayRow.hidden = timetableScope !== 'grade';

  const currentWeek = timetableWeekOffset === 0;
  let html = '';
  timetableGrid.classList.toggle('grade-view', timetableScope === 'grade');

  if (timetableScope === 'grade') {
    html += '<div class="tt-corner">班级</div>';
    timetableClasses.forEach(cls => {
      html += '<div class="tt-day"><strong>' + escapeHtml(cls.short) + '</strong><span>' + escapeHtml(cls.room) + '</span></div>';
    });
    timetablePeriods.forEach((period, periodIndex) => {
      html += '<div class="tt-period' + (period.type !== 'regular' ? ' special' : '') + '"><strong>' + period.label + '</strong><span>' + period.time + '</span></div>';
      timetableClasses.forEach((cls, classIndex) => {
        const entry = timetableEntries.find(item => item.classIndex === classIndex && item.dayIndex === timetableGradeDay && item.periodIndex === periodIndex);
        const special = entry?.periodType && entry.periodType !== 'regular';
        html += '<div class="tt-cell' + (entry?.teacher === '林老师' ? ' mine' : '') + (special ? ' special' : '') + '">' + timetableCourse(entry, 'grade') + '</div>';
      });
    });
    timetableGrid.innerHTML = html;
    return;
  }

  html += '<div class="tt-corner">节次</div>';
  timetableWeekdays.forEach((day, dayIndex) => {
    const isToday = currentWeek && dayIndex === timetableTodayIndex;
    html += '<div class="tt-day' + (isToday ? ' today' : '') + (dayIndex === 5 ? ' sunday' : '') + '"><strong>' + day + '</strong><span>' + (dayIndex === 5 ? '晚修' : (isToday ? '今天' : '')) + '</span></div>';
  });
  timetablePeriods.forEach((period, periodIndex) => {
    html += '<div class="tt-period' + (period.type !== 'regular' ? ' special' : '') + '"><strong>' + period.label + '</strong><span>' + period.time + '</span></div>';
    timetableWeekdays.forEach((day, dayIndex) => {
      const entries = timetableEntries.filter(entry => entry.dayIndex === dayIndex && entry.periodIndex === periodIndex && (timetableScope === 'personal' ? entry.teacher === '林老师' : entry.classIndex === timetableClassIndex));
      const entry = entries[0];
      const mine = entry?.teacher === '林老师';
      const special = entry?.periodType && entry.periodType !== 'regular';
      html += '<div class="tt-cell' + (mine ? ' mine' : '') + (special ? ' special' : '') + (currentWeek && dayIndex === timetableTodayIndex ? ' today' : '') + '">' + timetableCourse(entry, timetableScope) + '</div>';
    });
  });
  timetableGrid.innerHTML = html;
}

timetableScopes?.addEventListener('click', event => {
  const button = event.target.closest('[data-timetable-scope]');
  if (!button) return;
  timetableScope = button.dataset.timetableScope;
  timetableScopes.querySelectorAll('[data-timetable-scope]').forEach(item => {
    const active = item === button;
    item.classList.toggle('active', active);
    item.setAttribute('aria-selected', String(active));
  });
  renderTimetable();
});

timetableTarget?.addEventListener('change', event => {
  if (timetableScope !== 'class') return;
  timetableClassIndex = Number(event.target.value);
  renderTimetable();
});

timetableDays?.addEventListener('click', event => {
  const button = event.target.closest('[data-timetable-day]');
  if (!button) return;
  timetableGradeDay = Number(button.dataset.timetableDay);
  renderTimetable();
});

document.getElementById('timetablePrev')?.addEventListener('click', () => {
  timetableWeekOffset -= 1;
  renderTimetable();
});

document.getElementById('timetableNext')?.addEventListener('click', () => {
  timetableWeekOffset += 1;
  renderTimetable();
});

const previewParams = new URLSearchParams(location.search);
if (['personal', 'class', 'grade'].includes(previewParams.get('scope'))) timetableScope = previewParams.get('scope');
if (previewParams.get('class') !== null) {
  const previewClass = Number(previewParams.get('class'));
  if (Number.isInteger(previewClass) && previewClass >= 0 && previewClass < timetableClasses.length) timetableClassIndex = previewClass;
}
timetableScopes?.querySelectorAll('[data-timetable-scope]').forEach(item => {
  const active = item.dataset.timetableScope === timetableScope;
  item.classList.toggle('active', active);
  item.setAttribute('aria-selected', String(active));
});
renderTimetable();

let calendarCursor = { year: 2026, month: 11 };
let selectedCalendarDate = PROTOTYPE_TODAY;
const scheduleEvents = [
  { date: '2026-12-02', time: '08:00', title: '语文 ·《故都的秋》', meta: '高一（3）班 · 教学楼 302', tag: '课文精读', tone: '' },
  { date: '2026-12-02', time: '10:10', title: '备课组活动', meta: '高一语文备课组 · 教研楼 201', tag: '集体备课', tone: '' },
  { date: '2026-12-02', time: '14:20', title: '语文 · 作文讲评', meta: '高一（5）班 · 教学楼 305', tag: '过程记录', tone: '' },
  { date: '2026-12-02', time: '16:30', title: '班主任例会', meta: '年级组办公室', tag: '班级工作', tone: 'amber' },
  { date: '2026-12-05', time: '09:00', title: '市级公开课试讲', meta: '教研楼录播室 · 需补现场照片', tag: '教学活动', tone: '' },
  { date: '2026-12-10', time: '14:00', title: '继续教育学时补录', meta: '教师发展中心 · 材料待核验', tag: '待办', tone: 'amber' },
  { date: '2026-12-18', time: '15:30', title: '班主任周报归档', meta: '高一（3）班 · 本周材料', tag: '班级工作', tone: 'teal' }
];

function dateKey(year, month, day) {
  return year + '-' + pad(month + 1) + '-' + pad(day);
}

function renderCalendar() {
  const grid = document.getElementById('calendarGrid');
  if (!grid) return;
  const { year, month } = calendarCursor;
  document.getElementById('calendarMonth').textContent = year + ' 年 ' + (month + 1) + ' 月';
  const firstDay = new Date(year, month, 1).getDay();
  const offset = (firstDay + 6) % 7;
  const days = new Date(year, month + 1, 0).getDate();
  let html = '<span class="calendar-day blank"></span>'.repeat(offset);
  for (let day = 1; day <= days; day += 1) {
    const key = dateKey(year, month, day);
    const hasEvent = scheduleEvents.some(event => event.date === key);
    const classes = ['calendar-day'];
    if (key === PROTOTYPE_TODAY) classes.push('today');
    if (key === selectedCalendarDate) classes.push('selected');
    html += '<button class="' + classes.join(' ') + '" data-calendar-date="' + key + '" aria-label="' + key + '">' + day +
      (hasEvent ? '<span class="calendar-dot"></span>' : '') + '</button>';
  }
  grid.innerHTML = html;
}

function renderAgenda() {
  const list = document.getElementById('agendaList');
  const title = document.getElementById('selectedDateTitle');
  if (!list || !title) return;
  const [year, month, day] = selectedCalendarDate.split('-').map(Number);
  title.textContent = month + ' 月 ' + day + ' 日' + (selectedCalendarDate === PROTOTYPE_TODAY ? ' · 今天' : '');
  const events = scheduleEvents
    .filter(event => event.date === selectedCalendarDate)
    .sort((a, b) => a.time.localeCompare(b.time));
  if (!events.length) {
    list.innerHTML = '<div class="agenda-empty">这一天还没有安排，点击“添加日程”记录待办或教学活动。</div>';
    return;
  }
  list.innerHTML = events.map(event => '<div class="timeline-item">' +
    '<div class="time">' + escapeHtml(event.time) + '</div>' +
    '<div class="line"></div>' +
    '<div class="event"><div class="event-title">' + escapeHtml(event.title) + '</div>' +
    '<div class="event-meta">' + escapeHtml(event.meta) + '</div>' +
    (event.tag ? '<span class="tag ' + escapeHtml(event.tone || '') + '">' + escapeHtml(event.tag) + '</span>' : '') +
    '</div></div>').join('');
}

document.getElementById('calendarGrid')?.addEventListener('click', event => {
  const day = event.target.closest('[data-calendar-date]');
  if (!day) return;
  selectedCalendarDate = day.dataset.calendarDate;
  const [year, month] = selectedCalendarDate.split('-').map(Number);
  calendarCursor = { year, month: month - 1 };
  renderCalendar();
  renderAgenda();
});

function shiftCalendar(delta) {
  const next = new Date(calendarCursor.year, calendarCursor.month + delta, 1);
  calendarCursor = { year: next.getFullYear(), month: next.getMonth() };
  selectedCalendarDate = dateKey(calendarCursor.year, calendarCursor.month, 1);
  renderCalendar();
  renderAgenda();
}

document.getElementById('prevMonth')?.addEventListener('click', () => shiftCalendar(-1));
document.getElementById('nextMonth')?.addEventListener('click', () => shiftCalendar(1));

let todos = [
  { id: 1, text: '批改高一（3）班作文', meta: '2 项作业待批', due: '今天 17:00', done: false },
  { id: 2, text: '补录公开课过程照片', meta: '教学活动 · 佐证材料', due: '今天 18:00', done: false },
  { id: 3, text: '核对继续教育学时证明', meta: '成长档案 · 待核验', due: '明天 09:00', done: false },
  { id: 4, text: '整理高一（3）班班主任周报', meta: '班级工作 · 本周', due: '周五 16:00', done: false },
  { id: 5, text: '更新个人简介中的工作经历', meta: '申报材料 · 个人简介', due: '12.15', done: false }
];

function renderTodos() {
  const list = document.getElementById('todoList');
  if (!list) return;
  const pending = todos.filter(todo => !todo.done);
  list.innerHTML = todos.map(todo => '<label class="todo-item ' + (todo.done ? 'done' : '') + '">' +
    '<input type="checkbox" data-todo-id="' + todo.id + '"' + (todo.done ? ' checked' : '') + '>' +
    '<span class="todo-copy"><strong>' + escapeHtml(todo.text) + '</strong><small>' + escapeHtml(todo.meta) + '</small></span>' +
    '<span class="todo-due">' + escapeHtml(todo.due) + '</span></label>').join('');
  document.getElementById('todoSummary').textContent = pending.length + ' 项未完成';
  document.getElementById('todoSummary').className = 'badge ' + (pending.length ? 'amber' : 'good');
  document.getElementById('todoStatCount').textContent = pending.length;
  document.getElementById('todoStatMeta').textContent = pending.length ? (pending.length + ' 项待办 · ' + (todos.length - pending.length) + ' 项已完成') : '今日待办已全部完成';
  document.getElementById('todoNextReminder').textContent = pending.length ? ('下一提醒：' + pending[0].due) : '暂无待办提醒';
}

document.getElementById('todoList')?.addEventListener('change', event => {
  const checkbox = event.target.closest('[data-todo-id]');
  if (!checkbox) return;
  const todo = todos.find(item => item.id === Number(checkbox.dataset.todoId));
  if (!todo) return;
  todo.done = checkbox.checked;
  renderTodos();
  showToast(todo.done ? '已完成：' + todo.text : '已恢复待办：' + todo.text);
});

document.getElementById('addTodo')?.addEventListener('click', () => {
  const input = document.getElementById('todoInput');
  const text = input.value.trim();
  if (!text) {
    input.focus();
    showToast('请先填写待办内容');
    return;
  }
  todos.push({ id: Date.now(), text, meta: '手动添加', due: document.getElementById('todoReminder').value, done: false });
  input.value = '';
  renderTodos();
  showToast('已添加待办，并按设置提醒');
});

document.getElementById('testReminder')?.addEventListener('click', () => {
  const pending = todos.filter(todo => !todo.done);
  showToast(pending.length ? ('待办提醒：' + pending[0].text + ' · ' + pending[0].due) : '今日待办已全部完成');
});

const memoText = document.getElementById('memoText');
const memoStatus = document.getElementById('memoStatus');
const memoCount = document.getElementById('memoCount');
let memoTimer = null;
function updateMemoCount() {
  memoCount.textContent = memoText.value.length + ' 字';
}
if (memoText) {
  memoText.value = '下周公开课准备：\n- 确定《故都的秋》第二课时教案\n- 录制 2 段课堂片段\n- 课后收集学生活动照片，补进教育活动佐证';
  updateMemoCount();
  memoText.addEventListener('input', () => {
    updateMemoCount();
    memoStatus.textContent = '编辑中…';
    memoStatus.className = 'badge amber';
    clearTimeout(memoTimer);
    memoTimer = setTimeout(() => {
      memoStatus.textContent = '已保存';
      memoStatus.className = 'badge good';
    }, 700);
  });
}
document.getElementById('saveMemo')?.addEventListener('click', () => {
  memoStatus.textContent = '已保存';
  memoStatus.className = 'badge good';
  showToast('备忘录已保存到本地');
});
document.getElementById('clearMemo')?.addEventListener('click', () => {
  memoText.value = '';
  updateMemoCount();
  memoStatus.textContent = '已清空';
  memoStatus.className = 'badge';
  showToast('备忘录已清空');
});

let applicationState = null;
const applicationGapsDefault = [
  { level: 'red', title: '继续教育', detail: '2024 年学时证明未归档' },
  { level: 'amber', title: '公开课', detail: '建议补 2 张现场照片' },
  { level: 'amber', title: '教科研成果', detail: '论文检索页待核验' }
];

function applicationDaysLeft(deadline) {
  const today = new Date(PROTOTYPE_TODAY + 'T00:00:00');
  const due = new Date(deadline + 'T00:00:00');
  return Math.ceil((due - today) / 86400000);
}

function renderApplication() {
  const empty = document.getElementById('applicationEmpty');
  const active = document.getElementById('applicationActive');
  const label = document.getElementById('applicationStatLabel');
  const value = document.getElementById('applicationStatValue');
  const meta = document.getElementById('applicationStatMeta');
  const action = document.getElementById('applicationStatAction');
  const badge = document.getElementById('applicationBadge');
  if (!empty || !active || !label || !value || !meta || !action || !badge) return;

  if (!applicationState) {
    empty.hidden = false;
    active.hidden = true;
    label.textContent = '申报助手';
    value.textContent = '未启用';
    meta.textContent = '新建项目或加入日程后启用';
    action.textContent = '新建申报项目 →';
    badge.textContent = '未启用';
    badge.className = 'badge';
    return;
  }

  const days = applicationDaysLeft(applicationState.deadline);
  const analyzed = applicationState.analyzed;
  empty.hidden = true;
  active.hidden = false;
  label.textContent = analyzed ? '申报倒计时' : '申报待办';
  value.innerHTML = analyzed ? Math.max(days, 0) + ' <small>天</small>' : '待分析';
  meta.textContent = applicationState.name;
  action.textContent = analyzed ? '查看缺口清单 →' : '补充评审文件 →';
  badge.textContent = analyzed ? 'AI 已分析' : '待分析';
  badge.className = 'badge ' + (analyzed ? 'good' : 'amber');
  document.getElementById('applicationName').textContent = applicationState.name;
  document.getElementById('applicationMeta').textContent = analyzed
    ? '评审文件：' + applicationState.file + ' · AI 已提取 6 条标准'
    : '评审文件：尚未选择 · 请先从知识库上传评审通知';
  document.getElementById('applicationDeadline').textContent = days >= 0 ? '截止 ' + applicationState.deadline.slice(5).replace('-', '.') : '已截止';
  document.getElementById('applicationStandard').innerHTML = analyzed
    ? '<span class="dot teal"></span><div><strong>评审标准已形成</strong><small>学历资历、班主任年限、教学工作量、公开课、教科研成果、继续教育</small></div>'
    : '<span class="dot amber"></span><div><strong>评审标准尚未形成</strong><small>上传评审文件后，AI 才会提取申报条件、材料类别和硬性要求。</small></div>';
  document.getElementById('applicationProgress').style.width = (analyzed ? 68 : 0) + '%';
  document.getElementById('applicationPercent').textContent = analyzed ? '材料完整度 68%' : '材料完整度 —';
  document.getElementById('applicationGaps').innerHTML = analyzed
    ? applicationGapsDefault.map(gap => '<div><span class="dot ' + gap.level + '"></span><p><strong>' + gap.title + '</strong><small>' + gap.detail + '</small></p></div>').join('')
    : '<div><span class="dot amber"></span><p><strong>等待评审标准</strong><small>先上传职称评审、评优或推荐通知文件，再生成缺口清单。</small></p></div>';
  document.getElementById('analyzeApplication').textContent = analyzed ? '重新分析' : '上传评审文件';
}

const scheduleModal = document.getElementById('scheduleModal');
const applicationModal = document.getElementById('applicationModal');
const scheduleApplicationHint = document.getElementById('scheduleApplicationHint');

function openScheduleModal(options = {}) {
  closeGenerateModal();
  closeImportModal();
  closeApplicationModal();
  document.getElementById('scheduleDate').value = options.date || selectedCalendarDate;
  document.getElementById('scheduleTime').value = options.time || '09:00';
  document.getElementById('scheduleTitle').value = options.title || '';
  document.getElementById('scheduleCategory').value = options.category || 'teaching';
  scheduleApplicationHint.hidden = document.getElementById('scheduleCategory').value !== 'application';
  scheduleModal.classList.add('open');
  scheduleModal.setAttribute('aria-hidden', 'false');
  document.getElementById('scheduleTitle').focus();
}

function closeScheduleModal() {
  scheduleModal?.classList.remove('open');
  scheduleModal?.setAttribute('aria-hidden', 'true');
}

function openApplicationModal(prefill = null) {
  closeGenerateModal();
  closeImportModal();
  closeScheduleModal();
  const state = prefill || applicationState;
  if (state) {
    document.getElementById('applicationNameInput').value = state.name;
    document.getElementById('applicationDeadlineInput').value = state.deadline;
    if (state.file && state.file !== '暂不选择，稍后上传') document.getElementById('applicationFile').value = state.file;
  }
  applicationModal.classList.add('open');
  applicationModal.setAttribute('aria-hidden', 'false');
  document.getElementById('applicationNameInput').focus();
}

function closeApplicationModal() {
  applicationModal?.classList.remove('open');
  applicationModal?.setAttribute('aria-hidden', 'true');
}

function activateApplicationFromSchedule(title, date) {
  applicationState = {
    name: title,
    deadline: date,
    file: '暂不选择，稍后上传',
    analyzed: false,
    type: 'schedule'
  };
  renderApplication();
}

document.getElementById('openSchedule')?.addEventListener('click', () => openScheduleModal());
document.getElementById('openScheduleInline')?.addEventListener('click', () => openScheduleModal());
document.getElementById('applicationScheduleLink')?.addEventListener('click', () => openScheduleModal({ category: 'application', title: '提交职称申报材料', date: selectedCalendarDate }));
document.getElementById('closeSchedule')?.addEventListener('click', closeScheduleModal);
document.getElementById('cancelSchedule')?.addEventListener('click', closeScheduleModal);
scheduleModal?.addEventListener('click', event => {
  if (event.target === scheduleModal) closeScheduleModal();
});
document.getElementById('scheduleCategory')?.addEventListener('change', event => {
  scheduleApplicationHint.hidden = event.target.value !== 'application';
});

document.getElementById('saveSchedule')?.addEventListener('click', () => {
  const date = document.getElementById('scheduleDate').value;
  const time = document.getElementById('scheduleTime').value || '09:00';
  const title = document.getElementById('scheduleTitle').value.trim();
  const category = document.getElementById('scheduleCategory').value;
  if (!date || !title) {
    showToast('请填写日期和事项名称');
    return;
  }
  const categoryLabels = { teaching: '教学工作', classwork: '班级工作', activity: '教育活动', application: '申报事项', personal: '个人事务' };
  scheduleEvents.push({ date, time, title, meta: categoryLabels[category] + ' · ' + document.getElementById('scheduleReminder').value, tag: categoryLabels[category], tone: category === 'application' ? 'red' : '' });
  selectedCalendarDate = date;
  const [year, month] = date.split('-').map(Number);
  calendarCursor = { year, month: month - 1 };
  renderCalendar();
  renderAgenda();
  closeScheduleModal();
  if (category === 'application') {
    activateApplicationFromSchedule(title, date);
    showToast('已加入日程并启用申报待办；请上传评审文件后生成标准');
  } else {
    showToast('日程已保存，将按“' + document.getElementById('scheduleReminder').value + '”提醒');
  }
});

document.querySelectorAll('.js-open-application').forEach(button => {
  button.addEventListener('click', () => openApplicationModal());
});
document.getElementById('applicationStatAction')?.addEventListener('click', () => {
  if (!applicationState) openApplicationModal();
  else if (!applicationState.analyzed) openApplicationModal(applicationState);
  else switchView('application');
});
document.getElementById('analyzeApplication')?.addEventListener('click', () => openApplicationModal(applicationState));
document.getElementById('closeApplicationModal')?.addEventListener('click', closeApplicationModal);
document.getElementById('cancelApplicationModal')?.addEventListener('click', closeApplicationModal);
applicationModal?.addEventListener('click', event => {
  if (event.target === applicationModal) closeApplicationModal();
});

const applicationPresets = {
  title: { name: '2026 年高级教师职称申报', file: '2026 年高级教师职称评审通知.pdf' },
  honor: { name: '2026 年市级优秀教师评选', file: '市级优秀教师评选办法.pdf' },
  recommend: { name: '2026 年骨干教师推荐申报', file: '骨干教师推荐申报通知.docx' }
};
document.getElementById('applicationType')?.addEventListener('change', event => {
  const preset = applicationPresets[event.target.value];
  document.getElementById('applicationNameInput').value = preset.name;
  document.getElementById('applicationFile').value = preset.file;
});

document.getElementById('createApplication')?.addEventListener('click', () => {
  const button = document.getElementById('createApplication');
  const name = document.getElementById('applicationNameInput').value.trim();
  const deadline = document.getElementById('applicationDeadlineInput').value;
  const file = document.getElementById('applicationFile').value;
  if (!name || !deadline) {
    showToast('请填写项目名称和截止日期');
    return;
  }
  if (button.disabled) return;
  button.disabled = true;
  button.textContent = 'AI 分析中…';
  setTimeout(() => {
    const analyzed = file !== '暂不选择，稍后上传';
    applicationState = { name, deadline, file, analyzed, type: document.getElementById('applicationType').value };
    if (analyzed) {
      applicationGapsDefault.length = 0;
      applicationGapsDefault.push(
        { level: 'red', title: '继续教育', detail: '2024 年学时证明未归档' },
        { level: 'amber', title: '公开课', detail: '建议补 2 张现场照片' },
        { level: 'amber', title: '教科研成果', detail: '论文检索页待核验' }
      );
    }
    if (document.getElementById('addApplicationToSchedule').checked) {
      scheduleEvents.push({ date: deadline, time: '09:00', title: name, meta: '申报截止 · 系统提前提醒', tag: '申报截止', tone: 'red' });
      todos.unshift({ id: Date.now(), text: '核对“' + name + '”材料缺口', meta: analyzed ? 'AI 已生成 3 项缺口' : '待上传评审文件', due: '截止前 3 天', done: false });
      renderCalendar();
      renderTodos();
    }
    renderApplication();
    closeApplicationModal();
    button.disabled = false;
    button.textContent = '分析并启用';
    showToast(analyzed ? 'AI 已提取 6 条评审标准，发现 3 项材料缺口' : '申报提醒已启用，请稍后上传评审文件');
  }, 700);
});

renderCalendar();
renderAgenda();
renderTodos();
renderApplication();

const demoStudentNames = [
  '王雨桐', '李思远', '陈星宇', '赵若涵', '周子墨', '吴佳宁',
  '郑一诺', '孙可欣', '刘浩然', '何嘉怡', '黄子轩', '徐诗涵',
  '马晨曦', '朱梓萱', '胡俊熙', '郭雨欣', '高铭泽', '林悦然',
  '罗宇航', '梁思琪', '宋泽言', '谢安琪', '唐子涵', '许博文',
  '邓欣怡', '冯皓宇', '曹语桐', '彭思源', '曾梦瑶', '萧景行',
  '田甜', '董嘉树', '袁清越', '潘可薇', '蒋昊然', '蔡欣妍',
  '余承泽', '杜若溪', '叶明轩', '程诗雨', '苏念安', '魏子豪',
  '吕婉清', '丁嘉禾', '沈亦辰', '任语晴'
];
const demoRoles = {
  0: '语文课代表', 1: '班长', 4: '学习委员', 5: '体育委员',
  6: '劳动委员', 8: '数学课代表', 9: '文艺委员', 12: '小组长'
};
const students = demoStudentNames.map((name, index) => ({
  id: index + 1,
  name,
  gender: index % 2 === 0 || index === 1 ? 'boy' : 'girl',
  seat: index,
  avatar: index,
  role: demoRoles[index] || '',
  no: String(20260301 + index)
}));

const avatarPalettes = [
  { skin: '#f2c6a4', hair: '#332a26', shirt: '#6d8bea', bg: '#e8eeff' },
  { skin: '#eec09d', hair: '#5b3a2b', shirt: '#df7f91', bg: '#ffe9ee' },
  { skin: '#f6d0b2', hair: '#253d58', shirt: '#62a18f', bg: '#e3f4ee' },
  { skin: '#edbc96', hair: '#3d2e3b', shirt: '#e0a158', bg: '#fff0dd' },
  { skin: '#f4cbaa', hair: '#61452e', shirt: '#7b7ed4', bg: '#eeecff' },
  { skin: '#edc1a0', hair: '#252323', shirt: '#d78374', bg: '#ffebe8' }
];

function cuteAvatarSvg(gender, variant, isTeacher = false) {
  const palette = avatarPalettes[variant % avatarPalettes.length];
  const girl = gender === 'girl';
  const hair = girl
    ? '<path d="M15 29c0-12 7-20 17-20s17 8 17 20c-2-2-4-4-6-5-3 2-7 3-11 3s-8-1-11-3c-2 1-4 3-6 5z" fill="' + palette.hair + '"/><circle cx="15.5" cy="22" r="5" fill="' + palette.hair + '"/><circle cx="48.5" cy="22" r="5" fill="' + palette.hair + '"/>'
    : '<path d="M17 27c0-10 6-17 15-17s15 7 15 17c-4-5-8-7-15-7s-11 2-15 7z" fill="' + palette.hair + '"/>';
  return '<svg viewBox="0 0 64 64" role="img" aria-label="' + (isTeacher ? '班主任头像' : (girl ? '女生头像' : '男生头像')) + '">' +
    '<circle cx="32" cy="32" r="31" fill="' + palette.bg + '"/>' +
    '<path d="M9 64c2-13 10-20 23-20s21 7 23 20z" fill="' + palette.shirt + '"/>' +
    '<circle cx="18" cy="31" r="3.2" fill="' + palette.skin + '"/><circle cx="46" cy="31" r="3.2" fill="' + palette.skin + '"/>' +
    '<circle cx="32" cy="30" r="15" fill="' + palette.skin + '"/>' + hair +
    '<circle cx="26.3" cy="30.5" r="1.7" fill="#2c2524"/><circle cx="37.7" cy="30.5" r="1.7" fill="#2c2524"/>' +
    '<path d="M27 36c3.2 3 6.8 3 10 0" fill="none" stroke="#9c554f" stroke-width="1.7" stroke-linecap="round"/>' +
    '<circle cx="22.5" cy="35" r="2.2" fill="#ee9b9c" opacity=".58"/><circle cx="41.5" cy="35" r="2.2" fill="#ee9b9c" opacity=".58"/>' +
    (isTeacher ? '<circle cx="47" cy="14" r="4" fill="#f1b95d"/><circle cx="47" cy="14" r="1.5" fill="#fff6df"/>' : '') +
    '</svg>';
}

const teacherAvatar = document.getElementById('teacherAvatar');
if (teacherAvatar) teacherAvatar.innerHTML = cuteAvatarSvg('girl', 1, true);

const SEATS_PER_VIEW = 48;
let draggedStudentId = null;
let dragJustHappened = false;
let seatDirty = false;
const seatGrid = document.getElementById('seatGrid');

function seatLabel(seat) {
  return '第 ' + (Math.floor(seat / 8) + 1) + ' 排 · ' + pad((seat % 8) + 1) + ' 座';
}

function renderSeatGrid() {
  if (!seatGrid) return;
  const seatStudents = new Map(students.filter(student => student.seat >= 0 && student.seat < SEATS_PER_VIEW).map(student => [student.seat, student]));
  let html = '';
  for (let absoluteSeat = 0; absoluteSeat < SEATS_PER_VIEW; absoluteSeat += 1) {
    const student = seatStudents.get(absoluteSeat);
    if (student) {
      html += '<button class="seat-tile ' + student.gender + '" draggable="true" data-student-id="' + student.id + '" data-seat="' + absoluteSeat + '" title="点击查看档案，拖动调换座位">' +
        '<span class="seat-number">' + pad(absoluteSeat + 1) + '</span>' +
        '<span class="seat-avatar">' + cuteAvatarSvg(student.gender, student.avatar) + '</span>' +
        '<span class="seat-name">' + escapeHtml(student.name) + '</span>' +
        '<span class="seat-role">' + escapeHtml(student.role || (student.gender === 'girl' ? '女生' : '男生')) + '</span></button>';
    } else {
      html += '<div class="seat-tile empty" data-seat="' + absoluteSeat + '"><span class="seat-number">' + pad(absoluteSeat + 1) + '</span><span class="seat-empty-mark">＋</span><span class="seat-role">空座</span></div>';
    }
  }
  seatGrid.innerHTML = html;
  document.getElementById('seatPageMeta').textContent = '全部 ' + students.length + ' 人 · 单页显示';
  document.getElementById('seatPageLabel').textContent = '8 列 × 6 排 · ' + SEATS_PER_VIEW + ' 座';
  document.getElementById('seatDirtyState').textContent = seatDirty ? '座位已调整，尚未保存' : '拖动头像即可调换';
}

seatGrid?.addEventListener('dragstart', event => {
  const tile = event.target.closest('[data-student-id]');
  if (!tile) return;
  draggedStudentId = Number(tile.dataset.studentId);
  dragJustHappened = true;
  tile.classList.add('dragging');
  event.dataTransfer.effectAllowed = 'move';
  event.dataTransfer.setData('text/plain', String(draggedStudentId));
});
seatGrid?.addEventListener('dragover', event => {
  const target = event.target.closest('[data-seat]');
  if (!target || !draggedStudentId) return;
  event.preventDefault();
  event.dataTransfer.dropEffect = 'move';
  seatGrid.querySelectorAll('.drop-target').forEach(tile => tile.classList.remove('drop-target'));
  target.classList.add('drop-target');
});
seatGrid?.addEventListener('dragleave', event => {
  const target = event.target.closest('[data-seat]');
  if (target && !target.contains(event.relatedTarget)) target.classList.remove('drop-target');
});
seatGrid?.addEventListener('drop', event => {
  const target = event.target.closest('[data-seat]');
  if (!target || !draggedStudentId) return;
  event.preventDefault();
  const source = students.find(student => student.id === draggedStudentId);
  const targetSeat = Number(target.dataset.seat);
  const targetStudent = students.find(student => student.seat === targetSeat);
  if (!source || source.seat === targetSeat) return;
  const sourceSeat = source.seat;
  if (targetStudent) targetStudent.seat = sourceSeat;
  source.seat = targetSeat;
  seatDirty = true;
  draggedStudentId = null;
  renderSeatGrid();
  showToast(targetStudent ? '已调换 ' + source.name + ' 与 ' + targetStudent.name + ' 的座位' : '已将 ' + source.name + ' 移动到空座');
  setTimeout(() => { dragJustHappened = false; }, 80);
});
seatGrid?.addEventListener('dragend', () => {
  seatGrid.querySelectorAll('.dragging, .drop-target').forEach(tile => tile.classList.remove('dragging', 'drop-target'));
  draggedStudentId = null;
  setTimeout(() => { dragJustHappened = false; }, 80);
});
seatGrid?.addEventListener('click', event => {
  if (dragJustHappened) return;
  const tile = event.target.closest('[data-student-id]');
  if (!tile) return;
  openStudentDrawer(Number(tile.dataset.studentId));
});

document.getElementById('saveSeatChart')?.addEventListener('click', () => {
  seatDirty = false;
  renderSeatGrid();
  showToast('座位表已保存，变更已保留在本地');
});

const studentDrawer = document.getElementById('studentDrawer');

function radarPoints(values, radius) {
  return values.map((value, index) => {
    const angle = -Math.PI / 2 + (Math.PI * 2 * index) / values.length;
    const r = radius * value / 100;
    return [110 + Math.cos(angle) * r, 94 + Math.sin(angle) * r];
  });
}

function renderRadar(values) {
  const radar = document.getElementById('studentRadar');
  if (!radar) return;
  const labels = ['学习', '参与', '规范', '合作', '劳动'];
  const average = [82, 78, 86, 81, 84];
  const toPoints = points => points.map(point => point[0].toFixed(1) + ',' + point[1].toFixed(1)).join(' ');
  const grid = [25, 50, 75, 100].map(level => '<polygon class="radar-grid-line" points="' + toPoints(radarPoints(Array(5).fill(level), 66)) + '"/>').join('');
  const axes = labels.map((label, index) => {
    const angle = -Math.PI / 2 + (Math.PI * 2 * index) / labels.length;
    const x = 110 + Math.cos(angle) * 66;
    const y = 94 + Math.sin(angle) * 66;
    const lx = 110 + Math.cos(angle) * 82;
    const ly = 94 + Math.sin(angle) * 82;
    const anchor = lx < 99 ? 'end' : lx > 121 ? 'start' : 'middle';
    const labelX = anchor === 'end' ? lx - 2 : anchor === 'start' ? lx + 2 : lx;
    return '<line class="radar-axis" x1="110" y1="94" x2="' + x + '" y2="' + y + '"/><text class="radar-label" text-anchor="' + anchor + '" x="' + labelX + '" y="' + (ly + 3) + '">' + label + '</text>';
  }).join('');
  radar.innerHTML = grid + axes +
    '<polygon class="radar-average" points="' + toPoints(radarPoints(average, 66)) + '"/>' +
    '<polygon class="radar-area" points="' + toPoints(radarPoints(values, 66)) + '"/>' +
    radarPoints(values, 66).map(point => '<circle class="radar-dot" cx="' + point[0] + '" cy="' + point[1] + '" r="2.4"/>').join('');
}

function openStudentDrawer(studentId) {
  const student = students.find(item => item.id === studentId);
  if (!student || !studentDrawer) return;
  const trend = [54, 61, 58, 70, 76, 86].map((value, index) => Math.min(96, value + (student.id % 4) * 2 + index));
  const score = 88 + (student.id % 7);
  document.getElementById('studentAvatarLarge').innerHTML = cuteAvatarSvg(student.gender, student.avatar);
  document.getElementById('studentName').textContent = student.name;
  document.getElementById('studentMeta').textContent = '高一（3）班 · 学号 ' + student.no + ' · ' + (student.gender === 'girl' ? '女生' : '男生');
  document.getElementById('studentSeatBadge').textContent = seatLabel(student.seat);
  document.getElementById('studentInfoSeat').textContent = seatLabel(student.seat);
  document.getElementById('studentInfoNo').textContent = student.no;
  document.getElementById('studentScore').textContent = score;
  document.getElementById('studentEvents').textContent = 2 + (student.id % 4);
  document.getElementById('studentHomework').textContent = (94 + student.id % 6) + '%';
  document.getElementById('studentAttendance').textContent = student.id % 9 === 0 ? '97%' : '100%';
  renderRadar([score, 78 + student.id % 16, 84 + student.id % 9, 80 + student.id % 13, 82 + student.id % 12]);
  document.getElementById('studentTrend').innerHTML = trend.map(value => '<i style="height:' + value + '%"></i>').join('');
  document.getElementById('studentRecordList').innerHTML = [
    { time: '今天 09:20', title: '课堂发言积极', text: '连续两次主动回答问题，已记录为过程性评价。' },
    { time: '昨天 16:40', title: '小组合作表现', text: '在小组展示中负责资料整理，协作意识较好。' },
    { time: '11.27', title: '作业完成情况', text: '本周作业按时提交，订正及时。' }
  ].map(record => '<div><time>' + record.time + '</time><div><strong>' + record.title + '</strong><p>' + record.text + '</p></div></div>').join('');
  studentDrawer.classList.add('open');
  studentDrawer.setAttribute('aria-hidden', 'false');
}

function closeStudentDrawer() {
  studentDrawer?.classList.remove('open');
  studentDrawer?.setAttribute('aria-hidden', 'true');
}

document.getElementById('closeStudentDrawer')?.addEventListener('click', closeStudentDrawer);
studentDrawer?.addEventListener('click', event => {
  if (event.target === studentDrawer) closeStudentDrawer();
});

const chartGuideModal = document.getElementById('chartGuideModal');
function openChartGuide() {
  chartGuideModal?.classList.add('open');
  chartGuideModal?.setAttribute('aria-hidden', 'false');
}
function closeChartGuide() {
  chartGuideModal?.classList.remove('open');
  chartGuideModal?.setAttribute('aria-hidden', 'true');
}
document.getElementById('openChartGuide')?.addEventListener('click', openChartGuide);
document.getElementById('closeChartGuide')?.addEventListener('click', closeChartGuide);
document.getElementById('closeChartGuideBtn')?.addEventListener('click', closeChartGuide);
document.getElementById('closeChartGuideBtn2')?.addEventListener('click', closeChartGuide);
chartGuideModal?.addEventListener('click', event => {
  if (event.target === chartGuideModal) closeChartGuide();
});

const seatPrintModal = document.getElementById('seatPrintModal');
const seatPrintOrientationGroup = document.getElementById('seatPrintOrientation');
const seatPrintPreview = document.getElementById('seatPrintPreview');
const seatPrintSummary = document.getElementById('seatPrintSummary');
const seatPrintGrid = document.getElementById('seatPrintGrid');
const seatPrintPreviewOverlay = document.getElementById('seatPrintPreviewOverlay');
const seatPrintPreviewOrientation = document.getElementById('seatPrintPreviewOrientation');
const seatPrintPreviewNote = document.getElementById('seatPrintPreviewNote');
const seatPrintPages = document.getElementById('seatPrintPages');
const seatPrintPageStyle = document.getElementById('seatPrintPageStyle');
const seatPrintShowPodium = document.getElementById('seatPrintShowPodium');
const seatPrintShowName = document.getElementById('seatPrintShowName');
const seatPrintShowNo = document.getElementById('seatPrintShowNo');
const seatPrintShowRole = document.getElementById('seatPrintShowRole');
let seatPrintDirection = 'landscape';
if (seatPrintGrid) seatPrintGrid.innerHTML = Array.from({ length: 48 }, () => '<i></i>').join('');

function renderSeatPrint() {
  seatPrintOrientationGroup?.querySelectorAll('[data-orientation]').forEach(button => {
    const active = button.dataset.orientation === seatPrintDirection;
    button.classList.toggle('active', active);
    button.setAttribute('aria-checked', String(active));
  });
  seatPrintPreview?.classList.toggle('landscape', seatPrintDirection === 'landscape');
  seatPrintPreviewOrientation?.querySelectorAll('[data-preview-orientation]').forEach(button => {
    const active = button.dataset.previewOrientation === seatPrintDirection;
    button.classList.toggle('active', active);
    button.setAttribute('aria-checked', String(active));
  });
  if (seatPrintPageStyle) {
    seatPrintPageStyle.textContent = '@page { size: A4 ' + seatPrintDirection + '; margin: 10mm; }';
  }
  if (seatPrintSummary) {
    const total = typeof students !== 'undefined' ? students.length : 46;
    seatPrintSummary.textContent = (seatPrintDirection === 'landscape' ? 'A4 横向' : 'A4 纵向') + ' · 全部 ' + total + ' 人 · 单页打印';
  }
  if (seatPrintPreviewNote) {
    const total = typeof students !== 'undefined' ? students.length : 46;
    seatPrintPreviewNote.textContent = (seatPrintDirection === 'landscape' ? 'A4 横向' : 'A4 纵向') + ' · 单页 · 全部 ' + total + ' 人';
  }
  if (seatPrintPreviewOverlay?.classList.contains('open')) renderSeatPrintPages();
}

function renderSeatPrintPages() {
  if (!seatPrintPages || typeof students === 'undefined') return;
  const pageSize = 48;
  const pageCount = 1;
  const showPodium = !seatPrintShowPodium || seatPrintShowPodium.checked;
  const showName = !seatPrintShowName || seatPrintShowName.checked;
  const showNo = Boolean(seatPrintShowNo?.checked);
  const showRole = Boolean(seatPrintShowRole?.checked);
  const orientationLabel = seatPrintDirection === 'landscape' ? '横向' : '纵向';
  const today = new Intl.DateTimeFormat('zh-CN', { year: 'numeric', month: '2-digit', day: '2-digit' }).format(new Date());

  seatPrintPages.innerHTML = Array.from({ length: pageCount }, (_, pageIndex) => {
    const start = pageIndex * pageSize;
    const seatMap = new Map(students.filter(student => student.seat >= start && student.seat < start + pageSize).map(student => [student.seat - start, student]));
    const cells = Array.from({ length: pageSize }, (_, position) => {
      const absoluteSeat = start + position;
      const student = seatMap.get(position);
      if (!student) {
        return '<div class="a4-seat empty"><span class="a4-seat-no">' + pad(absoluteSeat + 1) + '</span><span class="a4-seat-empty">空座</span></div>';
      }
      const name = showName ? '<strong>' + escapeHtml(student.name) + '</strong>' : '<strong>学生 ' + pad(absoluteSeat + 1) + '</strong>';
      const detail = showNo ? '<small>' + escapeHtml(student.no) + '</small>' : (showRole ? '<small>' + escapeHtml(student.role || (student.gender === 'girl' ? '女生' : '男生')) + '</small>' : '');
      return '<div class="a4-seat ' + student.gender + '"><span class="a4-seat-no">' + pad(absoluteSeat + 1) + '</span>' + name + detail + '</div>';
    }).join('');
    return '<article class="a4-sheet ' + seatPrintDirection + '">' +
      '<header class="a4-sheet-head"><div><p>教师工作台 · 班级座位表</p><h3>高一（3）班</h3></div><div class="a4-sheet-meta"><span>' + orientationLabel + ' A4</span><span>' + today + '</span></div></header>' +
      (showPodium ? '<div class="a4-podium"><span>讲 台</span></div>' : '') +
      '<div class="a4-seat-grid">' + cells + '</div>' +
      '<footer class="a4-sheet-foot"><span>全部 ' + students.length + ' 人 · 单页座位表</span><span>仅用于本班座位管理</span></footer>' +
      '</article>';
  }).join('');
}

function openSeatPrint() {
  renderSeatPrint();
  seatPrintModal?.classList.add('open');
  seatPrintModal?.setAttribute('aria-hidden', 'false');
}

function closeSeatPrint() {
  seatPrintModal?.classList.remove('open');
  seatPrintModal?.setAttribute('aria-hidden', 'true');
}

function openSeatPrintPreview() {
  closeSeatPrint();
  renderSeatPrint();
  renderSeatPrintPages();
  seatPrintPreviewOverlay?.classList.add('open');
  seatPrintPreviewOverlay?.setAttribute('aria-hidden', 'false');
}

function closeSeatPrintPreview() {
  seatPrintPreviewOverlay?.classList.remove('open');
  seatPrintPreviewOverlay?.setAttribute('aria-hidden', 'true');
}

document.getElementById('openSeatPrint')?.addEventListener('click', openSeatPrint);
document.getElementById('closeSeatPrint')?.addEventListener('click', closeSeatPrint);
document.getElementById('closeSeatPrintBtn')?.addEventListener('click', closeSeatPrint);
seatPrintOrientationGroup?.addEventListener('click', event => {
  const button = event.target.closest('[data-orientation]');
  if (!button) return;
  seatPrintDirection = button.dataset.orientation;
  renderSeatPrint();
});
document.getElementById('confirmSeatPrint')?.addEventListener('click', () => {
  openSeatPrintPreview();
});
seatPrintModal?.addEventListener('click', event => {
  if (event.target === seatPrintModal) closeSeatPrint();
});
seatPrintPreviewOrientation?.addEventListener('click', event => {
  const button = event.target.closest('[data-preview-orientation]');
  if (!button) return;
  seatPrintDirection = button.dataset.previewOrientation === 'portrait' ? 'portrait' : 'landscape';
  renderSeatPrint();
});
document.querySelectorAll('#seatPrintModal input[type="checkbox"]').forEach(input => {
  input.addEventListener('change', renderSeatPrintPages);
});
document.getElementById('seatPrintPreviewBack')?.addEventListener('click', () => {
  closeSeatPrintPreview();
  openSeatPrint();
});
document.getElementById('seatPrintPreviewClose')?.addEventListener('click', closeSeatPrintPreview);
document.getElementById('seatPrintPreviewPrint')?.addEventListener('click', () => {
  renderSeatPrintPages();
  setTimeout(() => window.print(), 60);
});
seatPrintPreviewOverlay?.addEventListener('click', event => {
  if (event.target === seatPrintPreviewOverlay) closeSeatPrintPreview();
});

const seatProjectionOverlay = document.getElementById('seatProjectionOverlay');
const seatProjectionGrid = document.getElementById('seatProjectionGrid');
const seatProjectionPageLabel = document.getElementById('seatProjectionPageLabel');
const seatProjectionMeta = document.getElementById('seatProjectionMeta');

function renderSeatProjection() {
  if (!seatProjectionGrid || typeof students === 'undefined') return;
  const seatCapacity = 48;
  const seatMap = new Map(students.filter(student => student.seat >= 0 && student.seat < seatCapacity).map(student => [student.seat, student]));
  seatProjectionGrid.innerHTML = Array.from({ length: seatCapacity }, (_, absoluteSeat) => {
    const student = seatMap.get(absoluteSeat);
    if (!student) return '<div class="projection-seat empty"><span class="projection-seat-no">' + pad(absoluteSeat + 1) + '</span><strong>空座</strong></div>';
    return '<div class="projection-seat ' + student.gender + '"><span class="projection-seat-no">' + pad(absoluteSeat + 1) + '</span><strong>' + escapeHtml(student.name) + '</strong><small>第 ' + (Math.floor(absoluteSeat / 8) + 1) + ' 排 · ' + pad((absoluteSeat % 8) + 1) + ' 座</small></div>';
  }).join('');
  if (seatProjectionPageLabel) seatProjectionPageLabel.textContent = '单页 · ' + students.length + ' 人';
  if (seatProjectionMeta) seatProjectionMeta.textContent = '全部 ' + students.length + ' 人 · 单页显示';
}

function openSeatProjection() {
  renderSeatProjection();
  seatProjectionOverlay?.classList.add('open');
  seatProjectionOverlay?.setAttribute('aria-hidden', 'false');
}

function closeSeatProjection() {
  seatProjectionOverlay?.classList.remove('open');
  seatProjectionOverlay?.setAttribute('aria-hidden', 'true');
  if (document.fullscreenElement) document.exitFullscreen?.().catch(() => {});
}

document.getElementById('openSeatProjection')?.addEventListener('click', openSeatProjection);
document.getElementById('seatProjectionClose')?.addEventListener('click', closeSeatProjection);
document.getElementById('seatProjectionFullscreen')?.addEventListener('click', () => {
  if (!document.fullscreenElement) seatProjectionOverlay?.requestFullscreen?.().catch(() => showToast('演示：浏览器未允许全屏，请按 F11'));
  else document.exitFullscreen?.().catch(() => {});
});
document.addEventListener('keydown', event => {
  const projectionOpen = seatProjectionOverlay?.classList.contains('open');
  if (event.key === 'Escape') {
    if (projectionOpen) closeSeatProjection();
    else if (seatPrintPreviewOverlay?.classList.contains('open')) closeSeatPrintPreview();
  }
});

const themeModal = document.getElementById('themeModal');
let appearance = { theme: 'youth', mode: 'light' };
try {
  const savedAppearance = JSON.parse(localStorage.getItem('teacherWorkbenchAppearance') || 'null');
  if (savedAppearance?.theme && savedAppearance?.mode) appearance = savedAppearance;
} catch (error) {
  appearance = { theme: 'youth', mode: 'light' };
}

function applyAppearance(theme, mode, persist = true) {
  appearance = { theme, mode };
  document.documentElement.dataset.theme = theme;
  document.documentElement.dataset.mode = mode;
  document.querySelectorAll('[data-theme-choice]').forEach(button => {
    button.classList.toggle('active', button.dataset.themeChoice === theme);
  });
  document.querySelectorAll('[data-mode-choice]').forEach(button => {
    button.classList.toggle('active', button.dataset.modeChoice === mode);
  });
  const themeLabels = { playful: '童趣课堂', youth: '青春校园', calm: '沉稳书房' };
  const current = document.getElementById('themeCurrentText');
  if (current) current.textContent = themeLabels[theme] + ' · ' + (mode === 'dark' ? '深色模式' : '浅色模式');
  if (persist) {
    try { localStorage.setItem('teacherWorkbenchAppearance', JSON.stringify(appearance)); } catch (error) { /* 忽略隐私模式下的本地存储异常 */ }
  }
}

function openThemeModal() {
  themeModal?.classList.add('open');
  themeModal?.setAttribute('aria-hidden', 'false');
}
function closeThemeModal() {
  themeModal?.classList.remove('open');
  themeModal?.setAttribute('aria-hidden', 'true');
}
document.getElementById('openThemeStudio')?.addEventListener('click', openThemeModal);
document.getElementById('closeThemeModal')?.addEventListener('click', closeThemeModal);
document.getElementById('applyTheme')?.addEventListener('click', () => {
  closeThemeModal();
  showToast('已应用“' + (appearance.theme === 'playful' ? '童趣课堂' : appearance.theme === 'calm' ? '沉稳书房' : '青春校园') + (appearance.mode === 'dark' ? ' · 深色' : ' · 浅色') + '”');
});
document.getElementById('resetTheme')?.addEventListener('click', () => applyAppearance('youth', 'light'));
document.querySelectorAll('[data-theme-choice]').forEach(button => {
  button.addEventListener('click', () => applyAppearance(button.dataset.themeChoice, appearance.mode));
});
document.querySelectorAll('[data-mode-choice]').forEach(button => {
  button.addEventListener('click', () => applyAppearance(appearance.theme, button.dataset.modeChoice));
});
themeModal?.addEventListener('click', event => {
  if (event.target === themeModal) closeThemeModal();
});

applyAppearance(appearance.theme, appearance.mode, false);
renderSeatGrid();

document.addEventListener('keydown', event => {
  if ((event.ctrlKey || event.metaKey) && event.key.toLowerCase() === 'k') {
    event.preventDefault();
    document.querySelector('.global-search input')?.focus();
  }
  if (event.key === 'Escape') {
    closeGenerateModal();
    closeImportModal();
    closeScheduleModal();
    closeApplicationModal();
    closeStudentDrawer();
    closeChartGuide();
    closeThemeModal();
  }
});

/* 学生名册从课表页移入独立视图，保留原有交互与名单数据 */
const rosterMount = document.getElementById('rosterMount');
const teachingLayout = document.querySelector('#view-teaching .teaching-layout');
if (rosterMount && teachingLayout) rosterMount.appendChild(teachingLayout);

/* 全局班级选择器：课表、座位表、点名等页面共用同一班级上下文 */
const globalClass = document.getElementById('globalClass');
function applyGlobalClass() {
  if (!globalClass) return;
  const classIndex = globalClass.value === '5' ? 4 : 2;
  const className = globalClass.value === '5' ? '高一（5）班' : '高一（3）班';
  document.querySelector('.class-card[data-class-name="' + className + '"]')?.click();
  const seatTitle = document.querySelector('.seat-chart-head h2');
  if (seatTitle) seatTitle.textContent = className + ' · 班级座位表';
  timetableClassIndex = classIndex;
  if (timetableScope === 'class') renderTimetable();
  showToast('已切换到 ' + className);
}
globalClass?.addEventListener('change', applyGlobalClass);

/* 初始视图：支持 #view 与 ?view=...&scope=class 便于预览与分享 */
function applyLocationRoute() {
  const hash = decodeURIComponent(location.hash.replace(/^#/, ''));
  const params = new URLSearchParams(location.search);
  const hashView = hash.split('@')[0];
  const view = params.get('view') || hashView;
  if (!view || !document.getElementById('view-' + view)) return;
  const navId = params.get('navId') || (hash.includes('@') ? hash.split('@')[1] : (view === 'teaching' ? 'timetable' : view));
  switchView(view, { navId, instant: true });
  if (view === 'classwork' && params.get('print') === '1') {
    const printOrientation = params.get('printOrientation');
    if (printOrientation === 'portrait' || printOrientation === 'landscape') seatPrintDirection = printOrientation;
    setTimeout(() => {
      if (params.get('printMode') === 'preview') openSeatPrintPreview();
      else openSeatPrint();
    }, 80);
  }
  if (view === 'classwork' && params.get('projection') === '1') {
    setTimeout(openSeatProjection, 80);
  }
  if (params.get('focus') === 'search') {
    setTimeout(() => document.querySelector('.global-search input')?.focus(), 120);
  }
}
applyLocationRoute();

if (new URLSearchParams(location.search).get('static') === '1') {
  document.documentElement.classList.add('static-preview');
}

/* 氛围视频：静音循环，页面隐藏或系统要求减少动效时暂停。 */
const ambientVideos = [...document.querySelectorAll('video[data-ambient]')];
const reducedMotionQuery = window.matchMedia('(prefers-reduced-motion: reduce)');
function syncAmbientVideoPlayback() {
  ambientVideos.forEach(video => {
    if (document.hidden || reducedMotionQuery.matches) video.pause();
    else video.play().catch(() => {});
  });
}
syncAmbientVideoPlayback();
document.addEventListener('visibilitychange', syncAmbientVideoPlayback);
reducedMotionQuery.addEventListener('change', syncAmbientVideoPlayback);
