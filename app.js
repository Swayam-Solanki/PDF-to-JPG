/* Frontend Controller Logic - OmniConvert */

// Redirect console logs and errors to backend server for verification
(function() {
    const originalLog = console.log;
    console.log = function(...args) {
        originalLog.apply(console, args);
        fetch('/api/log', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ type: 'log', message: args.map(a => typeof a === 'object' ? JSON.stringify(a) : String(a)).join(' ') })
        }).catch(()=>{});
    };
    const originalError = console.error;
    console.error = function(...args) {
        originalError.apply(console, args);
        fetch('/api/log', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ type: 'error', message: args.map(a => typeof a === 'object' ? JSON.stringify(a) : String(a)).join(' ') })
        }).catch(()=>{});
    };
    window.addEventListener('error', function(event) {
        fetch('/api/log', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ type: 'error', message: `Uncaught Error: ${event.message} at ${event.filename}:${event.lineno}:${event.colno}` })
        }).catch(()=>{});
    });
})();

// State Management
let fileQueue = [];
let activeOperation = null;
let isConverting = false;
let sessionOutputFolder = "";

// Operations Configurations
const operations = {
    'jpg_to_png': { name: 'JPG to PNG', inputExts: ['jpg', 'jpeg'], outputExt: '.png', apiOp: 'img_to_png' },
    'png_to_jpg': { name: 'PNG to JPG', inputExts: ['png'], outputExt: '.jpg', apiOp: 'img_to_jpg' },
    'jpg_to_pdf': { name: 'JPG to PDF', inputExts: ['jpg', 'jpeg'], outputExt: '.pdf', apiOp: 'img_to_pdf' },
    'pdf_to_jpg': { name: 'PDF to JPG', inputExts: ['pdf'], outputExt: '_pages.zip', apiOp: 'pdf_to_jpg' },
    'merge_pdf':  { name: 'Merge PDF', inputExts: ['pdf'], outputExt: '_merged.pdf', apiOp: 'merge_pdfs', minFiles: 2 },
    'split_pdf':  { name: 'Split PDF', inputExts: ['pdf'], outputExt: '_split.pdf', apiOp: 'split_pdf' },
    'compress_image': { name: 'Compress Image', inputExts: ['jpg', 'jpeg', 'png', 'webp'], outputExt: '_compressed', apiOp: 'compress_image' },
    'docx_to_pdf': { name: 'Word to PDF', inputExts: ['docx'], outputExt: '.pdf', apiOp: 'docx_to_pdf' },
    'pdf_to_word': { name: 'PDF to Word', inputExts: ['pdf'], outputExt: '.docx', apiOp: 'pdf_to_docx' }
};

// DOM Elements
const dropZone = document.getElementById('drop-zone');
const fileInput = document.getElementById('file-input');
const outputFolderInput = document.getElementById('output-folder-input');
const browseFolderBtn = document.getElementById('browse-folder-btn');
const queueCard = document.getElementById('queue-card');
const queueList = document.getElementById('queue-list');
const clearQueueBtn = document.getElementById('clear-queue-btn');
const advancedCard = document.getElementById('advanced-card');
const advancedToggle = document.getElementById('advanced-toggle');
const advancedChevron = document.getElementById('advanced-chevron');
const advancedBody = document.getElementById('advanced-body');
const actionCard = document.getElementById('action-card');
const convertBtn = document.getElementById('convert-btn');
const progressWrapper = document.getElementById('progress-wrapper');
const progressStatus = document.getElementById('progress-status');
const progressPercentage = document.getElementById('progress-percentage');
const progressBarFill = document.getElementById('progress-bar-fill');
const postConversionCard = document.getElementById('post-conversion-card');
const openFolderBtn = document.getElementById('open-folder-btn');
const downloadZipBtn = document.getElementById('download-zip-btn');
const conversionSummaryText = document.getElementById('conversion-summary-text');
const emptyState = document.getElementById('empty-state');
const logContainer = document.getElementById('log-container');
const logList = document.getElementById('log-list');
const batchStatsBadge = document.getElementById('batch-stats-badge');
const themeToggleBtn = document.getElementById('theme-toggle-btn');
const themeSunIcon = document.getElementById('theme-sun-icon');
const themeMoonIcon = document.getElementById('theme-moon-icon');

