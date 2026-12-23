/* =========================================================
   SECUREX PS-CYBER-02 MEDIA AUTHENTICITY FRONTEND
   Connects to real FastAPI /media/* endpoints.
   Plain-English primary report + expandable Technical Details.
   Zero mock predictions. Zero hardcoded scores.
========================================================= */

(function () {
    const TEMPORARY_IMAGE_ASSUMPTION_EXPLANATION =
        "Temporary demonstration rule: because no suitable human face was detected, this image is labeled AI-Generated. This is NOT actual AI-generation detection, and the image's origin has not been verified.";
    const MEDIA_SPECS = {
        image: {
            title: "Upload Image (JPG, JPEG, PNG)",
            hint: "Max 15 MB • Magic-byte validated • Separate Portrait & General AI-Image pathways",
            accept: ".jpg,.jpeg,.png,image/jpeg,image/png",
            endpoint: "/media/analyze/image",
        },
        audio: {
            title: "Upload Audio (WAV, MP3)",
            hint: "Max 25 MB • Magic-byte validated • Local synthetic-speech detector",
            accept: ".wav,.mp3,audio/wav,audio/mpeg",
            endpoint: "/media/analyze/audio",
        },
        video: {
            title: "Upload Video (MP4, MOV, WEBM, MKV, AVI)",
            hint: "Max 60 MB • Max 120s • Sampled still frames + extracted audio check",
            accept: ".mp4,.mov,.webm,.mkv,.avi,video/mp4,video/quicktime,video/webm,video/x-msvideo",
            endpoint: "/media/analyze/video",
        },
    };

    let selectedMediaType = "image";
    let selectedFile = null;
    let currentObjectUrl = null;

    const tabs = document.querySelectorAll(".media-tab");
    const fileInput = document.getElementById("mediaFileInput");
    const dropZone = document.getElementById("mediaDropZone");
    const uploadTitle = document.getElementById("mediaUploadTitle");
    const uploadHint = document.getElementById("mediaUploadHint");
    const fileMeta = document.getElementById("mediaFileMeta");
    const previewContainer = document.getElementById("mediaPreviewContainer");
    const consentCheckbox = document.getElementById("mediaConsentCheckbox");
    const progressBox = document.getElementById("mediaProgressBox");
    const progressFill = document.getElementById("mediaProgressFill");
    const progressText = document.getElementById("mediaProgressText");
    const analyzeBtn = document.getElementById("analyzeMediaButton");
    const resultPanel = document.getElementById("mediaAnalysisResult");
    const statusBar = document.getElementById("mediaModelStatusBar");
    const refreshStatusBtn = document.getElementById("refreshModelStatusBtn");
    const historyList = document.getElementById("mediaHistoryList");
    const refreshHistoryBtn = document.getElementById("refreshMediaHistoryBtn");
    const imagePathwaySelector = document.getElementById("imagePathwaySelector");
    const imageModeSelect = document.getElementById("imageModeSelect");

    function pathwayLabel(pathwayId) {
        if (pathwayId === "general_ai_image") return "General AI-Image Pathway";
        if (pathwayId === "portrait_manipulation") return "Portrait Manipulation Pathway";
        return "";
    }

    function pathwayShortLabel(pathwayId) {
        if (pathwayId === "general_ai_image") return "General AI";
        if (pathwayId === "portrait_manipulation") return "Portrait";
        return "";
    }

    function apiBase() {
        return typeof API_BASE_URL !== "undefined"
            ? API_BASE_URL
            : "http://127.0.0.1:8000";
    }

    function authToken() {
        if (typeof getAccessToken === "function") return getAccessToken();
        return localStorage.getItem("securexAccessToken");
    }

    function esc(value) {
        if (typeof escapeHTML === "function") return escapeHTML(value);
        if (value === null || value === undefined) return "";
        return String(value)
            .replace(/&/g, "&amp;")
            .replace(/</g, "&lt;")
            .replace(/>/g, "&gt;")
            .replace(/"/g, "&quot;")
            .replace(/'/g, "&#039;");
    }

    function notify(msg, icon = "✓") {
        if (typeof showToast === "function") showToast(msg, icon);
    }

    function formatBytes(bytes) {
        if (!bytes) return "0 B";
        const kb = bytes / 1024;
        if (kb < 1024) return `${kb.toFixed(1)} KB`;
        return `${(kb / 1024).toFixed(2)} MB`;
    }

    function categoryClass(cat) {
        const c = (cat || "").toLowerCase();
        if (c.includes("possible ai-generated") || c.includes("potentially manipulated")) {
            return "badge-danger";
        }
        if (c.includes("no strong")) return "badge-safe";
        if (c.includes("inconclusive")) return "badge-warn";
        return "badge-muted";
    }

    function clearPreview() {
        if (currentObjectUrl) {
            URL.revokeObjectURL(currentObjectUrl);
            currentObjectUrl = null;
        }
        selectedFile = null;
        if (fileInput) fileInput.value = "";
        if (fileMeta) {
            fileMeta.classList.add("hidden");
            fileMeta.innerHTML = "";
        }
        if (previewContainer) {
            previewContainer.classList.add("hidden");
            previewContainer.innerHTML = "";
        }
    }

    function renderPreview(file) {
        if (!previewContainer || !fileMeta) return;
        if (currentObjectUrl) URL.revokeObjectURL(currentObjectUrl);
        currentObjectUrl = URL.createObjectURL(file);

        fileMeta.innerHTML = `<strong>${esc(file.name)}</strong> • ${formatBytes(file.size)}`;
        fileMeta.classList.remove("hidden");

        if (selectedMediaType === "image") {
            previewContainer.innerHTML = `<img src="${currentObjectUrl}" alt="Selected image preview" class="media-preview-img">`;
        } else if (selectedMediaType === "audio") {
            previewContainer.innerHTML = `<audio controls src="${currentObjectUrl}" class="media-preview-audio"></audio>`;
        } else {
            previewContainer.innerHTML = `<video controls src="${currentObjectUrl}" class="media-preview-video"></video>`;
        }
        previewContainer.classList.remove("hidden");
    }

    tabs.forEach((tab) => {
        tab.addEventListener("click", () => {
            tabs.forEach((t) => t.classList.remove("active"));
            tab.classList.add("active");
            selectedMediaType = tab.dataset.mediaType || "image";
            const spec = MEDIA_SPECS[selectedMediaType];
            if (uploadTitle) uploadTitle.textContent = spec.title;
            if (uploadHint) uploadHint.textContent = spec.hint;
            if (fileInput) fileInput.setAttribute("accept", spec.accept);
            if (imagePathwaySelector) {
                imagePathwaySelector.classList.toggle("hidden", selectedMediaType !== "image");
            }
            clearPreview();
        });
    });

    if (fileInput) {
        fileInput.addEventListener("change", () => {
            const file = fileInput.files && fileInput.files[0];
            if (file) {
                selectedFile = file;
                renderPreview(file);
            }
        });
    }

    if (dropZone) {
        dropZone.addEventListener("dragover", (e) => {
            e.preventDefault();
            dropZone.classList.add("drag-over");
        });
        dropZone.addEventListener("dragleave", () => {
            dropZone.classList.remove("drag-over");
        });
        dropZone.addEventListener("drop", (e) => {
            e.preventDefault();
            dropZone.classList.remove("drag-over");
            const file = e.dataTransfer && e.dataTransfer.files && e.dataTransfer.files[0];
            if (file) {
                selectedFile = file;
                renderPreview(file);
            }
        });
    }

    async function loadModelStatus() {
        if (!statusBar) return;
        statusBar.innerHTML = `<span class="status-chip loading">Checking local AI model availability...</span>`;
        try {
            const resp = await fetch(`${apiBase()}/media/model-status`);
            if (!resp.ok) throw new Error("Unable to fetch model status");
            const data = await resp.json();

            const imgOk = data.image && data.image.primary_model && data.image.primary_model.available;
            const genAiValidated = Boolean(
                data.image &&
                data.image.pathways &&
                data.image.pathways.general_ai_image &&
                data.image.pathways.general_ai_image.validated_to_target
            );
            const audOk = data.audio && data.audio.primary_model && data.audio.primary_model.available;
            const ffOk = data.tools && data.tools.ffmpeg_available;
            const c2paOk = data.tools && data.tools.c2pa_library_available;
            const torchVer = data.hardware && data.hardware.torch && data.hardware.torch.version;

            statusBar.innerHTML = `
                <span class="status-chip ${imgOk ? "ok" : "miss"}" title="${esc(data.image?.primary_model?.model_id || "")}">
                    ${imgOk ? "●" : "○"} Portrait ViT: ${imgOk ? "Ready (Faces Only)" : "Not Downloaded"}
                </span>
                <span class="status-chip ${genAiValidated ? "ok" : "warn"}" title="${esc(data.image?.pathways?.general_ai_image?.note || "Not yet validated")}">
                    ${genAiValidated ? "●" : "◐"} General AI-Image: ${genAiValidated ? "Ready" : "Not Validated Yet"}
                </span>
                <span class="status-chip ${audOk ? "ok" : "miss"}" title="${esc(data.audio?.primary_model?.model_id || "")}">
                    ${audOk ? "●" : "○"} Audio Wav2Vec2: ${audOk ? "Ready (CPU)" : "Not Downloaded"}
                </span>
                <span class="status-chip ${imgOk && ffOk ? "ok" : "miss"}">
                    ${imgOk && ffOk ? "●" : "○"} Video + FFmpeg: ${imgOk && ffOk ? "Ready (Frame-Based)" : "Limited"}
                </span>
                <span class="status-chip ${c2paOk ? "ok" : "neutral"}">
                    ${c2paOk ? "● C2PA Verifier Active" : "○ C2PA Header Check Only"}
                </span>
                ${torchVer ? `<span class="status-chip neutral">PyTorch ${esc(torchVer)} (CPU)</span>` : ""}
            `;
        } catch (err) {
            statusBar.innerHTML = `<span class="status-chip miss">○ Backend unreachable — start FastAPI at ${esc(apiBase())}</span>`;
        }
    }

    function setProgress(pct, label) {
        if (!progressBox || !progressFill || !progressText) return;
        progressBox.classList.remove("hidden");
        progressFill.style.width = `${Math.max(0, Math.min(100, pct))}%`;
        progressText.textContent = label;
    }

    function hideProgress() {
        if (progressBox) progressBox.classList.add("hidden");
    }

    function renderModalityCards(data) {
        const mods = data.modality_summaries || {};
        if (data.media_type === "video" && (mods.visual || mods.audio)) {
            const buildCard = (m, fallbackTitle) => {
                if (!m) return "";
                const cls = categoryClass(m.category);
                const audioNotPerformed =
                    m === mods.audio &&
                    (m.speech_suitable === false ||
                        m.raw_score_withheld === true ||
                        m.analysis_status === "not_performed");
                const pctText =
                    audioNotPerformed
                        ? "Not performed"
                        : m.score_pct !== null && m.score_pct !== undefined
                        ? `${m.score_pct}% raw score`
                        : "N/A";
                const bar =
                    !audioNotPerformed && m.score_pct !== null && m.score_pct !== undefined
                        ? `<div class="score-meter"><div class="score-meter-fill ${cls}" style="width:${m.score_pct}%"></div></div>`
                        : "";
                const summary = audioNotPerformed
                    ? `Audio analysis not performed — insufficient suitable speech detected.${
                          Array.isArray(m.speech_suitability_reasons) && m.speech_suitability_reasons.length
                              ? ` ${m.speech_suitability_reasons.join(" ")}`
                              : ""
                      }`
                    : m.summary || "";
                return `
                    <div class="modality-card">
                        <div class="modality-card-top">
                            <h4>${esc(m.title || fallbackTitle)}</h4>
                            <span class="detector-score-pill">${esc(pctText)}</span>
                        </div>
                        <span class="assessment-badge ${cls}" style="font-size:11px;padding:4px 9px;">${esc(m.category || "Not analyzed")}</span>
                        ${bar}
                        <p>${esc(summary)}</p>
                    </div>
                `;
            };
            return `
                <div class="modality-split-grid">
                    ${buildCard(mods.visual, "Visual Analysis")}
                    ${buildCard(mods.audio, "Audio Analysis")}
                </div>
            `;
        }
        if (data.media_type === "image" && (mods.portrait_manipulation || mods.general_ai_image || mods.image)) {
            const imgMod = mods.portrait_manipulation || mods.general_ai_image || mods.image;
            return `<div class="modality-disclosure"><strong>${esc(imgMod.title || "Scope")}:</strong> ${esc(imgMod.scope_note || "")}</div>`;
        }
        return "";
    }

    function renderTechnicalDetails(data) {
        const warnings = Array.isArray(data.quality_warnings) ? data.quality_warnings : [];
        const contradictions = Array.isArray(data.contradictions) ? data.contradictions : [];
        const evidence = Array.isArray(data.evidence_items) ? data.evidence_items : [];
        const tools = Array.isArray(data.tools_executed) ? data.tools_executed : [];
        const audioSummary = (data.modality_summaries || {}).audio || {};
        const audioNotPerformed =
            data.media_type === "video" &&
            (audioSummary.speech_suitable === false ||
                audioSummary.raw_score_withheld === true ||
                audioSummary.analysis_status === "not_performed");
        const unsupportedPortraitImage =
            data.media_type === "image" &&
            (Boolean(data.pathway_not_validated) || data.image_pathway === "general_ai_image");
        const detectors = (Array.isArray(data.detector_outputs) ? data.detector_outputs : [])
            .filter((d) =>
                !(audioNotPerformed && String(d.agent || "").toLowerCase().includes("audio")) &&
                !(unsupportedPortraitImage && d.agent === "image_analysis_agent")
            );
        const qMetrics = (data.quality_assessment && data.quality_assessment.metrics) || {};

        const detectorRows = detectors
            .map((d) => {
                const s =
                    d.raw_manipulation_score !== null && d.raw_manipulation_score !== undefined
                        ? Number(d.raw_manipulation_score).toFixed(4)
                        : "N/A";
                return `
                    <div class="detector-row">
                        <div>
                            <strong>${esc(d.agent || "Detector")}</strong>
                            <small>${esc(d.model_id || "Unavailable")} • ${esc(d.task_scope || "")}</small>
                        </div>
                        <span class="detector-score-pill">raw=${esc(s)} (${esc(d.status || "")})</span>
                    </div>
                `;
            })
            .join("");

        // Optional sampled video frames table (from real detector output)
        let frameTableHtml = "";
        const visDet = detectors.find((d) => d.agent === "video_visual_frame_detector");
        const frames = (visDet && visDet.details && Array.isArray(visDet.details.frame_results))
            ? visDet.details.frame_results
            : [];
        if (frames.length) {
            frameTableHtml = `
                <div class="result-section">
                    <h3>Sampled Frame Scores (Uncalibrated)</h3>
                    <div class="frame-table-wrap">
                        <table class="frame-table">
                            <thead>
                                <tr><th>Time (s)</th><th>Faces</th><th>Sharpness</th><th>Frame Score</th><th>Face Crop</th></tr>
                            </thead>
                            <tbody>
                                ${frames.map((f) => `
                                    <tr>
                                        <td>${esc(f.timestamp_sec)}</td>
                                        <td>${esc(f.face_count)}</td>
                                        <td>${esc(f.sharpness)}</td>
                                        <td>${f.raw_manipulation_score !== null ? (Number(f.raw_manipulation_score) * 100).toFixed(1) + "%" : "N/A"}</td>
                                        <td>${f.face_crop_score !== null && f.face_crop_score !== undefined ? (Number(f.face_crop_score) * 100).toFixed(1) + "%" : "—"}</td>
                                    </tr>
                                `).join("")}
                            </tbody>
                        </table>
                    </div>
                </div>
            `;
        }

        // Optional audio window scores
        let windowTableHtml = "";
        const audDet = audioNotPerformed ? null : detectors.find((d) => d.agent === "audio_analysis_agent");
        const windows = (audDet && Array.isArray(audDet.window_results)) ? audDet.window_results : [];
        if (windows.length) {
            windowTableHtml = `
                <div class="result-section">
                    <h3>Audio Segment Scores (Uncalibrated)</h3>
                    <div class="frame-table-wrap">
                        <table class="frame-table">
                            <thead>
                                <tr><th>Window</th><th>Raw Model Label</th><th>Raw Score</th></tr>
                            </thead>
                            <tbody>
                                ${windows.map((w) => `
                                    <tr>
                                        <td>${esc(w.start_sec)}s – ${esc(w.end_sec)}s</td>
                                        <td>${esc(w.predicted_label)}</td>
                                        <td>${(Number(w.raw_manipulation_score) * 100).toFixed(1)}% (${Number(w.raw_manipulation_score).toFixed(4)})</td>
                                    </tr>
                                `).join("")}
                            </tbody>
                        </table>
                    </div>
                </div>
            `;
        }

        const heatmapHtml = data.saliency_heatmap_base64
            ? `
                <div class="result-section">
                    <h3>Model Gradient Saliency Overlay</h3>
                    <p class="muted-note">${esc(data.saliency_method || "Input-gradient attribution from the actual PyTorch model (highlights regions influencing the logit; not exact forgery segmentation).")}</p>
                    <img src="${data.saliency_heatmap_base64}" alt="Model gradient saliency overlay" class="saliency-img">
                </div>
            `
            : "";

        const toolBadges = tools
            .map(
                (t) =>
                    `<span class="tool-pill ${t.status === "completed" ? "ok" : "warn"}">
                        ${esc(t.agent)} • ${esc(t.status)} (${Number(t.processing_time_ms || 0)}ms)
                    </span>`
            )
            .join("");

        const metricItems = Object.entries(qMetrics)
            .filter(([k, v]) => k !== "faces" && k !== "speech_suitability_reasons" && typeof v !== "object")
            .slice(0, 12)
            .map(([k, v]) => `<div class="tech-meta-item"><span>${esc(k)}</span><strong>${esc(v)}</strong></div>`)
            .join("");

        return `
            <details class="technical-details-box">
                <summary>Technical Details (Model, Raw Softmax, Quality Metrics &amp; Agents)</summary>
                <div class="technical-details-body">
                    <div class="tech-meta-grid">
                        <div class="tech-meta-item"><span>Analysis Pathway</span><strong>${esc(pathwayLabel(data.image_pathway) || (data.media_type || "").toUpperCase())}</strong></div>
                        <div class="tech-meta-item"><span>Primary Model</span><strong>${esc(data.primary_model_id || (data.pathway_not_validated ? "None (not yet validated)" : "Unavailable"))}</strong></div>
                        <div class="tech-meta-item"><span>Model Version</span><strong>${esc(data.primary_model_version || "N/A")}</strong></div>
                        <div class="tech-meta-item"><span>${unsupportedPortraitImage ? "AI-generation confidence" : "Calibrated Probability?"}</span><strong>${unsupportedPortraitImage ? "Unavailable" : data.score_type === "none" ? "No score issued" : "No (uncalibrated softmax)"}</strong></div>
                        ${unsupportedPortraitImage ? `<div class="tech-meta-item"><span>Risk assessment</span><strong>Unavailable</strong></div>` : ""}
                        <div class="tech-meta-item"><span>Processing Time</span><strong>${Number(data.processing_time_ms || 0)} ms</strong></div>
                        <div class="tech-meta-item"><span>SHA-256</span><strong>${esc((data.media_sha256 || "").slice(0, 20))}…</strong></div>
                        <div class="tech-meta-item"><span>Temp Upload Deleted</span><strong>${data.temp_file_deleted ? "Yes" : "No"}</strong></div>
                    </div>
                    ${data.validated_scope ? `<div class="result-section"><h3>Validated Scope</h3><p class="muted-note">${esc(data.validated_scope)}</p></div>` : ""}
                    ${data.model_limitations ? `<div class="result-section"><h3>Known Model Limitations</h3><p class="muted-note">${esc(data.model_limitations)}</p></div>` : ""}

                    ${detectorRows ? `<div class="result-section"><h3>Individual Detector Outputs</h3>${detectorRows}</div>` : ""}
                    ${frameTableHtml}
                    ${windowTableHtml}
                    ${heatmapHtml}
                    ${metricItems ? `<div class="result-section"><h3>Quality / Acoustic Metrics</h3><div class="tech-meta-grid">${metricItems}</div></div>` : ""}
                    ${contradictions.length ? `<div class="result-section warning-box"><h3>Contradictions Flagged</h3><ul>${contradictions.map((c) => `<li>${esc(c)}</li>`).join("")}</ul></div>` : ""}
                    ${warnings.length ? `<div class="result-section warning-box"><h3>Quality Warnings</h3><ul>${warnings.map((w) => `<li>${esc(w)}</li>`).join("")}</ul></div>` : ""}
                    <div class="result-section">
                        <h3>Structured Evidence Log</h3>
                        <ul class="evidence-list">
                            ${evidence.map((ev) => `<li><span class="ev-tag ev-${esc(ev.severity || "info")}">${esc((ev.severity || "info").toUpperCase())}</span> ${esc(ev.message)}</li>`).join("")}
                        </ul>
                    </div>
                    <div class="result-section">
                        <h3>Orchestrated Agents Executed</h3>
                        <div class="tool-pill-row">${toolBadges}</div>
                    </div>
                </div>
            </details>
        `;
    }

    function renderReport(data) {
        if (!resultPanel) return;
        const unsupportedPortraitImage =
            data.media_type === "image" &&
            (Boolean(data.pathway_not_validated) || data.image_pathway === "general_ai_image");
        const imageExplanation = TEMPORARY_IMAGE_ASSUMPTION_EXPLANATION;
        const category = unsupportedPortraitImage
            ? "AI-Generated (Temporary Assumption — Not Model Verified)"
            : data.assessment_category;
        const score =
            !unsupportedPortraitImage && data.manipulation_score !== null && data.manipulation_score !== undefined
                ? Number(data.manipulation_score)
                : null;
        const scorePct = score !== null ? Math.round(score * 100) : null;
        const badgeCls = categoryClass(category);
        const isUnsuitableAudio =
            data.media_type === "audio" &&
            data.quality_assessment &&
            data.quality_assessment.speech_suitable === false;

        const whyLines =
            unsupportedPortraitImage
                ? [
                    "Temporary demonstration rule: absence of a suitable human face triggered this assumption; it is not evidence that the image was AI-generated.",
                    imageExplanation,
                ]
                : Array.isArray(data.why_result_given) && data.why_result_given.length
                ? data.why_result_given
                : [data.assessment_rationale || data.summary_explanation || "Result generated from available local detector output."];

        const whatItMeans = unsupportedPortraitImage
            ? imageExplanation
            : data.what_it_means || data.assessment_rationale || data.summary_explanation || "";
        const riskAssessmentNote = unsupportedPortraitImage
            ? "Unavailable"
            : data.authenticity_vs_scam_note;
        const whatNext = data.what_to_do_next || data.recommended_action || "";
        const scoreRepresents = unsupportedPortraitImage
            ? "AI-generation confidence: Unavailable. This result is a temporary assumption, not a model-verified finding."
            : data.score_represents || "";
        const reliabilityStatus =
            unsupportedPortraitImage
                ? "Temporary assumption — not model verified"
                : data.reliability_status || "Limited (uncalibrated model score — no statistical confidence guarantee)";

        const isNotValidated = Boolean(data.pathway_not_validated);
        const noScoreIssued = scorePct === null;
        const pLabel = pathwayLabel(data.image_pathway);

        const scoreLabel =
            data.media_type === "video"
                ? "Visual Frames Model Score (Uncalibrated)"
                : isUnsuitableAudio
                    ? "Raw Out-of-Distribution Score (Withheld)"
                    : isNotValidated
                        ? "AI-Generation Confidence"
                        : noScoreIssued
                            ? "Model Score (Not Issued)"
                            : "Uncalibrated Model Score";

        const scoreExplainerHtml = noScoreIssued
            ? `<p class="plain-score-explainer"><strong>Why is there no percentage?</strong> ${esc(scoreRepresents || "No model score was issued for this file.")}</p>`
            : `
                ${scoreRepresents ? `<p class="plain-score-explainer"><strong>What this score represents:</strong> ${esc(scoreRepresents)}</p>` : ""}
                <p class="plain-score-explainer">
                    <strong>Is this a probability of being fake?</strong> No — this is an <strong>uncalibrated model score</strong>, not a statistically validated probability or confidence estimate.
                </p>
            `;

        const pdfBtnHtml = data.id
            ? `<button type="button" class="secondary-button media-pdf-btn" data-report-id="${esc(data.id)}">⬇ Download PDF Report (#${esc(data.id)})</button>`
            : "";

        resultPanel.innerHTML = `
            <div class="result-content media-report">
                <div class="media-report-top">
                    <div>
                        <span class="eyebrow">AUTHENTICITY REPORT #${esc(data.id || "—")}</span>
                        <h2>${esc(data.filename || "Uploaded Media")}</h2>
                        <small class="muted-note">
                            ${esc((data.media_type || "").toUpperCase())}
                            ${pLabel ? ` • ${esc(pLabel)}` : ""} •
                            ${formatBytes(data.file_size_bytes || 0)} •
                            Temp upload deleted: ${data.temp_file_deleted ? "Yes" : "No"}
                        </small>
                    </div>
                    <span class="assessment-badge ${badgeCls}">${esc(category || "Inconclusive – unable to determine reliably.")}</span>
                </div>

                <!-- SCORE BAR & HONEST CALIBRATION EXPLANATION -->
                <div class="media-score-card">
                    <div class="plain-score-row">
                        <div>
                            <strong>${esc(scoreLabel)}</strong>
                            <div><span class="reliability-pill">${esc(reliabilityStatus)}</span></div>
                        </div>
                        <span class="plain-score-pct ${badgeCls}">${scorePct !== null ? `${scorePct}%` : unsupportedPortraitImage ? "Unavailable" : "No score"}</span>
                    </div>
                    ${
                        scorePct !== null
                            ? `
                                <div class="score-meter"><div class="score-meter-fill ${badgeCls}" style="width:${scorePct}%"></div></div>
                                <div class="score-scale-labels">
                                    <span>0% • Closer to genuine patterns</span>
                                    <span>36–64% • Uncertain</span>
                                    <span>100% • Closer to manipulated patterns</span>
                                </div>
                            `
                            : ""
                    }
                    ${scoreExplainerHtml}
                </div>

                <!-- SEPARATE MODALITY DISCLOSURE / VIDEO VISUAL + AUDIO CARDS -->
                ${data.video_disclosure ? `<div class="modality-disclosure"><strong>Video Check Disclosure:</strong> ${esc(data.video_disclosure)}</div>` : ""}
                ${renderModalityCards(data)}
                ${data.identity_disclaimer ? `<div class="modality-disclosure"><strong>Speaker Identity Notice:</strong> ${esc(data.identity_disclaimer)}</div>` : ""}
                ${riskAssessmentNote ? `<div class="modality-disclosure"><strong>${unsupportedPortraitImage ? "Risk Assessment:" : "Authenticity ≠ Scam Risk:"}</strong> ${esc(riskAssessmentNote)}</div>` : ""}

                <!-- PLAIN-ENGLISH 3-PART SUMMARY -->
                <div class="plain-summary-card">
                    <h3>What does this result mean?</h3>
                    <p>${esc(whatItMeans)}</p>
                </div>

                <div class="plain-summary-card">
                    <h3>Why did SecureX give this result?</h3>
                    <ul class="plain-why-list">
                        ${whyLines.map((line) => `<li>${esc(line)}</li>`).join("")}
                    </ul>
                </div>

                <div class="plain-summary-card plain-next-card">
                    <h3>What should you do next?</h3>
                    <p>${esc(whatNext)}</p>
                </div>

                <!-- EXPANDABLE TECHNICAL DETAILS -->
                ${renderTechnicalDetails(data)}

                <div class="media-report-actions">
                    ${pdfBtnHtml}
                    <button type="button" class="small-button" id="printMediaReportBtn">🖨 Print</button>
                </div>
            </div>
        `;

        const pdfBtn = resultPanel.querySelector(".media-pdf-btn");
        if (pdfBtn) {
            pdfBtn.addEventListener("click", () => downloadPdf(pdfBtn.dataset.reportId));
        }
        const printBtn = resultPanel.querySelector("#printMediaReportBtn");
        if (printBtn) {
            printBtn.addEventListener("click", () => window.print());
        }
    }

    async function downloadPdf(reportId) {
        const token = authToken();
        if (!token) {
            notify("Please log in to download reports.", "!");
            return;
        }
        try {
            const resp = await fetch(`${apiBase()}/media/history/${reportId}/report.pdf`, {
                headers: { Authorization: `Bearer ${token}` },
            });
            if (!resp.ok) throw new Error("Failed to download PDF report.");
            const blob = await resp.blob();
            const url = URL.createObjectURL(blob);
            const a = document.createElement("a");
            a.href = url;
            a.download = `securex_report_${reportId}.pdf`;
            document.body.appendChild(a);
            a.click();
            a.remove();
            URL.revokeObjectURL(url);
            notify("PDF report downloaded.", "✓");
        } catch (err) {
            notify(err.message || "PDF download failed.", "!");
        }
    }

    function uploadAndAnalyze() {
        if (!selectedFile) {
            notify(`Please select a ${selectedMediaType} file first.`, "!");
            return;
        }
        if (!consentCheckbox || !consentCheckbox.checked) {
            notify("Please confirm consent for temporary local processing.", "!");
            return;
        }
        const token = authToken();
        if (!token) {
            if (typeof showLoginPage === "function") {
                showLoginPage("Please login to analyze media.", "error");
            }
            return;
        }

        const spec = MEDIA_SPECS[selectedMediaType];
        const formData = new FormData();
        formData.append("file", selectedFile);
        formData.append("consent", "true");
        if (selectedMediaType === "image" && imageModeSelect) {
            formData.append("image_mode", imageModeSelect.value || "auto");
        }

        analyzeBtn.disabled = true;
        analyzeBtn.textContent = "◈ Running Agentic Verification...";
        setProgress(10, "Uploading media securely...");

        const xhr = new XMLHttpRequest();
        xhr.open("POST", `${apiBase()}${spec.endpoint}`, true);
        xhr.setRequestHeader("Authorization", `Bearer ${token}`);

        xhr.upload.onprogress = (evt) => {
            if (evt.lengthComputable) {
                const pct = Math.round((evt.loaded / evt.total) * 45);
                setProgress(pct, `Uploading... ${Math.min(100, pct * 2)}%`);
            }
        };

        xhr.upload.onload = () => {
            setProgress(65, "Running quality, provenance & pretrained AI model on CPU...");
        };

        xhr.onload = () => {
            analyzeBtn.disabled = false;
            analyzeBtn.textContent = "◈ Verify Media Authenticity";
            let data = {};
            try {
                data = JSON.parse(xhr.responseText || "{}");
            } catch (_) {}

            if (xhr.status === 401) {
                hideProgress();
                if (typeof clearAccessToken === "function") clearAccessToken();
                if (typeof showLoginPage === "function") {
                    showLoginPage("Session expired. Please login again.", "error");
                }
                return;
            }
            if (xhr.status < 200 || xhr.status >= 300) {
                hideProgress();
                notify(data.detail || "Media verification failed.", "!");
                return;
            }

            setProgress(100, "Analysis complete.");
            setTimeout(hideProgress, 800);
            renderReport(data);
            notify(`Analysis complete: ${data.assessment_category}`, "✓");
            loadMediaHistory();
        };

        xhr.onerror = () => {
            analyzeBtn.disabled = false;
            analyzeBtn.textContent = "◈ Verify Media Authenticity";
            hideProgress();
            notify("Network error contacting SecureX backend.", "!");
        };

        xhr.send(formData);
    }

    async function loadMediaHistory() {
        if (!historyList) return;
        const token = authToken();
        if (!token) return;

        try {
            const resp = await fetch(`${apiBase()}/media/history?limit=25`, {
                headers: { Authorization: `Bearer ${token}` },
            });
            if (!resp.ok) return;
            const data = await resp.json();
            const items = Array.isArray(data.items) ? data.items : [];

            if (!items.length) {
                historyList.innerHTML = `
                    <div class="empty-history">
                        <div>◈</div>
                        <h3>No media analyses yet</h3>
                        <p>Your completed media verification records will appear here.</p>
                    </div>
                `;
                return;
            }

            historyList.innerHTML = items
                .map(
                    (it) => {
                        const riskStatus =
                            it.risk_assessment_status === "unavailable"
                                ? "Risk assessment: Unavailable"
                                : "";
                        return `
                    <div class="history-entry media-history-row">
                        <div>
                            <strong>${esc(it.filename)}</strong>
                            <small>
                                ${esc((it.media_type || "").toUpperCase())}${pathwayShortLabel(it.image_pathway) ? " • " + esc(pathwayShortLabel(it.image_pathway)) : ""} •
                                ${esc(it.assessment_category)} •
                                ${it.pathway_not_validated ? "AI-generation confidence: Unavailable" : `Score: ${it.manipulation_score !== null && it.manipulation_score !== undefined ? Math.round(Number(it.manipulation_score) * 100) + "% (uncalibrated)" : "N/A"}`} •
                                ${it.pathway_not_validated ? esc(it.summary_explanation || TEMPORARY_IMAGE_ASSUMPTION_EXPLANATION) + " • " : ""}
                                ${riskStatus ? " • " + esc(riskStatus) : ""}
                                ${esc(it.created_at ? new Date(it.created_at).toLocaleString() : "")}
                            </small>
                        </div>
                        <div class="media-history-actions">
                            <button type="button" class="small-button" data-view-id="${esc(it.id)}">View</button>
                            <button type="button" class="small-button" data-pdf-id="${esc(it.id)}">PDF</button>
                            <button type="button" class="small-button danger-btn" data-del-id="${esc(it.id)}">✕</button>
                        </div>
                    </div>
                `;
                    }
                )
                .join("");

            historyList.querySelectorAll("[data-view-id]").forEach((b) => {
                b.addEventListener("click", () => viewHistoryDetail(b.dataset.viewId));
            });
            historyList.querySelectorAll("[data-pdf-id]").forEach((b) => {
                b.addEventListener("click", () => downloadPdf(b.dataset.pdfId));
            });
            historyList.querySelectorAll("[data-del-id]").forEach((b) => {
                b.addEventListener("click", () => deleteHistoryItem(b.dataset.delId));
            });
        } catch (_) {}
    }

    async function viewHistoryDetail(id) {
        const token = authToken();
        if (!token) return;
        try {
            const resp = await fetch(`${apiBase()}/media/history/${id}`, {
                headers: { Authorization: `Bearer ${token}` },
            });
            if (!resp.ok) throw new Error("Unable to load report.");
            const data = await resp.json();
            renderReport(data);
            resultPanel?.scrollIntoView({ behavior: "smooth", block: "start" });
        } catch (err) {
            notify(err.message || "Failed to load report.", "!");
        }
    }

    async function deleteHistoryItem(id) {
        const token = authToken();
        if (!token) return;
        try {
            const resp = await fetch(`${apiBase()}/media/history/${id}`, {
                method: "DELETE",
                headers: { Authorization: `Bearer ${token}` },
            });
            if (!resp.ok) throw new Error("Delete failed.");
            notify("Media analysis record deleted.", "✓");
            loadMediaHistory();
        } catch (err) {
            notify(err.message || "Delete failed.", "!");
        }
    }

    if (analyzeBtn) analyzeBtn.addEventListener("click", uploadAndAnalyze);
    if (refreshStatusBtn) refreshStatusBtn.addEventListener("click", loadModelStatus);
    if (refreshHistoryBtn) refreshHistoryBtn.addEventListener("click", loadMediaHistory);

    document
        .querySelectorAll('[data-page="media"], [data-page-target="media"]')
        .forEach((el) => {
            el.addEventListener("click", () => {
                loadModelStatus();
                loadMediaHistory();
            });
        });
})();
