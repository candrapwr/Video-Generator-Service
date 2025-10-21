const form = document.getElementById('generator-form');
const mediaInput = document.getElementById('media');
const dropArea = document.getElementById('drop-area');
const mediaList = document.getElementById('media-list');
const fileDropText = dropArea.querySelector('.file-drop-text');
const statusPanel = document.getElementById('status-panel');
const statusOutput = document.getElementById('status-output');
const statusTemplate = document.getElementById('status-template');

const POLL_INTERVAL_MS = 4000;
const STORAGE_KEY = 'video_gen_jobs';
const jobs = new Map();

const getStoredJobs = () => {
    try {
        return new Set(JSON.parse(localStorage.getItem(STORAGE_KEY)) || []);
    } catch (error) {
        console.warn('Failed to parse stored jobs', error);
        return new Set();
    }
};

const persistJobs = (jobSet) => {
    localStorage.setItem(STORAGE_KEY, JSON.stringify(Array.from(jobSet)));
};

const storedJobs = getStoredJobs();

const createJobCard = (jobId, initialData = {}) => {
    let article = statusOutput.querySelector(`.job[data-job-id="${jobId}"]`);
    if (!article) {
        const fragment = statusTemplate.content.cloneNode(true);
        article = fragment.querySelector('.job');
        article.dataset.jobId = jobId;
        article.querySelector('[data-role="job-id"]').textContent = jobId.slice(0, 8);
        statusOutput.prepend(fragment);
    }
    statusPanel.hidden = false;
    updateJobCard(jobId, initialData, article);
    return article;
};

const finalizeJob = (jobId) => {
    const interval = jobs.get(jobId);
    if (interval) {
        clearInterval(interval);
        jobs.delete(jobId);
    }
    if (storedJobs.has(jobId)) {
        storedJobs.delete(jobId);
        persistJobs(storedJobs);
    }
};

const updateJobCard = (jobId, payload, article = statusOutput.querySelector(`.job[data-job-id="${jobId}"]`)) => {
    if (!article) return;
    const statusValue = payload.status ?? 'unknown';
    const statusEl = article.querySelector('[data-role="status"]');
    statusEl.textContent = statusValue;
    statusEl.dataset.state = statusValue;
    const messageEl = article.querySelector('[data-role="message"]');
    messageEl.textContent = payload.message ?? '';
    const actionsEl = article.querySelector('[data-role="actions"]');
    actionsEl.innerHTML = '';

    if (payload.download_url) {
        const link = document.createElement('a');
        link.href = payload.download_url;
        link.target = '_blank';
        link.rel = 'noopener';
        link.textContent = 'Unduh Hasil';
        actionsEl.appendChild(link);
    }

    if (['completed', 'failed'].includes(statusValue)) {
        finalizeJob(jobId);
    }
};

const pollStatus = (jobId) => {
    if (jobs.has(jobId)) return;

    const interval = setInterval(async () => {
        try {
            const res = await fetch(`/status/${jobId}`);
            if (!res.ok) throw new Error('Gagal mendapatkan status');
            const data = await res.json();
            updateJobCard(jobId, data);

            if (['completed', 'failed'].includes(data.status)) {
                clearInterval(interval);
            }
        } catch (error) {
            console.error(error);
            clearInterval(interval);
            updateJobCard(jobId, {
                status: 'failed',
                message: 'Terjadi kesalahan saat memeriksa status.',
            });
        }
    }, POLL_INTERVAL_MS);

    jobs.set(jobId, interval);
};