// Config Sliders
const qualitySlider = document.getElementById('quality-slider');
const qualityValue = document.getElementById('quality-value');
const resizeSlider = document.getElementById('resize-slider');
const resizeValue = document.getElementById('resize-value');
const dpiSelect = document.getElementById('dpi-select');
const pagesInput = document.getElementById('pages-input');

/* Theme Toggle initialization */
function initTheme() {
    const savedTheme = localStorage.getItem('theme') || (window.matchMedia('(prefers-color-scheme: light)').matches ? 'light' : 'dark');
    setTheme(savedTheme);
}

function setTheme(theme) {
    document.documentElement.setAttribute('data-theme', theme);
    localStorage.setItem('theme', theme);
    if (theme === 'dark') {
        themeSunIcon.classList.remove('hidden');
        themeMoonIcon.classList.add('hidden');
    } else {
        themeSunIcon.classList.add('hidden');
        themeMoonIcon.classList.remove('hidden');
    }
}

themeToggleBtn.addEventListener('click', () => {
    const currentTheme = document.documentElement.getAttribute('data-theme');
    setTheme(currentTheme === 'dark' ? 'light' : 'dark');
});

/* Collapsible Advanced Options Toggle */
advancedToggle.addEventListener('click', () => {
    const isHidden = advancedBody.classList.contains('hidden');
    if (isHidden) {
        advancedBody.classList.remove('hidden');
        advancedChevron.classList.add('expanded');
        advancedChevron.textContent = "▲";
    } else {
        advancedBody.classList.add('hidden');
        advancedChevron.classList.remove('expanded');
        advancedChevron.textContent = "▼";
    }
});

/* Sliders Event Listeners */
qualitySlider.addEventListener('input', (e) => {
    qualityValue.textContent = `${e.target.value}%`;
});

resizeSlider.addEventListener('input', (e) => {
    const val = e.target.value;
    resizeValue.textContent = val === "100" ? "100% (Original)" : `${val}%`;
});

/* Browse Folder Button Integration */
browseFolderBtn.addEventListener('click', async () => {
    try {
        browseFolderBtn.disabled = true;
        const res = await fetch('/api/browse_folder', { method: 'POST' });
        const data = await res.json();
        if (data.folder) {
            sessionOutputFolder = data.folder;
            outputFolderInput.value = data.folder;
        }
    } catch (err) {
        console.error(err);
    } finally {
        browseFolderBtn.disabled = false;
    }
});

/* Open Output Folder Trigger */
openFolderBtn.addEventListener('click', async () => {
    const path = outputFolderInput.value.trim();
    try {
        const res = await fetch('/api/open_folder', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ path: path })
        });
        const data = await res.json();
        if (data.error) {
            alert(`Error opening folder: ${data.error}`);
        }
    } catch (err) {
        console.error(err);
        alert("Failed to open output directory.");
    }
});

/* Drag and Drop event listeners */
dropZone.addEventListener('dragover', (e) => {
    e.preventDefault();
    dropZone.classList.add('dragover');
});

dropZone.addEventListener('dragleave', () => {
    dropZone.classList.remove('dragover');
});

dropZone.addEventListener('drop', (e) => {
    e.preventDefault();
    dropZone.classList.remove('dragover');
    if (e.dataTransfer.files.length > 0) {
        addFilesToQueue(e.dataTransfer.files);
    }
});

dropZone.addEventListener('click', () => {
    fileInput.click();
});

fileInput.addEventListener('change', (e) => {
    if (e.target.files.length > 0) {
        addFilesToQueue(e.target.files);
    }
});

/* Helper to extract extension */
function getFileExt(name) {
    return name.split('.').pop().toLowerCase();
}

/* Manage Queue Files */
function addFilesToQueue(fileList) {
    if (isConverting) return;
    
    for (let file of fileList) {
        if (fileQueue.some(item => item.name === file.name && item.size === file.size)) {
            continue;
        }
        
        fileQueue.push({
            id: 'file-' + Math.random().toString(36).substr(2, 9),
            file: file,
            name: file.name,
            size: file.size,
            status: 'pending',
            blob: null,
            outputName: null,
            error: null
        });
    }
    
    updateQueueUI();
    updateConversionButtons();
}

