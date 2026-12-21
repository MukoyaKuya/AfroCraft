document.addEventListener('DOMContentLoaded', function() {
    const changelistForm = document.getElementById('changelist-form');
    if (!changelistForm) return;

    const modelLabels = {
        'model-question': 'question',
        'model-creatorprofile': 'creator profile',
    };
    const objectLabel = getObjectLabel();
    let activeDeleteIds = [];

    // Listen for form submit
    changelistForm.addEventListener('submit', function(e) {
        // Get selected action from the dropdowns (top or bottom)
        const actionSelect = document.querySelector('select[name="action"]');
        if (!actionSelect) return;
        
        const action = actionSelect.value;
        if (isDeleteAction(action, actionSelect)) {
            // Check if confirmation post flag is already present
            if (document.querySelector('input[name="post"][value="yes"]')) {
                return; // Let the form submit normally
            }

            const checkedCheckboxes = document.querySelectorAll('input[name="_selected_action"]:checked');
            if (checkedCheckboxes.length === 0) {
                return; // Let Django handle standard browser error message
            }

            e.preventDefault();
            
            // Collect IDs
            const ids = Array.from(checkedCheckboxes).map(cb => cb.value);
            
            // Open the custom delete confirmation modal
            openCustomDeleteModal(ids, { mode: 'bulk' });
        }
    });

    document.querySelectorAll('a[href$="/delete/"], a.admin-delete-link, a.button').forEach(function(link) {
        if (!isDeleteLink(link)) return;

        link.addEventListener('click', function(e) {
            const objectId = getObjectIdFromDeleteUrl(link.href);
            if (!objectId) return;

            e.preventDefault();
            openCustomDeleteModal([objectId], { mode: 'row' });
        });
    });

    function openCustomDeleteModal(ids, options) {
        activeDeleteIds = ids;
        options = options || {};

        // Remove existing modal if any
        const existingModal = document.getElementById('custom-delete-modal-overlay');
        if (existingModal) existingModal.remove();

        // Create Modal Overlay
        const overlay = document.createElement('div');
        overlay.id = 'custom-delete-modal-overlay';
        overlay.className = 'delete-modal-overlay';

        // Modal Content Card
        const pluralLabel = pluralize(objectLabel, ids.length);
        const countText = `${ids.length} ${pluralLabel}`;
        const modalHtml = `
            <div class="delete-modal-card" role="dialog" aria-modal="true" aria-labelledby="delete-modal-title">
                <div class="delete-modal-header">
                    <div class="delete-modal-title-wrapper">
                        <span class="delete-modal-icon-badge">
                            <svg class="delete-modal-icon" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                                <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M19 7l-.867 12.142A2 2 0 0116.138 21H7.862a2 2 0 01-1.995-1.858L5 7m5 4v6m4-6v6m1-10V4a1 1 0 00-1-1h-4a1 1 0 00-1 1v3M4 7h16"></path>
                            </svg>
                        </span>
                        <h3 id="delete-modal-title">Delete ${escapeHtml(pluralLabel)}?</h3>
                    </div>
                    <button type="button" class="delete-modal-close-btn" id="custom-delete-modal-close" aria-label="Close delete dialog">&times;</button>
                </div>
                <div class="delete-modal-body">
                    <div class="delete-modal-summary">
                        You are about to permanently delete <strong id="delete-selected-count">${escapeHtml(countText)}</strong>. This cannot be undone.
                    </div>
                    
                    <div id="delete-modal-loading" class="delete-modal-loading">
                        <div class="delete-spinner"></div>
                        <span>Checking related records...</span>
                    </div>

                    <div id="delete-modal-error" class="delete-modal-error-box hidden">
                        <div class="error-msg-header">Deletion Blocked</div>
                        <div id="delete-error-text" class="error-msg-text"></div>
                    </div>

                    <div id="delete-modal-results" class="delete-modal-results hidden">
                        <p class="delete-modal-subtitle">The following related items will be permanently deleted too:</p>
                        <div id="delete-modal-list-box" class="delete-modal-list-box"></div>
                    </div>
                </div>
                <div class="delete-modal-footer">
                    <button type="button" class="delete-btn-cancel" id="custom-delete-btn-cancel">Cancel</button>
                    <button type="button" class="delete-btn-confirm disabled" id="custom-delete-btn-confirm" disabled>Delete ${escapeHtml(pluralLabel)}</button>
                </div>
            </div>
        `;

        overlay.innerHTML = modalHtml;
        document.body.appendChild(overlay);

        // Bind close events
        document.getElementById('custom-delete-modal-close').addEventListener('click', closeModal);
        document.getElementById('custom-delete-btn-cancel').addEventListener('click', closeModal);
        overlay.addEventListener('click', function(e) {
            if (e.target === overlay) closeModal();
        });
        document.addEventListener('keydown', handleModalKeydown);

        // Load deletable objects summary
        fetchDeleteSummary(ids, options);
    }

    function closeModal() {
        const overlay = document.getElementById('custom-delete-modal-overlay');
        if (overlay) {
            overlay.classList.add('fade-out');
            setTimeout(() => {
                overlay.remove();
                document.removeEventListener('keydown', handleModalKeydown);
            }, 200);
        }
    }

    function handleModalKeydown(event) {
        if (event.key === 'Escape') {
            closeModal();
        }
    }

    function fetchDeleteSummary(ids, options) {
        const csrfToken = document.querySelector('input[name="csrfmiddlewaretoken"]').value;
        const formData = new FormData();
        ids.forEach(id => formData.append('ids[]', id));
        formData.append('csrfmiddlewaretoken', csrfToken);

        const loadingEl = document.getElementById('delete-modal-loading');
        const resultsEl = document.getElementById('delete-modal-results');
        const listBoxEl = document.getElementById('delete-modal-list-box');
        const errorEl = document.getElementById('delete-modal-error');
        const errorTextEl = document.getElementById('delete-error-text');
        const confirmBtn = document.getElementById('custom-delete-btn-confirm');

        fetch('confirm-delete-ajax/', {
            method: 'POST',
            body: formData,
            headers: {
                'X-Requested-With': 'XMLHttpRequest'
            }
        })
        .then(response => {
            if (!response.ok) throw new Error('Network response error');
            return response.json();
        })
        .then(data => {
            loadingEl.classList.add('hidden');

            if (data.perms_needed && data.perms_needed.length > 0) {
                errorTextEl.innerHTML = `You do not have permission to delete one or more related objects: <br><ul>${data.perms_needed.map(p => `<li>${escapeHtml(p)}</li>`).join('')}</ul>`;
                errorEl.classList.remove('hidden');
                confirmBtn.classList.add('disabled');
                confirmBtn.disabled = true;
            } else if (data.protected && data.protected.length > 0) {
                errorTextEl.innerHTML = `This deletion is blocked because the following related items are protected: <br><ul>${data.protected.map(p => `<li>${escapeHtml(p)}</li>`).join('')}</ul>`;
                errorEl.classList.remove('hidden');
                confirmBtn.classList.add('disabled');
                confirmBtn.disabled = true;
            } else {
                listBoxEl.innerHTML = data.html || '<p class="no-relations">No related objects will be affected.</p>';
                resultsEl.classList.remove('hidden');
                
                // Enable confirm delete action
                confirmBtn.classList.remove('disabled');
                confirmBtn.disabled = false;
                confirmBtn.addEventListener('click', function() {
                    prepareConfirmedDeleteSubmit(activeDeleteIds, options);

                    // Show deleting state
                    confirmBtn.innerText = 'Deleting...';
                    confirmBtn.disabled = true;
                    changelistForm.submit();
                });
            }
        })
        .catch(error => {
            console.error('Error fetching delete details:', error);
            loadingEl.classList.add('hidden');
            errorTextEl.innerText = 'An error occurred while fetching database dependencies. Please try again.';
            errorEl.classList.remove('hidden');
        });
    }

    function prepareConfirmedDeleteSubmit(ids, options) {
        removeInjectedDeleteInputs();
        setDeleteAction();

        if (options && options.mode === 'row') {
            document.querySelectorAll('input[name="_selected_action"]').forEach(function(checkbox) {
                checkbox.checked = false;
            });
        }

        ids.forEach(function(id) {
            if (options && options.mode === 'row') {
                const selectedInput = document.createElement('input');
                selectedInput.type = 'hidden';
                selectedInput.name = '_selected_action';
                selectedInput.value = id;
                selectedInput.className = 'custom-delete-injected-input';
                changelistForm.appendChild(selectedInput);
            }
        });

        const postInput = document.createElement('input');
        postInput.type = 'hidden';
        postInput.name = 'post';
        postInput.value = 'yes';
        postInput.className = 'custom-delete-injected-input';
        changelistForm.appendChild(postInput);
    }

    function removeInjectedDeleteInputs() {
        document.querySelectorAll('.custom-delete-injected-input').forEach(function(input) {
            input.remove();
        });
    }

    function setDeleteAction() {
        const actionSelects = Array.from(document.querySelectorAll('select[name="action"]'));
        const deleteOption = actionSelects
            .flatMap(select => Array.from(select.options))
            .find(option => isDeleteAction(option.value, option));

        if (!deleteOption) return;

        actionSelects.forEach(function(select) {
            const matchingOption = Array.from(select.options).find(option => option.value === deleteOption.value);
            if (matchingOption) {
                select.value = matchingOption.value;
            }
        });
    }

    function isDeleteAction(action, source) {
        const label = source && source.selectedOptions ? source.selectedOptions[0]?.textContent : source?.textContent;
        return action === 'delete_selected' || action === 'delete_selected_posts' || /delete/i.test(label || '');
    }

    function isDeleteLink(link) {
        const text = (link.textContent || '').trim();
        const href = link.getAttribute('href') || '';
        return href.includes('/delete/') && /delete/i.test(text || link.getAttribute('aria-label') || href);
    }

    function getObjectIdFromDeleteUrl(href) {
        try {
            const url = new URL(href, window.location.href);
            const parts = url.pathname.split('/').filter(Boolean);
            const deleteIndex = parts.lastIndexOf('delete');
            return deleteIndex > 0 ? parts[deleteIndex - 1] : null;
        } catch (error) {
            return null;
        }
    }

    function getObjectLabel() {
        for (const className of document.body.classList) {
            if (modelLabels[className]) {
                return modelLabels[className];
            }
        }
        return 'item';
    }

    function pluralize(label, count) {
        if (count === 1) return label;
        if (label.endsWith('y')) return `${label.slice(0, -1)}ies`;
        return `${label}s`;
    }

    function escapeHtml(value) {
        return String(value)
            .replace(/&/g, '&amp;')
            .replace(/</g, '&lt;')
            .replace(/>/g, '&gt;')
            .replace(/"/g, '&quot;')
            .replace(/'/g, '&#039;');
    }
});
