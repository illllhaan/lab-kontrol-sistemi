const $ = (id) => document.getElementById(id);
let selectedLabId = window.APP_CONFIG.firstLabId;
let selectedComputer = null;
let layoutMode = false;
let currentComputers = [];
const movedPositions = new Map();

function getCookie(name) {
  const value = `; ${document.cookie}`;
  const parts = value.split(`; ${name}=`);
  if (parts.length === 2) return parts.pop().split(';').shift();
}

async function api(path, options = {}) {
  const response = await fetch(path, {
    ...options,
    headers: {
      'Content-Type': 'application/json',
      'X-CSRFToken': getCookie('csrftoken'),
      ...(options.headers || {})
    }
  });
  const data = await response.json();
  if (!response.ok || data.ok === false) {
    throw new Error(data.detail || 'İşlem başarısız.');
  }
  return data;
}

function statusClass(status) {
  if (status === 'FAULTY') return 'pc-faulty';
  if (status === 'MAINTENANCE') return 'pc-maintenance';
  return 'pc-ok';
}

function statusLabel(status) {
  if (status === 'FAULTY') return 'Arızalı';
  if (status === 'MAINTENANCE') return 'Bakımda';
  return 'Sorunsuz';
}

function priorityClass(priority) {
  if (priority === 'URGENT') return 'priority-urgent';
  if (priority === 'HIGH') return 'priority-high';
  if (priority === 'LOW') return 'priority-low';
  return 'priority-medium';
}

function qs(params) {
  const query = new URLSearchParams();
  Object.entries(params).forEach(([k, v]) => {
    if (v !== undefined && v !== null && String(v).trim() !== '') query.set(k, v);
  });
  return query.toString();
}

function currentFaultQuery() {
  return qs({
    status: $('faultStatusFilter')?.value || 'OPEN',
    category: $('faultCategoryFilter')?.value || '',
    priority: $('faultPriorityFilter')?.value || '',
    assigned_to: $('faultAssigneeFilter')?.value || '',
    q: $('faultSearch')?.value || '',
  });
}

function updateReportLinks() {
  const query = currentFaultQuery();
  const suffix = query ? `?${query}` : '';
  const excel = $('excelReportLink');
  const print = $('printReportLink');
  const navExcel = $('navExcelLink');
  if (excel) excel.href = `/reports/faults.xlsx?scope=all`; // Excel varsayılan olarak tüm arızaları indirir
  if (print) print.href = `/reports/printable/${suffix}`;
  if (navExcel) navExcel.href = `/reports/faults.xlsx?scope=all`; // Üst menü Excel de tüm arızaları indirir
}


function filenameFromDisposition(disposition) {
  if (!disposition) return null;
  const utfMatch = disposition.match(/filename\*=UTF-8''([^;]+)/i);
  if (utfMatch) return decodeURIComponent(utfMatch[1]);
  const match = disposition.match(/filename="?([^";]+)"?/i);
  return match ? match[1] : null;
}

async function downloadExcelReport(event) {
  if (event) event.preventDefault();
  const query = currentFaultQuery();
  const url = `/reports/faults.xlsx?scope=all&ts=${Date.now()}`;
  try {
    const response = await fetch(url, { method: 'GET', credentials: 'same-origin' });
    if (!response.ok) {
      const text = await response.text();
      throw new Error(text || `Excel raporu indirilemedi. HTTP ${response.status}`);
    }
    const blob = await response.blob();
    if (!blob || blob.size === 0) throw new Error('Excel dosyası boş oluşturuldu.');
    const filename = filenameFromDisposition(response.headers.get('Content-Disposition')) || 'ariza_raporu.xlsx';
    const objectUrl = URL.createObjectURL(blob);
    const a = document.createElement('a');
    a.href = objectUrl;
    a.download = filename;
    document.body.appendChild(a);
    a.click();
    a.remove();
    URL.revokeObjectURL(objectUrl);
    showToast('Excel raporu indirildi.', 'Rapor dosyası indirilenler klasörüne kaydedildi.');
  } catch (err) {
    showToast('Excel raporu indirilemedi.', err.message || 'Bilinmeyen hata oluştu.');
  }
}