function removeFileFromQueue(id) {
    if (isConverting) return;
    fileQueue = fileQueue.filter(item => item.id !== id);
    updateQueueUI();
    updateConversionButtons();
}

clearQueueBtn.addEventListener('click', () => {
    if (isConverting) return;
    fileQueue = [];
    activeOperation = null;
    updateQueueUI();
    updateConversionButtons();
    postConversionCard.classList.add('hidden');
    progressWrapper.classList.add('hidden');
    
    // De-activate all buttons
    document.querySelectorAll('.tool-btn').forEach(btn => btn.classList.remove('active'));
});

/* Update Buttons Enabled/Disabled States based on Queue contents */
function updateConversionButtons() {
    let activeOpStillValid = false;
    
    document.querySelectorAll('.tool-btn').forEach(btn => {
        const opId = btn.getAttribute('data-op');
        const config = operations[opId];
        
        // Count matching files in queue
        const matchingFiles = fileQueue.filter(item => config.inputExts.includes(getFileExt(item.name)));
        const minRequired = config.minFiles || 1;
        
        if (matchingFiles.length >= minRequired) {
            btn.disabled = false;
            btn.classList.remove('disabled');
            if (opId === activeOperation) {
                activeOpStillValid = true;
            }
        } else {
            btn.disabled = true;
            btn.classList.add('disabled');
            btn.classList.remove('active');
            if (opId === activeOperation) {
                activeOperation = null;
            }
        }
    });
    
    // Auto-select the first available enabled button if nothing is active
    if (!activeOperation) {
        const firstEnabled = document.querySelector('.tool-btn:not(.disabled)');
        if (firstEnabled) {
            const opId = firstEnabled.getAttribute('data-op');
            selectOperation(opId);
        } else {
            disableActionCards();
        }
    } else {
        // Refresh filtering
        updateQueueUI();
    }
}

/* Operation selection logic */
document.querySelectorAll('.tool-btn').forEach(btn => {
    btn.addEventListener('click', () => {
        if (isConverting || btn.classList.contains('disabled')) return;
        const opId = btn.getAttribute('data-op');
        selectOperation(opId);
    });
});

function selectOperation(opId) {
    activeOperation = opId;
    
    // Highlight button
    document.querySelectorAll('.tool-btn').forEach(btn => {
        if (btn.getAttribute('data-op') === opId) {
            btn.classList.add('active');
        } else {
            btn.classList.remove('active');
        }
    });
    
    // Enable Configuration panels
    advancedCard.classList.remove('disabled');
    actionCard.classList.remove('disabled');
    convertBtn.disabled = false;
    convertBtn.classList.remove('disabled');
    
    // Dynamic settings adjustment
    toggleAdvancedOptionsFields(opId);
    
    // Refresh visual filters on queue
    updateQueueUI();
}

function disableActionCards() {
    advancedCard.classList.add('disabled');
    actionCard.classList.add('disabled');
    convertBtn.disabled = true;
    convertBtn.classList.add('disabled');
    document.getElementById('filtered-badge').classList.add('hidden');
}

function toggleAdvancedOptionsFields(op) {
    document.getElementById('opt-quality-group').classList.add('hidden');
    document.getElementById('opt-resize-group').classList.add('hidden');
    document.getElementById('opt-dpi-group').classList.add('hidden');
    document.getElementById('opt-pages-group').classList.add('hidden');
    
    if (op === 'pdf_to_jpg' || op === 'pdf_to_png') {
        document.getElementById('opt-dpi-group').classList.remove('hidden');
        document.getElementById('opt-pages-group').classList.remove('hidden');
    } else if (op === 'split_pdf') {
        document.getElementById('opt-pages-group').classList.remove('hidden');
    } else if (op === 'compress_image') {
        document.getElementById('opt-quality-group').classList.remove('hidden');
        document.getElementById('opt-resize-group').classList.remove('hidden');
    } else if (op === 'jpg_to_png' || op === 'png_to_jpg' || op === 'img_to_webp') {
        document.getElementById('opt-quality-group').classList.remove('hidden');
    }
}