const bootstrapJobs = async () => {
    try {
        const response = await fetch('/jobs');
        if (!response.ok) throw new Error('Gagal memuat daftar job.');
        const data = await response.json();
        if (!Array.isArray(data) || !data.length) {
            if (storedJobs.size) {
                storedJobs.clear();
                persistJobs(storedJobs);
            }
            if (!statusOutput.children.length) statusPanel.hidden = true;
            return;
        }

        const seenJobs = new Set();

        data.forEach((job) => {
            const { job_id: jobId } = job;
            if (!jobId) return;
            seenJobs.add(jobId);
            storedJobs.add(jobId);
            createJobCard(jobId, job);
            if (!['completed', 'failed'].includes(job.status)) {
                pollStatus(jobId);
            }
        });

        Array.from(storedJobs).forEach((jobId) => {
            if (!seenJobs.has(jobId)) {
                storedJobs.delete(jobId);
            }
        });

        persistJobs(storedJobs);
    } catch (error) {
        console.error(error);
    }
};

const buildFormData = () => {
    const formData = new FormData();
    Array.from(mediaInput.files).forEach((file) => formData.append('media_files', file));
    formData.append('audio_file', document.getElementById('audio').files[0]);
    formData.append('fps', document.getElementById('fps').value);
    const resolution = document.getElementById('resolution').value.trim();
    if (resolution) {
        formData.append('resolution', resolution);
    }
    if (document.getElementById('no_zoom').checked) {
        formData.append('no_zoom', 'true');
    }
    return formData;
};

const updateMediaList = () => {
    const files = Array.from(mediaInput.files);
    if (!files.length) {
        mediaList.hidden = true;
        mediaList.innerHTML = '';
        fileDropText.hidden = false;
        return;
    }

    mediaList.innerHTML = '';
    files.forEach((file) => {
        const item = document.createElement('li');
        const sizeKb = Math.max(file.size / 1024, 1).toFixed(0);
        item.textContent = `${file.name} • ${sizeKb} KB`;
        mediaList.appendChild(item);
    });
    mediaList.hidden = false;
    fileDropText.hidden = true;
};

form.addEventListener('submit', async (event) => {
    event.preventDefault();

    if (!mediaInput.files.length) {
        alert('Tambahkan minimal satu file media.');
        return;
    }

    const audio = document.getElementById('audio').files[0];
    if (!audio) {
        alert('File audio diperlukan.');
        return;
    }

    const submitButton = form.querySelector('button[type="submit"]');
    submitButton.disabled = true;
    submitButton.textContent = 'Memproses...';

    try {
        const response = await fetch('/generate', {
            method: 'POST',
            body: buildFormData(),
        });

        if (!response.ok) {
            const error = await response.json().catch(() => ({ detail: 'Unknown error' }));
            throw new Error(error.detail || 'Gagal memulai proses.');
        }

        const data = await response.json();
        const { job_id: jobId } = data;
        if (jobId) {
            storedJobs.add(jobId);
            persistJobs(storedJobs);
        }
        const card = createJobCard(jobId, { status: 'queued', message: 'Menunggu giliran render.' });
        updateJobCard(data.job_id, { status: 'processing', message: 'Render sedang berjalan...' }, card);
        pollStatus(data.job_id);
        form.reset();
        updateMediaList();
    } catch (error) {
        alert(error.message);
    } finally {
        submitButton.disabled = false;
        submitButton.textContent = 'Generate Video';
    }
});

const preventDefaults = (event) => {
    event.preventDefault();
    event.stopPropagation();
};

['dragenter', 'dragover'].forEach((name) => {
    dropArea.addEventListener(name, (event) => {
        preventDefaults(event);
        dropArea.classList.add('dragover');
    });
});

['dragleave', 'drop'].forEach((name) => {
    dropArea.addEventListener(name, (event) => {
        preventDefaults(event);
        if (name === 'drop') return;
        dropArea.classList.remove('dragover');
    });
});

dropArea.addEventListener('drop', (event) => {
    const files = event.dataTransfer?.files;
    if (!files?.length) return;
    dropArea.classList.remove('dragover');
    const dataTransfer = new DataTransfer();
    Array.from(files).forEach((file) => dataTransfer.items.add(file));
    mediaInput.files = dataTransfer.files;
    updateMediaList();
});

mediaInput.addEventListener('change', () => {
    updateMediaList();
});

window.addEventListener('DOMContentLoaded', () => {
    updateMediaList();
    bootstrapJobs();
});