function renderStats(stats) {
  if (!stats) return;
  $('statsGrid').innerHTML = `
    <div class="stat-card stat-blue"><span>Toplam Lab</span><strong>${stats.total_labs}</strong></div>
    <div class="stat-card stat-slate"><span>Toplam PC</span><strong>${stats.total_computers}</strong></div>
    <div class="stat-card stat-green"><span>Sorunsuz</span><strong>${stats.ok_computers}</strong></div>
    <div class="stat-card stat-red"><span>Arızalı</span><strong>${stats.faulty_computers}</strong></div>
    <div class="stat-card stat-amber"><span>Bakımda</span><strong>${stats.maintenance_computers}</strong></div>
    <div class="stat-card stat-purple"><span>Aktif Arıza</span><strong>${stats.active_faults}</strong></div>
    <div class="stat-card stat-orange"><span>Acil Arıza</span><strong>${stats.urgent_faults}</strong></div>
    <div class="stat-card stat-indigo"><span>Bana Atanan</span><strong>${stats.my_assigned_faults}</strong></div>`;
}

async function loadLabs() {
  try {
    const data = await api('/api/labs/');
    renderStats(data.stats);
  } catch (err) {
    showPanelError(err.message);
  }
}

async function loadComputers(labId) {
  selectedLabId = labId;
  const data = await api(`/api/labs/${labId}/computers/`);
  currentComputers = data.computers;
  const map = $('labMap');
  map.innerHTML = '';
  data.computers.forEach((computer) => {
    const btn = document.createElement('button');
    btn.className = `pc-box ${statusClass(computer.status)} ${layoutMode ? 'draggable-mode' : ''}`;
    btn.style.left = `${computer.position_x}px`;
    btn.style.top = `${computer.position_y}px`;
    const activeFault = computer.active_fault;
    btn.innerHTML = `
      <strong>${escapeHtml(computer.code)}</strong>
      <span>${statusLabel(computer.status)}</span>
      ${activeFault ? `<em class="priority-dot ${priorityClass(activeFault.priority)}">${escapeHtml(activeFault.priority_display)}</em>` : ''}`;
    btn.title = `${computer.code} - ${statusLabel(computer.status)}`;
    btn.dataset.computerId = computer.id;
    btn.onclick = () => { if (!layoutMode) selectComputer(computer); };
    if (layoutMode) makeDraggable(btn, computer);
    map.appendChild(btn);
  });
}

function makeDraggable(element, computer) {
  let isDragging = false;
  let offsetX = 0;
  let offsetY = 0;

  element.addEventListener('pointerdown', (event) => {
    isDragging = true;
    element.setPointerCapture(event.pointerId);
    const mapRect = $('labMap').getBoundingClientRect();
    const left = parseInt(element.style.left, 10);
    const top = parseInt(element.style.top, 10);
    offsetX = event.clientX - mapRect.left + $('labMap').scrollLeft - left;
    offsetY = event.clientY - mapRect.top + $('labMap').scrollTop - top;
    element.classList.add('dragging');
  });

  element.addEventListener('pointermove', (event) => {
    if (!isDragging) return;
    const map = $('labMap');
    const mapRect = map.getBoundingClientRect();
    const x = Math.max(40, Math.round((event.clientX - mapRect.left + map.scrollLeft - offsetX) / 5) * 5);
    const y = Math.max(40, Math.round((event.clientY - mapRect.top + map.scrollTop - offsetY) / 5) * 5);
    element.style.left = `${x}px`;
    element.style.top = `${y}px`;
    movedPositions.set(computer.id, { id: computer.id, x, y });
  });

  element.addEventListener('pointerup', () => {
    isDragging = false;
    element.classList.remove('dragging');
  });
}

function toggleLayoutMode(force) {
  layoutMode = typeof force === 'boolean' ? force : !layoutMode;
  const tools = $('mapTools');
  const btn = $('layoutModeBtn');
  if (tools) tools.classList.toggle('hidden', !layoutMode);
  if (btn) btn.textContent = layoutMode ? 'Düzenleme Açık' : 'Harita Düzenle';
  if (!layoutMode) movedPositions.clear();
  loadComputers(selectedLabId);
}