/* Update Queue List rendering */
function updateQueueUI() {
    const emptyPrompt = document.getElementById('queue-empty-prompt');
    
    if (fileQueue.length === 0) {
        emptyPrompt.classList.remove('hidden');
        queueList.querySelectorAll('.queue-item').forEach(el => el.remove());
        disableActionCards();
        return;
    }
    
    emptyPrompt.classList.add('hidden');
    
    // Keep reference elements that are currently rendered to avoid full redraw
    const renderedIds = Array.from(queueList.querySelectorAll('.queue-item')).map(el => el.id);
    const queueIds = fileQueue.map(item => item.id);
    
    // Remove deleted elements
    renderedIds.forEach(id => {
        if (!queueIds.includes(id)) {
            document.getElementById(id).remove();
        }
    });
    
    // Insert or update elements
    fileQueue.forEach(item => {
        let el = document.getElementById(item.id);
        const sizeMB = (item.size / (1024 * 1024)).toFixed(2);
        
        if (!el) {
            el = document.createElement('div');
            el.className = 'queue-item';
            el.id = item.id;
            queueList.appendChild(el);
        }
        
        el.innerHTML = `
            <div class="queue-item-info">
                <span class="queue-item-name" title="${item.name}">${item.name}</span>
                <span class="queue-item-size">${sizeMB} MB</span>
            </div>
            <span class="queue-item-status status-${item.status}">${capitalize(item.status)}</span>
            <button class="mini-remove-btn" onclick="event.stopPropagation(); removeFileFromQueue('${item.id}')">✕</button>
        `;
        
        // Filter Class application
        if (activeOperation) {
            const config = operations[activeOperation];
            const isMatch = config.inputExts.includes(getFileExt(item.name));
            if (isMatch) {
                el.classList.add('matched');
                el.classList.remove('faded');
            } else {
                el.classList.remove('matched');
                el.classList.add('faded');
            }
            document.getElementById('filtered-badge').classList.remove('hidden');
        } else {
            el.classList.remove('matched');
            el.classList.remove('faded');
            document.getElementById('filtered-badge').classList.add('hidden');
        }
    });
}

function capitalize(text) {
    return text.charAt(0).toUpperCase() + text.slice(1);
}

