// Video Storage Manager UI controller
(function initStorageManagerModule() {
  const DEFAULT_DEST = 'D:\\youtube channel video';

  const state = {
    initialized: false,
    loading: false,
    videos: [],
    summary: null,
    location: 'local',
    sourceFilter: 'all',
    search: '',
    sort: 'newest',
    includeSubfolders: false,
    destDir: DEFAULT_DEST,
    selectedIds: new Set(),
    recommendations: {},
    bulkMode: false,
    lastSelectedId: null,
    activeId: null,
    pendingAction: null,
  };

  function el(id) {
    return document.getElementById(id);
  }

  function isBackupItem(item) {
    return Boolean(item && item.source_type === 'project_backup');
  }

  function formatSize(bytes) {
    const n = Number(bytes || 0);
    if (n >= 1024 * 1024 * 1024) {
      return `${(n / (1024 * 1024 * 1024)).toFixed(2)} GB`;
    }
    return `${(n / (1024 * 1024)).toFixed(2)} MB`;
  }

  function setStatusBanner(message, tone = 'info') {
    const banner = el('sm-status-banner');
    if (!banner) return;
    if (!message) {
      banner.style.display = 'none';
      banner.textContent = '';
      banner.className = 'sm-status-banner';
      return;
    }
    banner.style.display = 'block';
    banner.textContent = message;
    banner.className = `sm-status-banner sm-status-${tone}`;
  }

  function getFilteredVideos() {
    const query = state.search.trim().toLowerCase();
    const list = state.videos.filter(item => {
      if (state.sourceFilter !== 'all' && item.source_type !== state.sourceFilter) {
        return false;
      }
      if (query) {
        const hay = `${item.title || ''} ${item.filename || ''} ${item.project_id || ''} ${item.abs_path || ''}`.toLowerCase();
        if (!hay.includes(query)) return false;
      }
      return true;
    });

    list.sort((a, b) => {
      if (state.sort === 'largest') return (b.size_bytes || 0) - (a.size_bytes || 0);
      if (state.sort === 'name') return String(a.filename || '').localeCompare(String(b.filename || ''));
      return (b.mtime || 0) - (a.mtime || 0);
    });
    return list;
  }

  function renderSummary() {
    const sum = state.summary;
    if (!sum) return;

    const local = sum.local_drive || {};
    const ext = sum.external_drive || {};

    const localLabel = el('sm-local-drive-label');
    if (localLabel) localLabel.textContent = local.drive || 'C:';

    const localBadge = el('sm-local-count-badge');
    if (localBadge) {
      localBadge.textContent = `${sum.local_count || 0} videos · ${formatSize(sum.local_total_bytes || 0)}`;
    }

    const localBar = el('sm-local-bar');
    if (localBar) localBar.style.width = `${Math.min(100, Math.max(0, local.used_pct || 0))}%`;

    const localText = el('sm-local-disk-text');
    if (localText) {
      localText.textContent = local.drive_available
        ? `${local.free_gb} GB free of ${local.total_gb} GB (${local.used_pct}% used)`
        : 'Local drive info unavailable';
    }

    const extLabel = el('sm-ext-drive-label');
    if (extLabel) extLabel.textContent = ext.drive || 'D:';

    const extBadge = el('sm-ext-status-badge');
    if (extBadge) {
      if (ext.drive_available) {
        extBadge.className = 'badge badge-ok';
        extBadge.textContent = `${sum.external_count || 0} archived · ${formatSize(sum.external_total_bytes || 0)}`;
      } else {
        extBadge.className = 'badge badge-warn';
        extBadge.textContent = 'Drive Unavailable';
      }
    }

    const extBar = el('sm-ext-bar');
    if (extBar) extBar.style.width = `${Math.min(100, Math.max(0, ext.used_pct || 0))}%`;

    const extText = el('sm-ext-disk-text');
    if (extText) {
      extText.textContent = ext.drive_available
        ? `${ext.free_gb} GB free of ${ext.total_gb} GB (${ext.used_pct}% used)`
        : `Cannot access ${state.destDir}`;
    }

    const subtitleDest = el('sm-subtitle-dest');
    if (subtitleDest) subtitleDest.textContent = state.destDir;

    const batchMoveBtn = el('sm-btn-batch-move');
    if (batchMoveBtn) batchMoveBtn.textContent = `📦 Move Selected to ${state.destDir}`;
  }

  function updateSelectionControls(visibleList) {
    const visible = visibleList || getFilteredVideos();
    const visibleMap = new Map(visible.map(v => [v.id, v]));
    let selectedCount = 0;
    let selectedBytes = 0;
    let movableCount = 0;

    state.selectedIds.forEach(id => {
      const item = visibleMap.get(id) || state.videos.find(v => v.id === id);
      if (item) {
        selectedCount += 1;
        selectedBytes += item.size_bytes || 0;
        if (!item.is_external && !isBackupItem(item)) movableCount += 1;
      }
    });

    const visibleSelected = visible.filter(v => state.selectedIds.has(v.id)).length;
    const hiddenSelected = Math.max(0, selectedCount - visibleSelected);

    const summaryEl = el('sm-selected-summary');
    if (summaryEl) {
      summaryEl.textContent = hiddenSelected > 0
        ? `${selectedCount} selected (${formatSize(selectedBytes)} · ${hiddenSelected} hidden by filter)`
        : `${selectedCount} selected (${formatSize(selectedBytes)})`;
    }

    const batchBar = el('sm-batch-bar');
    if (batchBar) {
      batchBar.classList.toggle('has-selection', selectedCount > 0);
    }

    const clearBtn = el('sm-btn-clear-selection');
    if (clearBtn) clearBtn.disabled = selectedCount === 0 || state.loading;

    const invertBtn = el('sm-btn-invert-selection');
    if (invertBtn) invertBtn.disabled = visible.length === 0 || state.loading;

    const autoBtn = el('sm-btn-auto-decide');
    if (autoBtn) {
      autoBtn.disabled = visible.length === 0 || state.loading;
      autoBtn.classList.toggle('active', Object.keys(state.recommendations).length > 0 && selectedCount > 0);
    }

    const batchMoveBtn = el('sm-btn-batch-move');
    if (batchMoveBtn) {
      batchMoveBtn.disabled = movableCount === 0 || state.loading;
      batchMoveBtn.textContent = movableCount > 0
        ? `📦 Move ${movableCount} Selected to ${state.destDir}`
        : `📦 Move Selected to ${state.destDir}`;
    }

    const batchDelBtn = el('sm-btn-batch-delete');
    if (batchDelBtn) {
      batchDelBtn.disabled = selectedCount === 0 || state.loading;
      batchDelBtn.textContent = selectedCount > 0
        ? `🗑️ Delete ${selectedCount} Selected (${formatSize(selectedBytes)})`
        : '🗑️ Delete Selected';
    }

    const selectAllEl = el('sm-select-all');
    if (selectAllEl) {
      selectAllEl.checked = visible.length > 0 && visibleSelected === visible.length;
      selectAllEl.indeterminate = visibleSelected > 0 && visibleSelected < visible.length;
    }
  }

  function setBulkMode(enabled) {
    state.bulkMode = Boolean(enabled);
    const toggleBtn = el('sm-btn-bulk-mode');
    if (toggleBtn) {
      toggleBtn.classList.toggle('active', state.bulkMode);
      toggleBtn.setAttribute('aria-pressed', state.bulkMode ? 'true' : 'false');
      toggleBtn.textContent = state.bulkMode ? '✓ Bulk Select On' : '☑ Bulk Select';
    }
    const listEl = el('sm-video-list');
    if (listEl) {
      listEl.classList.toggle('bulk-mode', state.bulkMode);
    }
    const hintEl = el('sm-list-hint');
    if (hintEl) {
      hintEl.textContent = state.bulkMode
        ? 'Bulk Select active — click rows to select, Shift+Click for range'
        : 'Click a row to preview · Shift+Click checkboxes for range';
    }
  }

  function toggleRowSelection(id, forceChecked, useRange = false) {
    if (!id) return;
    const visible = getFilteredVideos();
    const shouldCheck = typeof forceChecked === 'boolean'
      ? forceChecked
      : !state.selectedIds.has(id);

    if (useRange && state.lastSelectedId) {
      const startIdx = visible.findIndex(v => v.id === state.lastSelectedId);
      const endIdx = visible.findIndex(v => v.id === id);
      if (startIdx !== -1 && endIdx !== -1) {
        const [from, to] = startIdx <= endIdx ? [startIdx, endIdx] : [endIdx, startIdx];
        for (let i = from; i <= to; i += 1) {
          if (shouldCheck) state.selectedIds.add(visible[i].id);
          else state.selectedIds.delete(visible[i].id);
        }
        state.lastSelectedId = id;
        renderVideoList();
        return;
      }
    }

    if (shouldCheck) state.selectedIds.add(id);
    else state.selectedIds.delete(id);
    state.lastSelectedId = id;
    renderVideoList();
  }

  function applyQuickSelect(preset) {
    if (!preset) return;
    const visible = getFilteredVideos();
    const nowSec = Date.now() / 1000;
    let matched = [];

    if (preset === 'all_visible') {
      matched = visible;
    } else if (preset === 'local_only') {
      matched = visible.filter(item => !item.is_external);
    } else if (preset === 'backups_only') {
      matched = visible.filter(item => item.source_type === 'project_backup');
    } else if (preset === 'remotion_only') {
      matched = visible.filter(item => item.source_type === 'remotion_out');
    } else if (preset === 'large_50mb') {
      matched = visible.filter(item => (item.size_bytes || 0) >= 50 * 1024 * 1024);
    } else if (preset === 'older_7d') {
      matched = visible.filter(item => item.mtime && (nowSec - item.mtime) >= 7 * 86400);
    } else if (preset === 'older_30d') {
      matched = visible.filter(item => item.mtime && (nowSec - item.mtime) >= 30 * 86400);
    }

    state.selectedIds.clear();
    matched.forEach(item => state.selectedIds.add(item.id));
    state.lastSelectedId = matched.length > 0 ? matched[matched.length - 1].id : null;

    if (matched.length === 0) {
      setStatusBanner('No visible videos matched that quick-select rule.', 'info');
    } else {
      setStatusBanner(`Selected ${matched.length} video(s) ready for bulk action.`, 'info');
    }
    renderVideoList();
  }

  function invertVisibleSelection() {
    const visible = getFilteredVideos();
    visible.forEach(item => {
      if (state.selectedIds.has(item.id)) state.selectedIds.delete(item.id);
      else state.selectedIds.add(item.id);
    });
    renderVideoList();
  }

  function clearSelection() {
    state.selectedIds.clear();
    state.recommendations = {};
    state.lastSelectedId = null;
    renderVideoList();
  }

  async function runAutoDecideCleanup() {
    const visible = getFilteredVideos();
    if (visible.length === 0) {
      setStatusBanner('No visible videos to analyze.', 'info');
      return;
    }

    const btn = el('sm-btn-auto-decide');
    state.loading = true;
    if (btn) {
      btn.disabled = true;
      btn.textContent = '⏳ Analyzing…';
    }
    updateSelectionControls(visible);

    try {
      const resp = await window.apiJson('/api/storage/recommend-cleanup', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          dest_dir: state.destDir,
          location: state.location,
          ids: visible.map(v => v.id),
        }),
      });

      const recs = resp.recommendations || {};
      const recIds = Array.isArray(resp.recommended_ids) ? resp.recommended_ids : Object.keys(recs);
      state.recommendations = recs;
      state.selectedIds.clear();
      recIds.forEach(id => state.selectedIds.add(id));
      state.lastSelectedId = recIds.length > 0 ? recIds[recIds.length - 1] : null;

      if (recIds.length === 0) {
        setStatusBanner(
          '✓ All clear — no unneeded local videos found in the current view. (External archive backups are never auto-selected.)',
          'ok'
        );
      } else {
        const reasonCounts = new Map();
        recIds.forEach(id => {
          const reason = recs[id]?.reason || 'Unneeded';
          reasonCounts.set(reason, (reasonCounts.get(reason) || 0) + 1);
        });
        const breakdown = Array.from(reasonCounts.entries())
          .map(([reason, count]) => `${count} ${reason}`)
          .join(', ');
        const totalBytes = resp.summary?.total_bytes || 0;
        setStatusBanner(
          `🤖 Auto-selected ${recIds.length} unneeded video(s) (${formatSize(totalBytes)}): ${breakdown}. Review highlighted rows and click Delete when ready.`,
          'warn'
        );
      }

      renderVideoList();
    } catch (err) {
      setStatusBanner(err.message || 'Auto-cleanup analysis failed.', 'error');
    } finally {
      state.loading = false;
      if (btn) {
        btn.textContent = '🤖 Auto-Decide Cleanup';
      }
      updateSelectionControls();
    }
  }

  function renderVideoList() {
    const listEl = el('sm-video-list');
    const countEl = el('sm-visible-count');
    if (!listEl) return;

    const visible = getFilteredVideos();
    if (countEl) countEl.textContent = String(visible.length);

    if (visible.length === 0) {
      listEl.innerHTML = `<div class="sm-empty-state">No videos match the current filter.</div>`;
      updateSelectionControls(visible);
      return;
    }

    listEl.innerHTML = visible.map(item => {
      const isSelected = state.selectedIds.has(item.id);
      const isActive = state.activeId === item.id;
      const locBadge = item.is_external
        ? '<span class="sm-chip sm-chip-ext">D: Archive</span>'
        : '<span class="sm-chip sm-chip-local">Local C:</span>';
      const ytBadge = item.youtube_url
        ? '<span class="sm-chip sm-chip-yt">YouTube</span>'
        : '';
      const rec = state.recommendations[item.id];
      const recBadge = rec
        ? `<span class="sm-chip sm-chip-rec${rec.confidence === 'high' ? ' is-high' : ''}" title="Recommended for cleanup: ${window.escapeHtml(rec.reason)}">🤖 ${window.escapeHtml(rec.reason)}</span>`
        : '';
      const projChip = item.project_id
        ? `<span class="sm-chip">${window.escapeHtml(item.project_id)}</span>`
        : '';
      const thumbHtml = item.thumbnail_url
        ? `<img src="${window.escapeHtml(item.thumbnail_url)}" alt="" loading="lazy">`
        : '<span>🎬</span>';
      const isBackup = isBackupItem(item);
      const sourceChipClass = isBackup ? 'sm-chip sm-chip-backup' : 'sm-chip';
      const moveBtn = (item.is_external || isBackup)
        ? ''
        : `<button type="button" class="btn-primary sm-row-btn" data-sm-action="move" data-sm-id="${window.escapeHtml(item.id)}" title="Move to ${window.escapeHtml(state.destDir)}">📦 Move to D:</button>`;

      return `
        <div class="sm-video-row${isSelected ? ' is-checked' : ''}${isActive ? ' selected' : ''}" data-sm-row-id="${window.escapeHtml(item.id)}">
          <input type="checkbox" class="sm-row-check" data-sm-check-id="${window.escapeHtml(item.id)}" ${isSelected ? 'checked' : ''} aria-label="Select ${window.escapeHtml(item.filename)}" />
          <div class="sm-row-thumb">${thumbHtml}</div>
          <div class="sm-row-main">
            <div class="sm-row-title" title="${window.escapeHtml(item.title || item.filename)}">${window.escapeHtml(item.title || item.filename)}</div>
            <div class="sm-row-sub">
              ${locBadge}
              <span class="${sourceChipClass}">${window.escapeHtml(item.source_label || item.source_type)}</span>
              ${projChip}
              ${ytBadge}
              ${recBadge}
              <span>${window.escapeHtml(item.filename)}</span>
              <span>· <b>${formatSize(item.size_bytes)}</b></span>
              <span>· ${window.escapeHtml(item.modified_at || '')}</span>
            </div>
          </div>
          <div class="sm-row-actions">
            ${moveBtn}
            <button type="button" class="btn-sec btn-danger sm-row-btn" data-sm-action="delete" data-sm-id="${window.escapeHtml(item.id)}">🗑️ Delete</button>
          </div>
        </div>
      `;
    }).join('');

    updateSelectionControls(visible);
  }

  function renderInspector() {
    const emptyEl = el('sm-inspector-empty');
    const contentEl = el('sm-inspector-content');
    const player = el('sm-preview-player');
    if (!emptyEl || !contentEl || !player) return;

    const item = state.videos.find(v => v.id === state.activeId);
    if (!item) {
      emptyEl.style.display = 'block';
      contentEl.style.display = 'none';
      releasePreviewPlayerSync();
      return;
    }

    emptyEl.style.display = 'none';
    contentEl.style.display = 'block';

    const streamUrl = `/api/storage/stream/${encodeURIComponent(item.id)}?dest_dir=${encodeURIComponent(state.destDir)}`;
    if (player.dataset.loadedId !== item.id) {
      player.pause();
      player.src = streamUrl;
      player.dataset.loadedId = item.id;
      player.load();
    }

    el('sm-insp-title').textContent = item.title || item.filename;
    el('sm-insp-filename').textContent = item.filename || '';
    el('sm-insp-size').textContent = formatSize(item.size_bytes);
    el('sm-insp-modified').textContent = item.modified_at || '';
    el('sm-insp-source').textContent = item.source_label || item.source_type || '';
    el('sm-insp-project').textContent = item.project_id || 'Standalone / None';
    el('sm-insp-path').textContent = item.abs_path || '';

    const badgesEl = el('sm-insp-badges');
    const isBackup = isBackupItem(item);
    if (badgesEl) {
      const parts = [
        item.is_external
          ? '<span class="sm-chip sm-chip-ext">D: Archive</span>'
          : '<span class="sm-chip sm-chip-local">Local C:</span>',
        `<span class="${isBackup ? 'sm-chip sm-chip-backup' : 'sm-chip'}">${window.escapeHtml(item.source_label || '')}</span>`,
      ];
      if (item.youtube_url) {
        parts.push(`<a class="sm-chip sm-chip-yt" href="${window.escapeHtml(item.youtube_url)}" target="_blank" rel="noopener noreferrer" style="text-decoration:none;">📺 YouTube</a>`);
      }
      badgesEl.innerHTML = parts.join('');
    }

    const moveBtn = el('sm-btn-move-single');
    if (moveBtn) {
      moveBtn.disabled = Boolean(item.is_external) || isBackup || state.loading;
      moveBtn.textContent = item.is_external
        ? '✓ Already in Destination'
        : isBackup
          ? 'Backup / Temp (Delete Only)'
          : `📦 Move to ${state.destDir}`;
    }

    const openPlayerBtn = el('sm-btn-open-player');
    if (openPlayerBtn) {
      openPlayerBtn.style.display = item.project_id ? 'inline-flex' : 'none';
    }
  }

  function releasePreviewPlayerSync() {
    const player = el('sm-preview-player');
    if (!player) return;
    try {
      player.pause();
      player.removeAttribute('src');
      delete player.dataset.loadedId;
      player.load();
    } catch (_) {
      // Ignore media teardown errors
    }
  }

  async function releasePreviewPlayerIfAffected(ids) {
    if (!state.activeId || !ids.includes(state.activeId)) return;
    releasePreviewPlayerSync();
    await new Promise(resolve => setTimeout(resolve, 100));
  }

  function selectActiveVideo(id) {
    state.activeId = id;
    renderVideoList();
    renderInspector();
  }

  function renderConfirmModal() {
    const pending = state.pendingAction;
    if (!pending || pending.items.length === 0) {
      closeConfirmModal();
      return;
    }

    const modal = el('sm-confirm-modal');
    const titleEl = el('sm-confirm-title');
    const subtitleEl = el('sm-confirm-subtitle');
    const bannerEl = el('sm-confirm-banner');
    const listEl = el('sm-confirm-file-list');
    const submitBtn = el('sm-confirm-submit');
    if (!modal || !titleEl || !subtitleEl || !bannerEl || !listEl || !submitBtn) return;

    const items = pending.items;
    const totalBytes = items.reduce((acc, v) => acc + (v.size_bytes || 0), 0);
    const localCount = items.filter(v => !v.is_external).length;
    const extCount = items.length - localCount;
    const linkedProjects = new Set(items.map(v => v.project_id).filter(Boolean)).size;

    const scopeParts = [];
    if (localCount > 0) scopeParts.push(`${localCount} Local (C:)`);
    if (extCount > 0) scopeParts.push(`${extCount} D: Archive`);
    if (linkedProjects > 0) scopeParts.push(`${linkedProjects} linked project(s)`);
    const scopeSummary = scopeParts.length > 0 ? ` · ${scopeParts.join(', ')}` : '';

    if (pending.action === 'move') {
      titleEl.textContent = `Move ${items.length} Video(s) to Archive`;
      subtitleEl.textContent = `Total size: ${formatSize(totalBytes)}${scopeSummary}`;
      bannerEl.className = 'sm-confirm-banner is-move';
      bannerEl.innerHTML = `Files will be copied safely to <code>${window.escapeHtml(state.destDir)}</code>, verified, and removed from local storage. Linked project playback metadata will be updated automatically.`;
      submitBtn.className = 'btn-primary';
      submitBtn.textContent = `📦 Move ${items.length} Video(s)`;
    } else {
      titleEl.textContent = `Permanently Delete ${items.length} Video(s)`;
      subtitleEl.textContent = `Total space freed: ${formatSize(totalBytes)}${scopeSummary}`;
      bannerEl.className = 'sm-confirm-banner is-delete';
      bannerEl.textContent = items.length > 1
        ? `⚠️ Bulk delete: this permanently deletes all ${items.length} listed video files from disk and cannot be undone. Click ✕ next to any file to exclude it.`
        : '⚠️ This permanently deletes the selected video file from disk and cannot be undone.';
      submitBtn.className = 'btn-sec btn-danger';
      submitBtn.textContent = `🗑️ Permanently Delete ${items.length} Video(s)`;
    }

    listEl.innerHTML = items.map(item => {
      const rec = pending.action === 'delete' ? state.recommendations[item.id] : null;
      const recTag = rec
        ? `<span class="sm-chip sm-chip-rec${rec.confidence === 'high' ? ' is-high' : ''}" style="font-size:10px;">${window.escapeHtml(rec.reason)}</span>`
        : '';
      return `
      <div class="sm-confirm-file-item">
        <span style="min-width:0;overflow:hidden;text-overflow:ellipsis;white-space:nowrap;" title="${window.escapeHtml(item.abs_path)}">${window.escapeHtml(item.filename)}</span>
        <span class="sm-confirm-file-meta">
          ${recTag}
          <span style="color:var(--text-muted);white-space:nowrap;">${formatSize(item.size_bytes)}</span>
          ${items.length > 1 ? `<button type="button" class="sm-confirm-file-remove" data-sm-remove-pending="${window.escapeHtml(item.id)}" title="Exclude from this batch" aria-label="Exclude ${window.escapeHtml(item.filename)}">✕</button>` : ''}
        </span>
      </div>
    `;
    }).join('');

    modal.style.display = 'flex';
  }

  function openConfirmModal(action, ids) {
    const uniqueIds = Array.from(new Set(ids || []));
    const items = uniqueIds
      .map(id => state.videos.find(v => v.id === id))
      .filter(Boolean);
    if (items.length === 0) return;

    if (action === 'move') {
      const movable = items.filter(v => !v.is_external && !isBackupItem(v));
      if (movable.length === 0) {
        const onlyBackups = items.every(v => isBackupItem(v));
        setStatusBanner(
          onlyBackups
            ? 'Internal backup/temp files should be deleted rather than archived.'
            : 'Selected videos are already in the destination folder (or are internal backups/temp files).',
          'warn'
        );
        return;
      }
      state.pendingAction = { action: 'move', ids: movable.map(v => v.id), items: movable };
    } else {
      state.pendingAction = { action: 'delete', ids: items.map(v => v.id), items };
    }

    renderConfirmModal();
  }

  function closeConfirmModal() {
    const modal = el('sm-confirm-modal');
    if (modal) modal.style.display = 'none';
    state.pendingAction = null;
  }

  async function executePendingAction() {
    const pending = state.pendingAction;
    if (!pending || !pending.ids.length) return;

    const submitBtn = el('sm-confirm-submit');
    const cancelBtn = el('sm-confirm-cancel');
    if (submitBtn) {
      submitBtn.disabled = true;
      submitBtn.textContent = pending.action === 'move'
        ? `⏳ Moving ${pending.ids.length} Video(s)...`
        : `⏳ Deleting ${pending.ids.length} Video(s)...`;
    }
    if (cancelBtn) cancelBtn.disabled = true;
    state.loading = true;

    try {
      await releasePreviewPlayerIfAffected(pending.ids);

      const endpoint = pending.action === 'move' ? '/api/storage/move' : '/api/storage/delete';
      const resp = await window.apiJson(endpoint, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ ids: pending.ids, dest_dir: state.destDir }),
      });

      closeConfirmModal();

      const affectedProjects = new Set(
        pending.items.map(item => item.project_id).filter(Boolean)
      );

      if (pending.action === 'delete' && Array.isArray(resp.deleted_ids)) {
        resp.deleted_ids.forEach(id => state.selectedIds.delete(id));
        if (resp.deleted_ids.includes(state.activeId)) {
          state.activeId = null;
        }
      } else {
        pending.ids.forEach(id => state.selectedIds.delete(id));
        if (pending.ids.includes(state.activeId)) {
          state.activeId = null;
        }
      }
      if (state.lastSelectedId && !state.selectedIds.has(state.lastSelectedId)) {
        state.lastSelectedId = null;
      }

      if (pending.action === 'move') {
        const locked = (resp.results || []).filter(r => r.status === 'copied_local_locked');
        if (locked.length > 0) {
          setStatusBanner(
            `Copied ${resp.moved_count} video(s) to ${resp.destination_dir}, freed ${resp.freed_mb} MB. Note: ${locked.length} local file(s) could not be deleted because they are locked by another process.`,
            'warn'
          );
        } else if (resp.error_count > 0) {
          const firstErr = (resp.results || []).find(r => r.status === 'error')?.message || 'Some files failed';
          setStatusBanner(
            `Moved ${resp.moved_count} video(s) (${resp.freed_mb} MB freed), ${resp.error_count} failed: ${firstErr}`,
            'warn'
          );
        } else {
          setStatusBanner(
            `Moved ${resp.moved_count} video(s) to ${resp.destination_dir} and freed ${resp.freed_mb} MB.`,
            'ok'
          );
        }
      } else {
        if (resp.error_count > 0) {
          const firstErr = (resp.results || []).find(r => r.status === 'error')?.message || 'Some files failed';
          setStatusBanner(
            `Deleted ${resp.deleted_count} video(s) (${resp.freed_mb} MB freed), ${resp.error_count} failed: ${firstErr}`,
            'warn'
          );
        } else {
          setStatusBanner(
            `Deleted ${resp.deleted_count} video(s) and freed ${resp.freed_mb} MB.`,
            'ok'
          );
        }
      }

      await loadStorageVideos();
      if (affectedProjects.size > 0 && typeof window.loadProjectsList === 'function') {
        window.loadProjectsList();
      }
    } catch (err) {
      closeConfirmModal();
      setStatusBanner(err.message || 'Storage operation failed.', 'error');
    } finally {
      state.loading = false;
      if (submitBtn) submitBtn.disabled = false;
      if (cancelBtn) cancelBtn.disabled = false;
      updateSelectionControls();
    }
  }

  async function loadStorageVideos() {
    state.loading = true;
    const refreshBtn = el('sm-btn-refresh');
    if (refreshBtn) refreshBtn.disabled = true;

    try {
      const params = new URLSearchParams({
        location: state.location,
        include_external_subfolders: state.includeSubfolders ? 'true' : 'false',
      });
      if (state.destDir) {
        params.set('dest_dir', state.destDir);
      }

      const data = await window.apiJson(`/api/storage/videos?${params.toString()}`);
      state.videos = data.videos || [];
      state.summary = data.summary || null;
      if (data.destination_dir) {
        state.destDir = data.destination_dir;
        const destInput = el('sm-dest-dir');
        if (destInput && destInput.value !== data.destination_dir) {
          destInput.value = data.destination_dir;
        }
      }

      const existingIds = new Set(state.videos.map(v => v.id));
      state.selectedIds.forEach(id => {
        if (!existingIds.has(id)) state.selectedIds.delete(id);
      });
      Object.keys(state.recommendations).forEach(id => {
        if (!existingIds.has(id)) delete state.recommendations[id];
      });
      if (state.activeId && !existingIds.has(state.activeId)) {
        state.activeId = null;
      }

      renderSummary();
      renderVideoList();
      renderInspector();
    } catch (err) {
      setStatusBanner(err.message || 'Failed to scan storage videos.', 'error');
      const listEl = el('sm-video-list');
      if (listEl) {
        listEl.innerHTML = `<div class="sm-empty-state">Error loading videos: ${window.escapeHtml(err.message || 'Unknown error')}</div>`;
      }
    } finally {
      state.loading = false;
      if (refreshBtn) refreshBtn.disabled = false;
      updateSelectionControls();
    }
  }

  async function openFolder(pathKind, itemId) {
    try {
      await window.apiJson('/api/storage/open-folder', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          path_kind: pathKind,
          item_id: itemId || null,
          dest_dir: state.destDir,
        }),
      });
    } catch (err) {
      setStatusBanner(err.message || 'Could not open folder.', 'error');
    }
  }

  function bindEvents() {
    if (state.initialized) return;
    state.initialized = true;

    el('sm-btn-refresh')?.addEventListener('click', () => {
      setStatusBanner('');
      loadStorageVideos();
    });

    el('sm-btn-open-projects')?.addEventListener('click', () => openFolder('projects'));
    el('sm-btn-open-dest')?.addEventListener('click', () => openFolder('destination'));

    el('sm-btn-apply-dest')?.addEventListener('click', () => {
      const val = (el('sm-dest-dir')?.value || '').trim();
      if (!val) {
        setStatusBanner('Destination path cannot be empty.', 'warn');
        return;
      }
      state.destDir = val;
      setStatusBanner('');
      loadStorageVideos();
    });

    el('sm-dest-dir')?.addEventListener('keydown', e => {
      if (e.key === 'Enter') {
        e.preventDefault();
        el('sm-btn-apply-dest')?.click();
      }
    });

    document.querySelectorAll('.sm-loc-tab').forEach(btn => {
      btn.addEventListener('click', () => {
        const loc = btn.dataset.location || 'local';
        state.location = loc;
        document.querySelectorAll('.sm-loc-tab').forEach(tab => {
          const active = tab.dataset.location === loc;
          tab.classList.toggle('active', active);
          tab.setAttribute('aria-selected', active ? 'true' : 'false');
        });
        const subWrap = el('sm-subfolders-wrap');
        if (subWrap) {
          subWrap.style.display = (loc === 'external' || loc === 'all') ? 'inline-flex' : 'none';
        }
        state.selectedIds.clear();
        state.activeId = null;
        loadStorageVideos();
      });
    });

    el('sm-source-filter')?.addEventListener('change', e => {
      state.sourceFilter = e.target.value || 'all';
      renderVideoList();
    });

    el('sm-search-input')?.addEventListener('input', e => {
      state.search = e.target.value || '';
      renderVideoList();
    });

    el('sm-sort-select')?.addEventListener('change', e => {
      state.sort = e.target.value || 'newest';
      renderVideoList();
    });

    el('sm-include-subfolders')?.addEventListener('change', e => {
      state.includeSubfolders = Boolean(e.target.checked);
      loadStorageVideos();
    });

    el('sm-select-all')?.addEventListener('change', e => {
      const visible = getFilteredVideos();
      if (e.target.checked) {
        visible.forEach(v => state.selectedIds.add(v.id));
      } else {
        visible.forEach(v => state.selectedIds.delete(v.id));
      }
      state.lastSelectedId = null;
      renderVideoList();
    });

    el('sm-btn-bulk-mode')?.addEventListener('click', () => {
      setBulkMode(!state.bulkMode);
    });

    el('sm-btn-auto-decide')?.addEventListener('click', runAutoDecideCleanup);

    el('sm-quick-select')?.addEventListener('change', e => {
      const preset = e.target.value;
      if (preset) {
        applyQuickSelect(preset);
        e.target.value = '';
      }
    });

    el('sm-btn-invert-selection')?.addEventListener('click', invertVisibleSelection);
    el('sm-btn-clear-selection')?.addEventListener('click', clearSelection);

    el('sm-video-list')?.addEventListener('click', e => {
      const actionBtn = e.target.closest('[data-sm-action]');
      if (actionBtn) {
        e.stopPropagation();
        const id = actionBtn.dataset.smId;
        const action = actionBtn.dataset.smAction;
        if (id && action) openConfirmModal(action, [id]);
        return;
      }

      const checkbox = e.target.closest('.sm-row-check');
      if (checkbox) {
        e.stopPropagation();
        const id = checkbox.dataset.smCheckId;
        if (id) {
          toggleRowSelection(id, checkbox.checked, e.shiftKey);
        }
        return;
      }

      const row = e.target.closest('.sm-video-row');
      if (row && row.dataset.smRowId) {
        if (state.bulkMode || e.shiftKey) {
          toggleRowSelection(row.dataset.smRowId, undefined, e.shiftKey);
        } else {
          selectActiveVideo(row.dataset.smRowId);
        }
      }
    });

    el('sm-confirm-file-list')?.addEventListener('click', e => {
      const removeBtn = e.target.closest('[data-sm-remove-pending]');
      if (!removeBtn || !state.pendingAction) return;
      const removeId = removeBtn.dataset.smRemovePending;
      state.pendingAction.items = state.pendingAction.items.filter(item => item.id !== removeId);
      state.pendingAction.ids = state.pendingAction.items.map(item => item.id);
      state.selectedIds.delete(removeId);
      renderVideoList();
      renderConfirmModal();
    });

    el('sm-btn-batch-move')?.addEventListener('click', () => {
      openConfirmModal('move', Array.from(state.selectedIds));
    });

    el('sm-btn-batch-delete')?.addEventListener('click', () => {
      openConfirmModal('delete', Array.from(state.selectedIds));
    });

    el('sm-btn-move-single')?.addEventListener('click', () => {
      if (state.activeId) openConfirmModal('move', [state.activeId]);
    });

    el('sm-btn-delete-single')?.addEventListener('click', () => {
      if (state.activeId) openConfirmModal('delete', [state.activeId]);
    });

    el('sm-btn-open-folder')?.addEventListener('click', () => {
      if (state.activeId) openFolder('item', state.activeId);
    });

    el('sm-btn-open-player')?.addEventListener('click', () => {
      const item = state.videos.find(v => v.id === state.activeId);
      if (!item || !item.project_id) return;
      if (typeof window.selectProject === 'function') {
        window.selectProject(item.project_id);
      }
      if (typeof window.switchTab === 'function') {
        window.switchTab('preview');
      }
    });

    el('sm-confirm-close')?.addEventListener('click', closeConfirmModal);
    el('sm-confirm-cancel')?.addEventListener('click', closeConfirmModal);
    el('sm-confirm-submit')?.addEventListener('click', executePendingAction);

    el('sm-confirm-modal')?.addEventListener('click', e => {
      if (e.target === el('sm-confirm-modal')) closeConfirmModal();
    });

    document.addEventListener('keydown', e => {
      if (e.key === 'Escape') {
        const modal = el('sm-confirm-modal');
        if (modal && modal.style.display !== 'none') {
          closeConfirmModal();
        }
      }
    });
  }

  window.initStorageManager = function initStorageManager() {
    bindEvents();
    loadStorageVideos();
  };
})();