async function saveLayoutPositions() {
  if (movedPositions.size === 0) {
    showToast('Konum kaydı yok', 'Kaydedilecek konum değişikliği yok.', 'info');
    return;
  }
  try {
    const positions = Array.from(movedPositions.values());
    const data = await api('/api/computers/positions/', {
      method: 'POST',
      body: JSON.stringify({ positions })
    });
    movedPositions.clear();
    showToast('Konumlar kaydedildi', `${data.updated} PC konumu kaydedildi.`, 'info');
    await loadComputers(selectedLabId);
  } catch (err) {
    showToast('İşlem başarısız', err.message, 'error');
  }
}

function selectComputer(computer) {
  selectedComputer = computer;
  const categories = window.APP_CONFIG.categories.map(c => `<option value="${c.value}">${c.label}</option>`).join('');
  const priorities = window.APP_CONFIG.priorities.map(p => `<option value="${p.value}">${p.label}</option>`).join('');
  const technicians = window.APP_CONFIG.technicians.map(t => `<option value="${t.id}">${escapeHtml(t.username)}</option>`).join('');
  const active = computer.active_fault;

  $('computerPanel').innerHTML = `
    <div class="computer-detail-card">
      <div class="detail-head">
        <div><strong>${escapeHtml(computer.code)}</strong><span>${escapeHtml(computer.laboratory)}</span></div>
        <b class="state-pill ${statusClass(computer.status)}">${statusLabel(computer.status)}</b>
      </div>
      <div class="detail-grid">
        <span>Toplam Arıza <b>${computer.fault_count}</b></span>
        <span>Son Kontrol <b>${escapeHtml(computer.last_checked_at)}</b></span>
        <span>Son Bakım <b>${computer.last_maintenance_at}</b></span>
        <span>Sonraki Bakım <b>${computer.next_maintenance_at}</b></span>
      </div>
      ${computer.location_note ? `<p class="muted"><b>Konum:</b> ${escapeHtml(computer.location_note)}</p>` : ''}
      ${active ? `<div class="active-fault-box"><b>Aktif Arıza:</b> ${escapeHtml(active.status_display)} · ${escapeHtml(active.category_display)} · ${escapeHtml(active.priority_display)}<br><small>${escapeHtml(active.description)}</small><br><small>Atanan: ${escapeHtml(active.assigned_to)}</small></div>` : '<div class="notice">Bu PC için açık arıza yok.</div>'}
    </div>
    <div class="control-group">
      <label>Yeni Durum</label>
      <select id="newStatus" onchange="toggleFaultFields()">
        <option value="OK">Sorunsuz Çalışıyor</option>
        <option value="FAULTY">Sorunlu / Arızalı</option>
        <option value="MAINTENANCE">Bakımda</option>
      </select>
    </div>
    <div id="faultFields" style="display:none">
      <div class="control-group"><label>Kategori</label><select id="faultCategory">${categories}</select></div>
      <div class="control-group"><label>Öncelik</label><select id="faultPriority">${priorities}</select></div>
      ${['ADMIN','TECHNICIAN'].includes(window.APP_CONFIG.userRole) ? `<div class="control-group"><label>Teknikere Ata</label><select id="faultAssignee"><option value="">Atama yok</option>${technicians}</select></div>` : ''}
      <div class="control-group"><label>Arıza Açıklaması</label><textarea id="faultDescription" placeholder="Örn: Klavye çalışmıyor, internet kablosu kopuk..."></textarea></div>
    </div>
    <button class="btn primary full" onclick="saveComputerStatus()">Kaydet</button>
    <button class="btn full" onclick="loadHistory(${computer.id})">Arıza Geçmişi</button>
    <div id="panelMessage"></div>
    <div id="historyBox"></div>`;
  $('newStatus').value = computer.status;
  if (active) {
    $('faultCategory') && ($('faultCategory').value = active.category);
    $('faultPriority') && ($('faultPriority').value = active.priority);
    $('faultDescription') && ($('faultDescription').value = active.description);
    $('faultAssignee') && active.assigned_to_id && ($('faultAssignee').value = active.assigned_to_id);
  }
  toggleFaultFields();
}