/* Execute Conversions */
convertBtn.addEventListener('click', async () => {
    console.log("convertBtn clicked. Queue length:", fileQueue.length, "isConverting:", isConverting, "activeOperation:", activeOperation);
    if (fileQueue.length === 0 || isConverting || !activeOperation) {
        console.log("Early return triggered in convertBtn click.");
        return;
    }
    
    const config = operations[activeOperation];
    const outputFolder = outputFolderInput.value.trim();
    
    // Get only the matching files for the selected tool
    const filesToConvert = fileQueue.filter(item => config.inputExts.includes(getFileExt(item.name)));
    const minRequired = config.minFiles || 1;
    
    console.log("Matching files count:", filesToConvert.length, "minRequired:", minRequired);
    if (filesToConvert.length < minRequired) {
        console.log("Min files requirement check failed.");
        alert(`This tool requires at least ${minRequired} matching files.`);
        return;
    }
    
    // State UI Locked
    isConverting = true;
    toggleUIStateDisabled(true);
    
    progressWrapper.classList.remove('hidden');
    postConversionCard.classList.add('hidden');
    if (emptyState) emptyState.classList.add('hidden');
    logContainer.classList.remove('hidden');
    logList.innerHTML = '';
    
    updateGlobalProgress(0, filesToConvert.length, "Starting conversions...");
    
    let successCount = 0;
    let failCount = 0;
    
    // Reset status of non-matching files to pending, matching to pending/converting
    fileQueue.forEach(item => {
        if (!filesToConvert.includes(item)) {
            item.status = 'pending';
            updateItemStatus(item.id, 'pending');
        }
    });
    
    // 1. PDF Merge Pipeline
    if (activeOperation === 'merge_pdf') {
        updateGlobalProgress(0, filesToConvert.length, "Merging PDFs...");
        filesToConvert.forEach(item => updateItemStatus(item.id, 'converting'));
        
        const formData = new FormData();
        filesToConvert.forEach(item => {
            formData.append('files', item.file);
        });
        formData.append('output_folder', outputFolder);
        
        try {
            const res = await fetch('/api/merge', {
                method: 'POST',
                body: formData
            });
            
            if (res.ok) {
                const blob = await res.blob();
                const objUrl = URL.createObjectURL(blob);
                const outName = "merged_documents.pdf";
                
                filesToConvert.forEach(item => {
                    item.status = 'done';
                    item.blob = blob;
                    item.outputName = outName;
                    updateItemStatus(item.id, 'done');
                });
                
                successCount = filesToConvert.length;
                addLogItem("merged_documents.pdf", "merge_pdf", "success", objUrl, outName);
            } else {
                const errData = await res.json();
                const errMsg = errData.error || "Failed to merge files.";
                filesToConvert.forEach(item => {
                    item.status = 'failed';
                    item.error = errMsg;
                    updateItemStatus(item.id, 'failed');
                });
                failCount = filesToConvert.length;
                addLogItem("merged_documents.pdf", "merge_pdf", "failed", null, null, errMsg);
            }
        } catch (err) {
            console.error(err);
            filesToConvert.forEach(item => {
                item.status = 'failed';
                item.error = err.message;
                updateItemStatus(item.id, 'failed');
            });
            failCount = filesToConvert.length;
            addLogItem("merged_documents.pdf", "merge_pdf", "failed", null, null, err.message);
        }
        
    } else {
        // 2. Sequential file-by-file Conversions
        for (let idx = 0; idx < filesToConvert.length; idx++) {
            const item = filesToConvert[idx];
            updateGlobalProgress(idx, filesToConvert.length, `Converting file ${idx + 1} of ${filesToConvert.length}: ${item.name}...`);
            item.status = 'converting';
            updateItemStatus(item.id, 'converting');
            
            const formData = new FormData();
            formData.append('file', item.file);
            formData.append('operation', config.apiOp);
            formData.append('output_folder', outputFolder);
            formData.append('dpi', dpiSelect.value);
            formData.append('quality', qualitySlider.value);
            formData.append('resize', resizeSlider.value);
            formData.append('pages', pagesInput.value.trim());
            
            try {
                const res = await fetch('/api/convert', {
                    method: 'POST',
                    body: formData
                });
                
                if (res.ok) {
                    const blob = await res.blob();
                    const objUrl = URL.createObjectURL(blob);
                    
                    const outExt = resolveOutputExtension(item.name, activeOperation);
                    const baseName = item.name.replace(/\.[^/.]+$/, "");
                    const outName = `${baseName}${outExt}`;
                    
                    item.status = 'done';
                    item.blob = blob;
                    item.outputName = outName;
                    successCount++;
                    
                    updateItemStatus(item.id, 'done');
                    addLogItem(item.name, activeOperation, "success", objUrl, outName);
                } else {
                    const errData = await res.json();
                    const errMsg = errData.error || "Failed to convert file.";
                    
                    item.status = 'failed';
                    item.error = errMsg;
                    failCount++;
                    
                    updateItemStatus(item.id, 'failed');
                    addLogItem(item.name, activeOperation, "failed", null, null, errMsg);
                }
            } catch (err) {
                console.error(err);
                item.status = 'failed';
                item.error = err.message;
                failCount++;
                
                updateItemStatus(item.id, 'failed');
                addLogItem(item.name, activeOperation, "failed", null, null, err.message);
            }
        }
    }
    
    // Complete Batch Operation
    updateGlobalProgress(filesToConvert.length, filesToConvert.length, "Batch conversion completed.");
    
    // Show Summary Card
    progressWrapper.classList.add('hidden');
    postConversionCard.classList.remove('hidden');
    
    if (failCount === 0) {
        conversionSummaryText.textContent = `${successCount} of ${filesToConvert.length} files converted successfully.`;
        conversionSummaryText.style.color = 'var(--color-success)';
    } else {
        conversionSummaryText.textContent = `${successCount} converted successfully, ${failCount} failed.`;
        conversionSummaryText.style.color = 'var(--color-warning)';
    }
    
    // Display Batch Badge stats
    batchStatsBadge.textContent = `${successCount} successful`;
    batchStatsBadge.classList.remove('hidden');
    
    isConverting = false;
    toggleUIStateDisabled(false);
});

