(() => {
  const state = {
    mode: "upload",
    selectedFile: null,
    samples: [],
    sampleJd: "",
    lastReport: null,
    activePriority: "all",
  };

  const els = {
    tabUpload: document.getElementById("tabUpload"),
    tabPaste: document.getElementById("tabPaste"),
    uploadPane: document.getElementById("uploadPane"),
    pastePane: document.getElementById("pastePane"),
    dropZone: document.getElementById("dropZone"),
    fileInput: document.getElementById("fileInput"),
    selectedFileChip: document.getElementById("selectedFileChip"),
    selectedFileName: document.getElementById("selectedFileName"),
    selectedFileSize: document.getElementById("selectedFileSize"),
    clearFileBtn: document.getElementById("clearFileBtn"),
    resumeTextInput: document.getElementById("resumeTextInput"),
    loadStrongSampleBtn: document.getElementById("loadStrongSampleBtn"),
    loadWeakSampleBtn: document.getElementById("loadWeakSampleBtn"),
    roleSelect: document.getElementById("roleSelect"),
    jdInput: document.getElementById("jdInput"),
    fillSampleJdBtn: document.getElementById("fillSampleJdBtn"),
    analyzeBtn: document.getElementById("analyzeBtn"),
    analyzeBtnText: document.getElementById("analyzeBtnText"),
    errorBox: document.getElementById("errorBox"),
    exportJsonBtn: document.getElementById("exportJsonBtn"),
    emptyState: document.getElementById("emptyState"),
    resultsContent: document.getElementById("resultsContent"),
    gaugeProgress: document.getElementById("gaugeProgress"),
    overallScoreValue: document.getElementById("overallScoreValue"),
    gradeBadge: document.getElementById("gradeBadge"),
    readinessText: document.getElementById("readinessText"),
    heroSubtext: document.getElementById("heroSubtext"),
    metaChips: document.getElementById("metaChips"),
    parserWarningBox: document.getElementById("parserWarningBox"),
    categoriesList: document.getElementById("categoriesList"),
    skillsProfileGrid: document.getElementById("skillsProfileGrid"),
    estimatedLevelBadge: document.getElementById("estimatedLevelBadge"),
    jobsHeadline: document.getElementById("jobsHeadline"),
    skillJobLinksBar: document.getElementById("skillJobLinksBar"),
    jobOpportunitiesList: document.getElementById("jobOpportunitiesList"),
    priorityFilters: document.getElementById("priorityFilters"),
    improvementsList: document.getElementById("improvementsList"),
    strengthsBlock: document.getElementById("strengthsBlock"),
    strengthsList: document.getElementById("strengthsList"),
    diagKeywords: document.getElementById("diag-keywords"),
    diagSections: document.getElementById("diag-sections"),
    diagExtracted: document.getElementById("diag-extracted"),
  };

  function escapeHtml(str) {
    return String(str)
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;");
  }

  function formatBytes(bytes) {
    if (!bytes) return "0 B";
    if (bytes < 1024) return `${bytes} B`;
    if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(1)} KB`;
    return `${(bytes / (1024 * 1024)).toFixed(2)} MB`;
  }

  function scoreColor(pct) {
    if (pct >= 75) return "#16a34a";
    if (pct >= 55) return "#d97706";
    return "#dc2626";
  }

  function setMode(mode) {
    state.mode = mode;
    const isUpload = mode === "upload";
    els.tabUpload.classList.toggle("active", isUpload);
    els.tabPaste.classList.toggle("active", !isUpload);
    els.uploadPane.classList.toggle("hidden", !isUpload);
    els.pastePane.classList.toggle("hidden", isUpload);
  }

  function setSelectedFile(file) {
    state.selectedFile = file;
    if (file) {
      els.selectedFileName.textContent = file.name;
      els.selectedFileSize.textContent = `(${formatBytes(file.size)})`;
      els.selectedFileChip.classList.remove("hidden");
    } else {
      els.fileInput.value = "";
      els.selectedFileChip.classList.add("hidden");
    }
  }

  function showError(msg) {
    if (!msg) {
      els.errorBox.classList.add("hidden");
      els.errorBox.textContent = "";
      return;
    }
    els.errorBox.textContent = msg;
    els.errorBox.classList.remove("hidden");
  }

  async function initMetadata() {
    try {
      const [rolesRes, samplesRes] = await Promise.all([
        fetch("/api/roles"),
        fetch("/api/samples"),
      ]);
      if (rolesRes.ok) {
        const data = await rolesRes.json();
        els.roleSelect.innerHTML = data.roles
          .map((r) => `<option value="${escapeHtml(r.key)}">${escapeHtml(r.label)}</option>`)
          .join("");
      }
      if (samplesRes.ok) {
        const data = await samplesRes.json();
        state.samples = data.samples || [];
        state.sampleJd = data.sample_job_description || "";
      }
    } catch (err) {
      console.error("Failed to load metadata", err);
    }
  }

  function loadSample(sampleId) {
    const sample = state.samples.find((s) => s.id === sampleId);
    if (!sample) return;
    setMode("paste");
    setSelectedFile(null);
    els.resumeTextInput.value = sample.content;
    if (sample.target_role) {
      els.roleSelect.value = sample.target_role;
    }
    showError("");
    analyze();
  }

  async function analyze() {
    showError("");
    const targetRole = els.roleSelect.value || "general";
    const jobDescription = els.jdInput.value || "";

    const formData = new FormData();
    formData.append("target_role", targetRole);
    formData.append("job_description", jobDescription);

    if (state.mode === "upload" && state.selectedFile) {
      formData.append("resume", state.selectedFile);
    } else if (state.mode === "paste" && els.resumeTextInput.value.trim()) {
      formData.append("resume_text", els.resumeTextInput.value.trim());
    } else if (state.selectedFile) {
      formData.append("resume", state.selectedFile);
    } else if (els.resumeTextInput.value.trim()) {
      formData.append("resume_text", els.resumeTextInput.value.trim());
    } else {
      showError("Please upload a resume file (PDF, DOCX, TXT) or paste your resume text.");
      return;
    }

    els.analyzeBtn.disabled = true;
    els.analyzeBtnText.textContent = "Analyzing...";

    try {
      const res = await fetch("/api/analyze", {
        method: "POST",
        body: formData,
      });
      const payload = await res.json();
      if (!res.ok) {
        showError(payload.error || "Failed to analyze resume.");
        return;
      }
      state.lastReport = payload;
      state.activePriority = "all";
      renderReport(payload);
    } catch (err) {
      showError("Network error while contacting the ATS analyzer server.");
    } finally {
      els.analyzeBtn.disabled = false;
      els.analyzeBtnText.textContent = "Analyze ATS Score";
    }
  }

  function renderReport(report) {
    els.emptyState.classList.add("hidden");
    els.resultsContent.classList.remove("hidden");
    els.exportJsonBtn.classList.remove("hidden");

    const score = report.overall_score;
    const color = scoreColor(score);
    const circumference = 2 * Math.PI * 58;
    const offset = circumference - (score / 100) * circumference;

    els.gaugeProgress.style.stroke = color;
    els.gaugeProgress.style.strokeDashoffset = offset.toFixed(2);
    els.overallScoreValue.textContent = score;
    els.overallScoreValue.style.color = color;
    els.gradeBadge.textContent = report.grade;
    els.gradeBadge.style.background = color;
    els.readinessText.textContent = report.readiness;

    const matchBasis = report.has_job_description
      ? "Scored against your pasted Job Description"
      : `Scored against ${report.target_role_label} benchmark (paste a JD for job-specific matching)`;
    els.heroSubtext.textContent = matchBasis;

    const stats = report.stats;
    els.metaChips.innerHTML = [
      `File: ${escapeHtml(stats.filename)}`,
      `${stats.word_count} words`,
      `~${stats.page_count_estimate} page(s)`,
      `${stats.date_ranges_found} date range(s)`,
      `Parser: ${escapeHtml(stats.extraction_method)}`,
    ]
      .map((item) => `<span class="meta-chip">${item}</span>`)
      .join("");

    if (stats.parser_warnings && stats.parser_warnings.length > 0) {
      els.parserWarningBox.innerHTML = `<strong>Parser Warning:</strong> ${escapeHtml(
        stats.parser_warnings.join(" ")
      )}`;
      els.parserWarningBox.classList.remove("hidden");
    } else {
      els.parserWarningBox.classList.add("hidden");
    }

    // Categories
    els.categoriesList.innerHTML = report.categories
      .map((cat) => {
        const cColor = scoreColor(cat.percentage);
        return `
          <div class="category-row">
            <div class="category-top">
              <strong>${escapeHtml(cat.label)}</strong>
              <span style="color:${cColor}">${cat.score} / ${cat.max_score} (${cat.percentage}%)</span>
            </div>
            <div class="progress-bar">
              <div class="progress-fill" style="width:${cat.percentage}%; background:${cColor};"></div>
            </div>
            <p class="category-summary">${escapeHtml(cat.summary)}</p>
          </div>
        `;
      })
      .join("");

    // Priority filter buttons reset
    document.querySelectorAll("#priorityFilters .pill").forEach((pill) => {
      pill.classList.toggle("active", pill.dataset.priority === "all");
    });
    renderSkillsProfile(report.skills_profile);
    renderJobOpportunities(report.job_opportunities);
    renderImprovements();

    // Strengths
    if (report.strengths && report.strengths.length > 0) {
      els.strengthsBlock.classList.remove("hidden");
      els.strengthsList.innerHTML = report.strengths
        .map((s) => `<li>${escapeHtml(s)}</li>`)
        .join("");
    } else {
      els.strengthsBlock.classList.add("hidden");
    }

    renderDiagnostics(report);
  }

  function renderSkillsProfile(profile) {
    if (!profile) {
      els.skillsProfileGrid.innerHTML = "";
      return;
    }
    const tech = profile.technical;
    const comm = profile.communication;
    const techColor = scoreColor(tech.score);
    const commColor = scoreColor(comm.score);

    const techCatEntries = Object.entries(tech.categories || {});
    const techCategoriesHtml = techCatEntries.length
      ? techCatEntries
          .map(
            ([cat, items]) => `
              <div class="skill-cat-group">
                <div class="skill-cat-title">${escapeHtml(cat)}</div>
                <div class="evidence-chips">
                  ${items.map((item) => `<span class="chip chip-neutral">${escapeHtml(item)}</span>`).join("")}
                </div>
              </div>
            `
          )
          .join("")
      : `<p class="muted" style="margin:8px 0 0;">No standard technical stack keywords detected yet.</p>`;

    const techUnprovenHtml =
      tech.skills_only_unproven && tech.skills_only_unproven.length
        ? `<div class="skill-cat-group">
             <div class="skill-cat-title">Listed in Skills but not shown in Experience</div>
             <div class="evidence-chips">${tech.skills_only_unproven
               .map((s) => `<span class="chip chip-miss">${escapeHtml(s)}</span>`)
               .join("")}</div>
           </div>`
        : "";

    const techRecsHtml =
      tech.recommendations && tech.recommendations.length
        ? `<ul class="compact-list">${tech.recommendations
            .map((r) => `<li>${escapeHtml(r)}</li>`)
            .join("")}</ul>`
        : "";

    const commSignals = comm.signals || {};
    const collabChips = (commSignals.collaboration_terms || [])
      .map((t) => `<span class="chip chip-match">${escapeHtml(t)}</span>`)
      .join("");
    const commNotes = [...(comm.strengths || []), ...(comm.recommendations || [])];

    els.skillsProfileGrid.innerHTML = `
      <article class="skill-card">
        <div class="skill-card-head">
          <h4>Technical Skills</h4>
          <span class="level-pill" style="background:${techColor}">${tech.score}/100 &middot; ${escapeHtml(tech.level)}</span>
        </div>
        <div class="progress-bar">
          <div class="progress-fill" style="width:${tech.score}%; background:${techColor};"></div>
        </div>
        <p class="category-summary">${escapeHtml(tech.summary)}</p>
        ${techCategoriesHtml}
        ${techUnprovenHtml}
        ${techRecsHtml}
      </article>

      <article class="skill-card">
        <div class="skill-card-head">
          <h4>Communication Skills</h4>
          <span class="level-pill" style="background:${commColor}">${comm.score}/100 &middot; ${escapeHtml(comm.level)}</span>
        </div>
        <div class="progress-bar">
          <div class="progress-fill" style="width:${comm.score}%; background:${commColor};"></div>
        </div>
        <p class="category-summary">${escapeHtml(comm.summary)}</p>
        <div class="mini-metrics">
          <div class="mini-metric">
            <span>Active Voice</span>
            <strong>${commSignals.active_voice_pct ?? 0}%</strong>
          </div>
          <div class="mini-metric">
            <span>Concise Bullets</span>
            <strong>${commSignals.concise_bullets_pct ?? 0}%</strong>
          </div>
        </div>
        <div class="skill-cat-group">
          <div class="skill-cat-title">Collaboration &amp; Leadership Signals</div>
          <div class="evidence-chips">${collabChips || '<span class="muted">None detected yet</span>'}</div>
        </div>
        ${
          commNotes.length
            ? `<ul class="compact-list">${commNotes.map((n) => `<li>${escapeHtml(n)}</li>`).join("")}</ul>`
            : ""
        }
      </article>
    `;
  }

  function renderJobOpportunities(jobs) {
    if (!jobs) {
      els.skillJobLinksBar.classList.add("hidden");
      els.jobOpportunitiesList.innerHTML = "";
      return;
    }
    els.estimatedLevelBadge.textContent = `Estimated Level: ${jobs.estimated_level || "Mid-Level"}`;
    els.jobsHeadline.textContent = jobs.headline || "";

    const overallLinks = jobs.skill_search_links || [];
    if (overallLinks.length > 0) {
      els.skillJobLinksBar.classList.remove("hidden");
      els.skillJobLinksBar.innerHTML = `
        <p class="job-links-banner-title">
          Browse live jobs matching your skills (<span class="muted">${escapeHtml(jobs.skill_search_query || "")}</span>):
        </p>
        <div class="job-links-row">
          ${overallLinks
            .map(
              (link) =>
                `<a class="job-link-pill" href="${escapeHtml(link.url)}" target="_blank" rel="noopener noreferrer">${escapeHtml(link.site)} &#8599;</a>`
            )
            .join("")}
        </div>
      `;
    } else {
      els.skillJobLinksBar.classList.add("hidden");
    }

    const roles = jobs.recommended_roles || [];
    els.jobOpportunitiesList.innerHTML = roles
      .map((job) => {
        const barColor = scoreColor(job.match_percentage);
        const fitClass =
          job.fit_tier === "Best Match"
            ? "fit-best"
            : job.fit_tier === "Strong Potential"
            ? "fit-potential"
            : "fit-emerging";
        const matched = (job.matched_skills || [])
          .slice(0, 6)
          .map((s) => `<span class="chip chip-match">${escapeHtml(s)}</span>`)
          .join("");
        const missing = (job.missing_skills || [])
          .slice(0, 4)
          .map((s) => `<span class="chip chip-miss">+ ${escapeHtml(s)}</span>`)
          .join("");
        const roleLinks = (job.job_links || [])
          .map(
            (link) =>
              `<a class="job-link-pill" href="${escapeHtml(link.url)}" target="_blank" rel="noopener noreferrer">${escapeHtml(link.site)} &#8599;</a>`
          )
          .join("");

        return `
          <article class="job-card">
            <div class="job-card-top">
              <div>
                <h4>${escapeHtml(job.title)}</h4>
                <span class="job-cat">${escapeHtml(job.category)}</span>
              </div>
              <span class="fit-badge ${fitClass}">${escapeHtml(job.fit_tier)} &middot; ${job.match_percentage}%</span>
            </div>
            <div class="progress-bar">
              <div class="progress-fill" style="width:${job.match_percentage}%; background:${barColor};"></div>
            </div>
            <p class="job-titles-line"><strong>Search titles:</strong> ${escapeHtml((job.sample_titles || []).join(", "))}</p>
            <div class="evidence-chips">
              ${matched}
              ${missing}
            </div>
            ${roleLinks ? `<div class="job-links-row">${roleLinks}</div>` : ""}
            <div class="job-card-actions">
              <span class="muted" style="font-size:0.78rem;">${escapeHtml(job.why_fit)}</span>
              <button class="btn btn-xs target-role-btn" data-role-key="${escapeHtml(job.role_key)}" type="button">Target Role</button>
            </div>
          </article>
        `;
      })
      .join("");

    els.jobOpportunitiesList.querySelectorAll(".target-role-btn").forEach((btn) => {
      btn.addEventListener("click", () => {
        const key = btn.dataset.roleKey;
        if (key) {
          els.roleSelect.value = key;
          analyze();
        }
      });
    });
  }

  function renderImprovements() {
    if (!state.lastReport) return;
    const allItems = state.lastReport.improvements || [];
    const filtered =
      state.activePriority === "all"
        ? allItems
        : allItems.filter((item) => item.priority === state.activePriority);

    if (filtered.length === 0) {
      els.improvementsList.innerHTML = `
        <div class="improvement-card priority-low">
          <p class="imp-title">No ${
            state.activePriority === "all" ? "" : escapeHtml(state.activePriority) + " "
          }issues found</p>
          <p class="imp-desc">Your resume looks solid in this view.</p>
        </div>
      `;
      return;
    }

    els.improvementsList.innerHTML = filtered
      .map((item) => {
        let evidenceHtml = "";
        if (item.evidence && item.evidence.length > 0) {
          if (item.category.toLowerCase().includes("keyword")) {
            evidenceHtml = `<div class="evidence-chips">${item.evidence
              .map((kw) => `<span class="chip chip-miss">${escapeHtml(kw)}</span>`)
              .join("")}</div>`;
          } else {
            evidenceHtml = `<ul class="evidence-list">${item.evidence
              .map((ev) => `<li>&ldquo;${escapeHtml(ev)}&rdquo;</li>`)
              .join("")}</ul>`;
          }
        }
        return `
          <article class="improvement-card priority-${escapeHtml(item.priority)}">
            <div class="imp-header">
              <span class="priority-tag ${escapeHtml(item.priority)}">${escapeHtml(item.priority)}</span>
              <span class="category-tag">${escapeHtml(item.category)}</span>
            </div>
            <h4 class="imp-title">${escapeHtml(item.title)}</h4>
            <p class="imp-desc">${escapeHtml(item.description)}</p>
            <p class="imp-action"><strong>How to fix:</strong> ${escapeHtml(item.action)}</p>
            ${evidenceHtml}
          </article>
        `;
      })
      .join("");
  }

  function renderDiagnostics(report) {
    const kw = report.keyword_analysis;
    const matchedChips = (kw.matched_keywords || [])
      .map((k) => `<span class="chip chip-match">${escapeHtml(k)}</span>`)
      .join("");
    const missingChips = (kw.missing_keywords || [])
      .map((k) => `<span class="chip chip-miss">${escapeHtml(k)}</span>`)
      .join("");
    const skillChips = (kw.recognized_skills || [])
      .map((k) => `<span class="chip chip-neutral">${escapeHtml(k)}</span>`)
      .join("");

    els.diagKeywords.innerHTML = `
      <div class="diag-grid">
        <div class="diag-card">
          <h4>Matched Target Keywords (${kw.matched_keywords.length})</h4>
          <div class="evidence-chips">${matchedChips || '<span class="muted">None matched yet</span>'}</div>
        </div>
        <div class="diag-card">
          <h4>Missing Target Keywords (${kw.missing_keywords.length})</h4>
          <div class="evidence-chips">${missingChips || '<span class="muted">All target keywords covered!</span>'}</div>
        </div>
      </div>
      <div class="diag-card" style="margin-top:12px;">
        <h4>All Recognized Skills in Resume (${kw.recognized_skills.length})</h4>
        <div class="evidence-chips">${skillChips || '<span class="muted">No standard industry skills detected</span>'}</div>
      </div>
    `;

    const secEntries = Object.entries(report.sections || {});
    const bullets = report.bullet_analysis;
    els.diagSections.innerHTML = `
      <div class="diag-grid">
        <div class="diag-card">
          <h4>Detected Resume Sections</h4>
          <div class="evidence-chips">
            ${secEntries
              .map(([name, info]) =>
                info.found
                  ? `<span class="chip chip-match">${escapeHtml(name)} (${info.line_count} lines)</span>`
                  : `<span class="chip chip-miss">Missing: ${escapeHtml(name)}</span>`
              )
              .join("")}
          </div>
        </div>
        <div class="diag-card">
          <h4>Bullet Point Quality</h4>
          <p class="muted" style="margin:0;">
            Total bullets: <strong>${bullets.total_bullets}</strong><br />
            With measurable metrics: <strong>${bullets.quantified_bullets}</strong><br />
            Strong action verb openers: <strong>${bullets.strong_verb_bullets}</strong><br />
            Weak/passive phrases: <strong>${bullets.weak_phrase_bullets}</strong>
          </p>
        </div>
      </div>
    `;

    els.diagExtracted.innerHTML = `
      <p class="muted" style="margin-top:0;">This is the exact plain text extracted from your resume by the ATS parser:</p>
      <pre class="extracted-pre">${escapeHtml(report.extracted_text || "")}</pre>
    `;
  }

  // Event bindings
  els.tabUpload.addEventListener("click", () => setMode("upload"));
  els.tabPaste.addEventListener("click", () => setMode("paste"));

  els.fileInput.addEventListener("change", (e) => {
    const file = e.target.files && e.target.files[0];
    if (file) setSelectedFile(file);
  });

  els.clearFileBtn.addEventListener("click", () => setSelectedFile(null));

  ["dragenter", "dragover"].forEach((evtName) => {
    els.dropZone.addEventListener(evtName, (e) => {
      e.preventDefault();
      els.dropZone.classList.add("drag-over");
    });
  });

  ["dragleave", "drop"].forEach((evtName) => {
    els.dropZone.addEventListener(evtName, (e) => {
      e.preventDefault();
      els.dropZone.classList.remove("drag-over");
    });
  });

  els.dropZone.addEventListener("drop", (e) => {
    const file = e.dataTransfer && e.dataTransfer.files && e.dataTransfer.files[0];
    if (file) setSelectedFile(file);
  });

  els.loadStrongSampleBtn.addEventListener("click", () => loadSample("strong"));
  els.loadWeakSampleBtn.addEventListener("click", () => loadSample("weak"));
  els.fillSampleJdBtn.addEventListener("click", () => {
    if (state.sampleJd) els.jdInput.value = state.sampleJd;
  });

  els.analyzeBtn.addEventListener("click", analyze);

  els.priorityFilters.addEventListener("click", (e) => {
    const btn = e.target.closest(".pill");
    if (!btn) return;
    state.activePriority = btn.dataset.priority || "all";
    document.querySelectorAll("#priorityFilters .pill").forEach((p) => {
      p.classList.toggle("active", p === btn);
    });
    renderImprovements();
  });

  document.querySelectorAll(".subtab-btn").forEach((btn) => {
    btn.addEventListener("click", () => {
      const target = btn.dataset.tab;
      document.querySelectorAll(".subtab-btn").forEach((b) => b.classList.toggle("active", b === btn));
      document.querySelectorAll(".diag-pane").forEach((pane) => {
        pane.classList.toggle("hidden", pane.id !== `diag-${target}`);
      });
    });
  });

  els.exportJsonBtn.addEventListener("click", () => {
    if (!state.lastReport) return;
    const blob = new Blob([JSON.stringify(state.lastReport, null, 2)], { type: "application/json" });
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = "ats-resume-report.json";
    a.click();
    URL.revokeObjectURL(url);
  });

  initMetadata();
})();