function toggleFaultFields() {
  const status = $('newStatus')?.value;
  const fields = $('faultFields');
  if (fields) fields.style.display = status === 'FAULTY' ? 'block' : 'none';
}

function showPanelError(message) {
  const panel = $('computerPanel');
  if (panel) panel.innerHTML = `<div class="error-box">${escapeHtml(message)}</div>`;
}

async function saveComputerStatus() {
  if (!selectedComputer) return;
  const status = $('newStatus').value;
  const payload = {
    status,
    description: $('faultDescription')?.value || '',
    category: $('faultCategory')?.value || 'OTHER',
    priority: $('faultPriority')?.value || 'MEDIUM',
    assigned_to: $('faultAssignee')?.value || ''
  };
  try {
    const data = await api(`/api/computers/${selectedComputer.id}/status/`, {
      method: 'POST',
      body: JSON.stringify(payload)
    });
    const updatedCode = selectedComputer.code;
    selectedComputer = null;
    $('computerPanel').innerHTML = `<div class="notice"><strong>${escapeHtml(updatedCode)}</strong> güncellendi.</div><p class="muted">Yeni işlem için haritadan bir bilgisayar seç.</p>`;
    renderStats(data.stats);
    await loadComputers(selectedLabId);
    await loadFaults();
    await loadLabs();
  } catch (err) {
    $('panelMessage').innerHTML = `<div class="error-box">${escapeHtml(err.message)}</div>`;
  }
}

async function loadHistory(computerId) {
  try {
    const data = await api(`/api/computers/${computerId}/history/`);
    const html = data.history.length ? data.history.map(f => `
      <div class="fault-item ${priorityClass(f.priority)}">
        <strong>${escapeHtml(f.status_display)} · ${escapeHtml(f.category_display)}</strong>
        <span>${escapeHtml(f.created_at)} · Bildiren: ${escapeHtml(f.reported_by)} · Atanan: ${escapeHtml(f.assigned_to)}</span>
        <small>${escapeHtml(f.description)}</small>
        ${f.technician_note ? `<small><b>Not:</b> ${escapeHtml(f.technician_note)}</small>` : ''}
      </div>`).join('') : '<p class="muted">Bu PC için arıza geçmişi yok.</p>';
    $('historyBox').innerHTML = `<hr><h3>Arıza Geçmişi</h3>${html}`;
  } catch (err) {
    $('historyBox').innerHTML = `<div class="error-box">${escapeHtml(err.message)}</div>`;
  }
}

function renderFaultActions(f) {
  if (!['ADMIN','TECHNICIAN'].includes(window.APP_CONFIG.userRole)) return '';
  const statuses = window.APP_CONFIG.faultStatuses.map(s => `<option value="${s.value}" ${s.value === f.status ? 'selected' : ''}>${s.label}</option>`).join('');
  const technicians = window.APP_CONFIG.technicians.map(t => `<option value="${t.id}" ${String(t.id) === String(f.assigned_to_id) ? 'selected' : ''}>${escapeHtml(t.username)}</option>`).join('');
  return `
    <div class="fault-actions">
      <select id="faultStatus_${f.id}">${statuses}</select>
      <select id="faultAssign_${f.id}"><option value="">Atama yok</option>${technicians}</select>
      <input id="faultNote_${f.id}" placeholder="Tekniker notu / çözüm notu">
      <button class="btn small primary" onclick="updateFault(${f.id})">Güncelle</button>
    </div>`;
}