function updateGlobalProgress(current, total, statusText) {
    const pct = Math.round((current / total) * 100);
    progressStatus.textContent = statusText;
    progressPercentage.textContent = `${pct}%`;
    progressBarFill.style.width = `${pct}%`;
}

function updateItemStatus(id, status) {
    const el = document.getElementById(id);
    if (el) {
        const statEl = el.querySelector('.queue-item-status');
        if (statEl) {
            statEl.className = `queue-item-status status-${status}`;
            statEl.textContent = capitalize(status);
        }
    }
}

function toggleUIStateDisabled(disable) {
    fileInput.disabled = disable;
    outputFolderInput.disabled = disable;
    browseFolderBtn.disabled = disable;
    clearQueueBtn.disabled = disable;
    convertBtn.disabled = disable;
    
    // Disable tool buttons
    document.querySelectorAll('.tool-btn').forEach(btn => {
        if (disable) {
            btn.classList.add('disabled');
        } else {
            // Recalculate states later
        }
    });
    
    // Sliders
    qualitySlider.disabled = disable;
    resizeSlider.disabled = disable;
    dpiSelect.disabled = disable;
    pagesInput.disabled = disable;
    
    if (disable) {
        convertBtn.classList.add('disabled');
        convertBtn.querySelector('.btn-loader').classList.remove('hidden');
        convertBtn.querySelector('.btn-text').textContent = "Converting...";
    } else {
        convertBtn.classList.remove('disabled');
        convertBtn.querySelector('.btn-loader').classList.add('hidden');
        convertBtn.querySelector('.btn-text').textContent = "Convert Files";
        // Recalculate button states
        updateConversionButtons();
    }
}

function resolveOutputExtension(filename, op) {
    const config = operations[op];
    return config.outputExt;
}

function getOperationName(op) {
    const config = operations[op];
    return config ? config.name : op;
}

/* Insert row into activity logs */
function addLogItem(filename, op, status, downloadUrl, outputName, errorMsg = "") {
    const div = document.createElement('div');
    div.className = 'log-item';
    
    const opName = getOperationName(op);
    const statusText = status === "success" ? "Success" : "Failed";
    const statusClass = status === "success" ? "success" : "failed";
    const dlDisabledClass = status === "success" ? "" : "disabled";
    
    div.innerHTML = `
        <span class="log-file" title="${filename}">${filename}</span>
        <span class="log-op">${opName}</span>
        <span class="log-status ${statusClass}" title="${errorMsg}">${statusText} ${errorMsg ? '⚠️' : ''}</span>
        <div class="log-action">
            <button class="log-dl-btn ${dlDisabledClass}" ${status === 'success' ? '' : 'disabled'} title="Download converted file">
                📥
            </button>
        </div>
    `;
    
    if (status === 'success') {
        div.querySelector('.log-dl-btn').addEventListener('click', () => {
            const link = document.createElement('a');
            link.href = downloadUrl;
            link.download = outputName;
            document.body.appendChild(link);
            link.click();
            document.body.removeChild(link);
        });
    }
    
    logList.appendChild(div);
}

/* ZIP Download Trigger */
downloadZipBtn.addEventListener('click', async () => {
    if (fileQueue.length === 0) return;
    
    const zip = new JSZip();
    let count = 0;
    
    fileQueue.forEach(item => {
        if (item.status === 'done' && item.blob) {
            zip.file(item.outputName, item.blob);
            count++;
        }
    });
    
    if (count === 0) {
        alert("No successfully converted files to download.");
        return;
    }
    
    try {
        downloadZipBtn.disabled = true;
        const zipBlob = await zip.generateAsync({ type: "blob" });
        const link = document.createElement('a');
        link.href = URL.createObjectURL(zipBlob);
        link.download = "converted_files.zip";
        document.body.appendChild(link);
        link.click();
        document.body.removeChild(link);
        URL.revokeObjectURL(link.href);
    } catch (err) {
        console.error(err);
        alert(`Failed generating ZIP package: ${err.message}`);
    } finally {
        downloadZipBtn.disabled = false;
    }
});

// Run Initializations
initTheme();
// Clean UI state initially
disableActionCards();
// Bind events on elements added dynamically in script
window.removeFileFromQueue = removeFileFromQueue;