async function loadFaults() {
  try {
    updateReportLinks();
    const query = currentFaultQuery();
    const data = await api(`/api/faults/?${query}`);
    $('faultList').innerHTML = data.faults.length ? data.faults.map(f => `
      <div class="fault-item ${priorityClass(f.priority)}">
        <div class="fault-title"><strong>${escapeHtml(f.computer_code)}</strong><b>${escapeHtml(f.status_display)}</b></div>
        <span>${escapeHtml(f.laboratory)} · ${escapeHtml(f.category_display)} · ${escapeHtml(f.priority_display)} · Atanan: ${escapeHtml(f.assigned_to)}</span>
        <small>${escapeHtml(f.description)}</small>
        ${f.technician_note ? `<small><b>Not:</b> ${escapeHtml(f.technician_note)}</small>` : ''}
        ${renderFaultActions(f)}
      </div>`).join('') : '<p class="muted">Seçili filtreye göre arıza yok.</p>';
  } catch (err) {
    $('faultList').innerHTML = `<div class="error-box">${escapeHtml(err.message)}</div>`;
  }
}

async function updateFault(faultId) {
  const note = $(`faultNote_${faultId}`).value;
  const status = $(`faultStatus_${faultId}`).value;
  const assigned = $(`faultAssign_${faultId}`)?.value || '';
  if (status === 'RESOLVED' && !note.trim()) {
    showToast('Çözüm notu gerekli', 'Çözüldü yapmak için çözüm notu yaz.', 'error');
    return;
  }
  try {
    await api(`/api/faults/${faultId}/update/`, {
      method: 'POST',
      body: JSON.stringify({ status, technician_note: note, assigned_to: assigned })
    });
    await loadComputers(selectedLabId);
    await loadFaults();
    await loadLabs();
  } catch (err) {
    showToast('Arıza güncellenemedi', err.message, 'error');
  }
}

async function resolveFault(faultId) {
  const noteInput = $(`faultNote_${faultId}`);
  const statusInput = $(`faultStatus_${faultId}`);
  if (statusInput) statusInput.value = 'RESOLVED';
  if (noteInput) {
    noteInput.focus();
    showToast('Çözüm notu gerekli', 'Çözüm notunu yazıp Güncelle butonuna bas.', 'info');
  } else {
    showToast('Arıza listesinde işlem yap', 'Çözüm için arıza kartındaki not alanını kullan.', 'info');
  }
}

let latestNotifications = [];
let lastUnreadCount = null;

function escapeHtml(value) {
  return String(value ?? '')
    .replaceAll('&', '&amp;')
    .replaceAll('<', '&lt;')
    .replaceAll('>', '&gt;')
    .replaceAll('\"', '&quot;')
    .replaceAll("'", '&#039;');
}

function ensureNotificationCenter() {
  if ($('notificationDrawer')) return;
  const wrapper = document.createElement('div');
  wrapper.innerHTML = `
    <div id="notificationBackdrop" class="notification-backdrop hidden" onclick="closeNotificationDrawer()"></div>
    <aside id="notificationDrawer" class="notification-drawer" aria-label="Bildirim Merkezi">
      <div class="drawer-head">
        <div>
          <span class="drawer-kicker">Tekniker Bildirim Merkezi</span>
          <h2>Bildirimler</h2>
          <p id="notificationDrawerSubtitle">Bildirimler yükleniyor...</p>
        </div>
        <button class="drawer-close" type="button" onclick="closeNotificationDrawer()">×</button>
      </div>
      <div class="drawer-actions">
        <button class="btn small primary" type="button" onclick="markNotificationsRead()">Tümünü okundu yap</button>
        <button class="btn small" type="button" onclick="loadNotifications(false)">Yenile</button>
      </div>
      <div id="notificationList" class="notification-list"></div>
    </aside>
    <div id="toastStack" class="toast-stack"></div>
  `;
  document.body.appendChild(wrapper);
}

function openNotificationDrawer() {
  ensureNotificationCenter();
  $('notificationBackdrop').classList.remove('hidden');
  $('notificationDrawer').classList.add('open');
  loadNotifications(false);
}

function closeNotificationDrawer() {
  ensureNotificationCenter();
  $('notificationBackdrop').classList.add('hidden');
  $('notificationDrawer').classList.remove('open');
}

function renderNotifications(notifications, count) {
  ensureNotificationCenter();
  $('notificationDrawerSubtitle').textContent = count > 0
    ? `${count} okunmamış bildirim var.`
    : 'Şu anda okunmamış bildirim yok.';

  const list = $('notificationList');
  if (!notifications.length) {
    list.innerHTML = `
      <div class="empty-notification">
        <strong>Yeni bildirim yok</strong>
        <span>Yeni arızalar bildirildiğinde burada kart olarak görünecek.</span>
      </div>`;
    return;
  }

  list.innerHTML = notifications.map(n => {
    const title = escapeHtml(n.title);
    const message = escapeHtml(n.message);
    const created = escapeHtml(n.created_at);
    const codeMatch = `${n.title} ${n.message}`.match(/LAB\d+-PC\d+/i);
    const code = codeMatch ? codeMatch[0].toUpperCase() : '';
    return `
      <article class="notification-card unread">
        <div class="notification-icon">!</div>
        <div class="notification-body">
          <div class="notification-title-row">
            <strong>${title}</strong>
            <span>Yeni</span>
          </div>
          <p>${message}</p>
          <small>${created}</small>
          <div class="notification-card-actions">
            ${code ? `<button class="btn small subtle" type="button" onclick="focusNotificationFault('${code}')">${code} arızasına git</button>` : ''}
          </div>
        </div>
      </article>`;
  }).join('');
}

async function loadNotifications(silent = true) {
  try {
    ensureNotificationCenter();
    const data = await api('/api/notifications/unread/');
    latestNotifications = data.notifications || [];
    const badge = $('notificationBadge');
    if (badge) {
      badge.textContent = data.count > 0 ? `${data.count} okunmamış bildirim` : 'Yeni bildirim yok';
      badge.classList.toggle('pulse-badge', data.count > 0);
      badge.onclick = openNotificationDrawer;
      badge.title = 'Bildirim merkezini aç';
    }
    renderNotifications(latestNotifications, data.count);

    if (!silent && data.count > 0 && latestNotifications.length) {
      showToast(latestNotifications[0].title, latestNotifications[0].message);
    } else if (lastUnreadCount !== null && data.count > lastUnreadCount && latestNotifications.length) {
      showToast(latestNotifications[0].title, latestNotifications[0].message);
    }
    lastUnreadCount = data.count;
  } catch (_) {}
}

async function checkNotifications() {
  await loadNotifications(true);
}

async function markNotificationsRead() {
  try {
    await api('/api/notifications/mark-read/', { method: 'POST', body: '{}' });
    lastUnreadCount = 0;
    await loadNotifications(true);
  } catch (err) {
    showToast('Bildirim işlemi başarısız', err.message, 'error');
  }
}

function focusNotificationFault(code) {
  const search = $('faultSearch');
  if (search) {
    search.value = code;
    loadFaults();
  }
  closeNotificationDrawer();
  const list = $('faultList');
  if (list) list.scrollIntoView({ behavior: 'smooth', block: 'center' });
}

function showToast(title, message, variant = 'info') {
  ensureNotificationCenter();
  const stack = $('toastStack');
  const item = document.createElement('div');
  item.className = `toast ${variant}`;
  item.innerHTML = `
    <strong>${escapeHtml(title)}</strong>
    <span>${escapeHtml(message)}</span>
  `;
  stack.appendChild(item);
  setTimeout(() => item.classList.add('show'), 10);
  setTimeout(() => {
    item.classList.remove('show');
    setTimeout(() => item.remove(), 250);
  }, 4200);
}

document.querySelectorAll('.tab-btn').forEach(btn => {
  btn.addEventListener('click', async () => {
    document.querySelectorAll('.tab-btn').forEach(b => b.classList.remove('active'));
    btn.classList.add('active');
    await loadComputers(btn.dataset.labId);
  });
});

['faultSearch','faultStatusFilter','faultCategoryFilter','faultPriorityFilter','faultAssigneeFilter'].forEach(id => {
  const el = $(id);
  if (el) {
    el.addEventListener(id === 'faultSearch' ? 'input' : 'change', () => {
      clearTimeout(window.__faultFilterTimer);
      window.__faultFilterTimer = setTimeout(loadFaults, 280);
    });
  }
});

if (selectedLabId) loadComputers(selectedLabId);
loadFaults();
loadLabs();
checkNotifications();
setInterval(checkNotifications, 30000);
