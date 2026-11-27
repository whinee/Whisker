<script lang="ts">
  /**
   * ClinicalReviewCard.svelte: Editable, source-cited clinical pre-visit summary card for WhiskerWork (R1 & R2).
   * Implements pre-visit 3-5 day window detection, inline observation editing preserving audit history,
   * privacy redaction toggles, source citation display for every metric, and XeLaTeX packet export.
   * Open items noted: visit-date input (open item #6) and energy/sleep schema status (open item #8).
   */
  interface SourceCitation {
    section_name: string;
    table_source: string;
    date_range_start: string;
    date_range_end: string;
    record_count: number;
    query_description?: string;
  }

  interface ReviewCardField {
    field_id: string;
    section: string;
    label: string;
    original_value: any;
    edited_value: any;
    is_edited: boolean;
    annotation: string;
    is_redacted: boolean;
    source_citation?: SourceCitation | null;
    wcag_accessible_label?: string;
  }

  interface ReviewCardEditEntry {
    edit_id: string;
    card_id: string;
    field_id: string;
    previous_value: any;
    new_value: any;
    annotation: string;
    timestamp: string;
  }

  interface WhiskerWorkReviewCardData {
    card_id: string;
    appointment_id: string;
    title: string;
    status: string;
    created_at: string;
    updated_at: string;
    fields: ReviewCardField[];
    general_annotations: string;
    source_citations: SourceCitation[];
    edit_history: ReviewCardEditEntry[];
  }

  interface Props {
    card: WhiskerWorkReviewCardData;
    inPreVisitWindow?: boolean;
    windowMinDays?: number;
    windowMaxDays?: number;
    onFieldEdited?: (cardId: string, fieldId: string, newValue: any, annotation: string) => void;
    onFieldRedacted?: (cardId: string, fieldId: string, redact: boolean) => void;
    onAnnotated?: (cardId: string, annotations: string) => void;
    onCompilePdf?: (cardId: string, paperSize: string) => void;
  }

  let {
    card,
    inPreVisitWindow = false,
    windowMinDays = 3,
    windowMaxDays = 5,
    onFieldEdited,
    onFieldRedacted,
    onAnnotated,
    onCompilePdf,
  }: Props = $props();

  let editingFieldId = $state<string | null>(null);
  let editInputVal = $state('');
  let editAnnotation = $state('');
  let generalNotes = $state(card?.general_annotations || '');
  let paperSize = $state<'a4' | 'letter'>('a4');
  let latexPreview = $state<string | null>(null);
  let isCompilingPdf = $state(false);
  let feedback = $state<{ type: 'neutral' | 'error'; message: string } | null>(null);

  const PROHIBITED_TERMS = ['streak', 'streaks', 'consecutive', 'you missed', 'missed days', 'shame', 'failure', 'broken streak', 'unproductive', 'bad habit', 'penalty'];

  function startEditing(field: ReviewCardField) {
    editingFieldId = field.field_id;
    editInputVal = String(field.edited_value);
    editAnnotation = field.annotation || '';
    feedback = null;
  }

  function cancelEditing() {
    editingFieldId = null;
    editInputVal = '';
    editAnnotation = '';
  }

  async function saveFieldEdit(fieldId: string) {
    const lowerVal = editInputVal.toLowerCase();
    const lowerAnn = editAnnotation.toLowerCase();
    for (const term of PROHIBITED_TERMS) {
      if (lowerVal.includes(term) || lowerAnn.includes(term)) {
        feedback = { type: 'error', message: `Anti-guilt rule: edits must not contain streak or shame indicator '${term}'` };
        return;
      }
    }

    try {
      if (typeof window !== 'undefined' && (window as any).whiskerDesktop?.api?.clinical?.editReviewCardField) {
        await (window as any).whiskerDesktop.api.clinical.editReviewCardField(card.card_id, fieldId, {
          new_value: editInputVal,
          annotation: editAnnotation,
        });
      } else {
        const res = await fetch(`/api/v1/clinical/review-cards/${card.card_id}/fields/${fieldId}`, {
          method: 'PATCH',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({ new_value: editInputVal, annotation: editAnnotation }),
        });
        if (!res.ok) {
          const err = await res.json().catch(() => ({ detail: 'Failed to update field' }));
          throw new Error(err.detail || 'Failed to update field');
        }
      }

      const target = card.fields.find((f) => f.field_id === fieldId);
      if (target) {
        target.edited_value = editInputVal;
        target.annotation = editAnnotation;
        target.is_edited = true;
      }
      feedback = { type: 'neutral', message: 'Field updated and logged to audit trail.' };
      editingFieldId = null;
      if (onFieldEdited) onFieldEdited(card.card_id, fieldId, editInputVal, editAnnotation);
    } catch (e: any) {
      feedback = { type: 'error', message: e.message || 'Error updating observation' };
    }
  }

  async function toggleRedaction(field: ReviewCardField) {
    const nextState = !field.is_redacted;
    try {
      if (typeof window !== 'undefined' && (window as any).whiskerDesktop?.api?.clinical?.redactReviewCardField) {
        await (window as any).whiskerDesktop.api.clinical.redactReviewCardField(card.card_id, field.field_id, {
          redact: nextState,
        });
      } else {
        const res = await fetch(`/api/v1/clinical/review-cards/${card.card_id}/fields/${field.field_id}/redact`, {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({ redact: nextState }),
        });
        if (!res.ok) {
          const err = await res.json().catch(() => ({ detail: 'Failed to toggle redaction' }));
          throw new Error(err.detail || 'Failed to toggle redaction');
        }
      }
      field.is_redacted = nextState;
      feedback = { type: 'neutral', message: nextState ? 'Field redacted from psychiatrist packet.' : 'Field restored to packet.' };
      if (onFieldRedacted) onFieldRedacted(card.card_id, field.field_id, nextState);
    } catch (e: any) {
      feedback = { type: 'error', message: e.message || 'Error toggling redaction' };
    }
  }

  async function saveAnnotations() {
    const lowerAnn = generalNotes.toLowerCase();
    for (const term of PROHIBITED_TERMS) {
      if (lowerAnn.includes(term)) {
        feedback = { type: 'error', message: `Anti-guilt rule: notes must not contain streak or shame indicator '${term}'` };
        return;
      }
    }

    try {
      if (typeof window !== 'undefined' && (window as any).whiskerDesktop?.api?.clinical?.annotateReviewCard) {
        await (window as any).whiskerDesktop.api.clinical.annotateReviewCard(card.card_id, {
          annotations: generalNotes,
        });
      } else {
        const res = await fetch(`/api/v1/clinical/review-cards/${card.card_id}/annotations`, {
          method: 'PATCH',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({ annotations: generalNotes }),
        });
        if (!res.ok) {
          const err = await res.json().catch(() => ({ detail: 'Failed to update annotations' }));
          throw new Error(err.detail || 'Failed to update annotations');
        }
      }
      card.general_annotations = generalNotes;
      feedback = { type: 'neutral', message: 'Pre-visit personal notes saved.' };
      if (onAnnotated) onAnnotated(card.card_id, generalNotes);
    } catch (e: any) {
      feedback = { type: 'error', message: e.message || 'Error updating annotations' };
    }
  }

  async function fetchLatexPreview() {
    try {
      feedback = null;
      let tex = '';
      if (typeof window !== 'undefined' && (window as any).whiskerDesktop?.api?.clinical?.generatePacketLatex) {
        tex = await (window as any).whiskerDesktop.api.clinical.generatePacketLatex(card.card_id, paperSize);
      } else {
        const res = await fetch(`/api/v1/clinical/review-cards/${card.card_id}/packet/latex?paper_size=${paperSize}`, { method: 'POST' });
        if (!res.ok) throw new Error('Failed to generate XeLaTeX source');
        tex = await res.text();
      }
      latexPreview = tex;
    } catch (e: any) {
      feedback = { type: 'error', message: e.message || 'Error generating XeLaTeX source' };
    }
  }

  async function triggerPdfCompile() {
    isCompilingPdf = true;
    feedback = null;
    try {
      if (onCompilePdf) {
        onCompilePdf(card.card_id, paperSize);
      } else {
        const res = await fetch(`/api/v1/clinical/review-cards/${card.card_id}/packet/pdf?paper_size=${paperSize}`, { method: 'POST' });
        if (!res.ok) {
          const err = await res.json().catch(() => ({ detail: 'PDF compilation failed' }));
          throw new Error(err.detail || 'PDF compilation failed');
        }
        const blob = await res.blob();
        const url = URL.createObjectURL(blob);
        const a = document.createElement('a');
        a.href = url;
        a.download = `psychiatrist-packet-${card.card_id}.pdf`;
        a.click();
        URL.revokeObjectURL(url);
        feedback = { type: 'neutral', message: 'XeLaTeX packet compiled and downloaded via latexmk -xelatex.' };
      }
    } catch (e: any) {
      feedback = { type: 'error', message: e.message || 'PDF compilation error' };
    } finally {
      isCompilingPdf = false;
    }
  }
</script>

<div class="review-card-container">
  <!-- Card Header & Pre-Visit Window Badge (R2) -->
  <div class="review-header">
    <div class="title-group">
      <h3 class="card-title">{card.title}</h3>
      <span class="status-tag">{card.status}</span>
    </div>

    <div class="window-telemetry">
      {#if inPreVisitWindow}
        <span class="pill window-active" title="Within {windowMinDays}-{windowMaxDays} day pre-visit window">
          Pre-Visit Window Active ({windowMinDays}-{windowMaxDays}d)
        </span>
      {:else}
        <span class="pill window-inactive" title="Outside the standard {windowMinDays}-{windowMaxDays} day reminder window">
          Outside {windowMinDays}-{windowMaxDays}d Window (Preview Mode)
        </span>
      {/if}
      <span class="pill spec-open-tag" title="Spec Open Item #6: Visit-date input mechanism is not finalized">Visit Date Input: Open Item #6</span>
    </div>
  </div>

  <!-- Clinical Notice & Anti-Guilt Declaration -->
  <div class="notice-box">
    <strong>Clinical Anti-Guilt Review:</strong> All values cite their underlying tables and dates. You may edit, redact, or annotate any observation prior to XeLaTeX packet compilation. Zero streak metrics or punitive counters are used.
  </div>

  <!-- Observations & Source Citations List (R1) -->
  <div class="fields-section">
    <h4 class="section-heading">Pre-Visit Observations &amp; Source Citations</h4>
    <div class="fields-grid">
      {#each card.fields as field}
        <div class="field-item {field.is_redacted ? 'redacted' : ''}">
          <div class="field-item-header">
            <div class="label-group">
              <span class="field-section">{field.section}</span>
              <strong class="field-label">{field.label}</strong>
            </div>

            <div class="item-actions">
              <button
                type="button"
                class="btn-icon {field.is_redacted ? 'btn-redacted' : ''}"
                onclick={() => toggleRedaction(field)}
                title={field.is_redacted ? 'Restore observation to packet' : 'Redact observation from packet'}
                aria-label="{field.is_redacted ? 'Restore' : 'Redact'} {field.label}"
              >
                {field.is_redacted ? 'Redacted' : 'Redact'}
              </button>

              {#if editingFieldId !== field.field_id && !field.is_redacted}
                <button
                  type="button"
                  class="btn-icon"
                  onclick={() => startEditing(field)}
                  aria-label="Edit {field.label}"
                >
                  Edit
                </button>
              {/if}
            </div>
          </div>

          <!-- Value Display / Editor -->
          {#if editingFieldId === field.field_id}
            <div class="inline-editor">
              <label for="edit-val-{field.field_id}" class="field-sub-label">Adjust Observation</label>
              <input
                id="edit-val-{field.field_id}"
                type="text"
                bind:value={editInputVal}
                class="edit-input"
              />
              <label for="edit-ann-{field.field_id}" class="field-sub-label">Audit Annotation / Reason</label>
              <input
                id="edit-ann-{field.field_id}"
                type="text"
                placeholder="Why is this observation adjusted?"
                bind:value={editAnnotation}
                class="edit-input"
              />
              <div class="editor-buttons">
                <button type="button" class="btn btn-save" onclick={() => saveFieldEdit(field.field_id)}>Save</button>
                <button type="button" class="btn btn-cancel" onclick={cancelEditing}>Cancel</button>
              </div>
            </div>
          {:else}
            <div class="value-display">
              {#if field.is_redacted}
                <span class="redacted-text">[REDACTED BY PATIENT]</span>
              {:else}
                <div class="value-row">
                  <span class="current-value">{field.edited_value}</span>
                  {#if field.is_edited}
                    <span class="edited-tag" title="Originally: {field.original_value}">
                      (Adjusted from {field.original_value})
                    </span>
                  {/if}
                </div>
                {#if field.annotation}
                  <div class="annotation-text">Note: {field.annotation}</div>
                {/if}
              {/if}
            </div>
          {/if}

          <!-- WCAG Accessible Text Alternative -->
          {#if field.wcag_accessible_label && !field.is_redacted}
            <div class="accessible-label" aria-label="Accessible description">
              Accessible: {field.wcag_accessible_label}
            </div>
          {/if}

          <!-- R1 Explicit Source Citation -->
          {#if field.source_citation}
            <div class="citation-tag">
              [Source: {field.source_citation.table_source} | {field.source_citation.date_range_start} to {field.source_citation.date_range_end} | N={field.source_citation.record_count}]
            </div>
          {/if}
        </div>
      {/each}
    </div>
  </div>

  <!-- General Patient Notes -->
  <div class="general-annotations-section">
    <label for="general-notes-area" class="section-heading">Patient Pre-Visit Notes &amp; Questions for Clinician</label>
    <textarea
      id="general-notes-area"
      rows="3"
      placeholder="Observations or medication titration questions to bring up during consultation..."
      bind:value={generalNotes}
      class="notes-textarea"
    ></textarea>
    <div class="notes-actions">
      <button type="button" class="btn btn-secondary" onclick={saveAnnotations}>
        Save Pre-Visit Notes
      </button>
    </div>
  </div>

  <!-- Audit Trail History (R1) -->
  {#if card.edit_history && card.edit_history.length > 0}
    <div class="audit-section">
      <h4 class="section-heading">Observation Adjustment Audit Trail</h4>
      <ul class="audit-list">
        {#each card.edit_history as entry}
          <li class="audit-item">
            <span class="audit-time">{new Date(entry.timestamp).toLocaleString()}</span>
            <span class="audit-desc">
              Field <code>{entry.field_id}</code>: changed from <em>{entry.previous_value}</em> to <strong>{entry.new_value}</strong>
              {#if entry.annotation}({entry.annotation}){/if}
            </span>
          </li>
        {/each}
      </ul>
    </div>
  {/if}

  <!-- Feedback Banner -->
  {#if feedback}
    <div class="feedback-banner {feedback.type}" role="status">
      {feedback.message}
    </div>
  {/if}

  <!-- R2 XeLaTeX Packet Compilation & Export Controls -->
  <div class="packet-export-section">
    <div class="export-controls">
      <div class="paper-select-group">
        <label for="paper-select" class="field-sub-label">Paper Size</label>
        <select id="paper-select" bind:value={paperSize} class="paper-select">
          <option value="a4">A4 (Standard)</option>
          <option value="letter">Letter (US)</option>
        </select>
      </div>

      <div class="export-buttons">
        <button
          type="button"
          class="btn btn-secondary"
          onclick={fetchLatexPreview}
          aria-label="Preview XeLaTeX source code"
        >
          Preview .tex Source
        </button>
        <button
          type="button"
          class="btn btn-primary"
          disabled={isCompilingPdf}
          onclick={triggerPdfCompile}
          aria-label="Compile psychiatrist packet PDF with latexmk -xelatex"
        >
          {isCompilingPdf ? 'Compiling XeLaTeX...' : 'Compile PDF (latexmk -xelatex)'}
        </button>
      </div>
    </div>

    {#if latexPreview}
      <div class="latex-preview-box">
        <div class="preview-header">
          <span>XeLaTeX Source Preview ({paperSize.toUpperCase()})</span>
          <button type="button" class="btn-text" onclick={() => (latexPreview = null)}>Close</button>
        </div>
        <pre class="latex-code"><code>{latexPreview}</code></pre>
      </div>
    {/if}
  </div>
</div>

<style>
  .review-card-container {
    background: var(--surface-container, #1f2030);
    border: 1px solid var(--border-subtle, #2a2b3c);
    border-radius: var(--radius-md, 10px);
    padding: 20px;
    color: var(--text-primary, #e4e1ee);
    font-family: var(--font-sans, sans-serif);
    display: flex;
    flex-direction: column;
    gap: 16px;
  }
  .review-header {
    display: flex;
    justify-content: space-between;
    align-items: flex-start;
    border-bottom: 1px solid var(--border-subtle, #2a2b3c);
    padding-bottom: 12px;
  }
  .title-group {
    display: flex;
    align-items: center;
    gap: 10px;
  }
  .card-title {
    font-size: 16px;
    font-weight: 600;
    margin: 0;
    color: var(--accent-lavender, #ae89ff);
  }
  .status-tag {
    font-size: 11px;
    padding: 2px 8px;
    border-radius: var(--radius-pill, 9999px);
    background: rgba(174, 137, 255, 0.15);
    color: var(--accent-lavender, #ae89ff);
    font-family: var(--font-mono, monospace);
  }
  .window-telemetry {
    display: flex;
    gap: 6px;
    align-items: center;
  }
  .pill {
    font-size: 10px;
    padding: 3px 8px;
    border-radius: var(--radius-pill, 9999px);
    font-weight: 500;
  }
  .window-active {
    background: rgba(117, 190, 255, 0.2);
    color: var(--accent-blue, #75beff);
    border: 1px solid var(--accent-blue, #75beff);
  }
  .window-inactive {
    background: var(--surface-high, #2a2b3c);
    color: var(--text-muted, #a6a3b8);
  }
  .spec-open-tag {
    background: rgba(255, 224, 130, 0.15);
    color: var(--accent-yellow, #ffe082);
    border: 1px solid var(--accent-yellow, #ffe082);
  }
  .notice-box {
    font-size: 11px;
    background: var(--surface-low, #161724);
    border-left: 3px solid var(--accent-lavender, #ae89ff);
    padding: 8px 12px;
    color: var(--text-secondary, #c7c4d5);
    border-radius: 0 var(--radius-sm, 6px) var(--radius-sm, 6px) 0;
  }
  .section-heading {
    font-size: 13px;
    font-weight: 600;
    color: var(--text-secondary, #c7c4d5);
    margin: 0 0 8px 0;
  }
  .fields-grid {
    display: flex;
    flex-direction: column;
    gap: 10px;
  }
  .field-item {
    background: var(--surface-lowest, #0e0f18);
    border: 1px solid var(--border-subtle, #2a2b3c);
    border-radius: var(--radius-sm, 6px);
    padding: 12px;
    display: flex;
    flex-direction: column;
    gap: 6px;
  }
  .field-item.redacted {
    opacity: 0.6;
    border-style: dashed;
  }
  .field-item-header {
    display: flex;
    justify-content: space-between;
    align-items: center;
  }
  .label-group {
    display: flex;
    flex-direction: column;
  }
  .field-section {
    font-size: 10px;
    color: var(--text-muted, #a6a3b8);
    text-transform: uppercase;
    letter-spacing: 0.5px;
  }
  .field-label {
    font-size: 13px;
    color: var(--text-primary, #e4e1ee);
  }
  .item-actions {
    display: flex;
    gap: 6px;
  }
  .btn-icon {
    font-size: 11px;
    padding: 2px 8px;
    background: var(--surface-high, #2a2b3c);
    color: var(--text-secondary, #c7c4d5);
    border: 1px solid var(--border-subtle, #2a2b3c);
    border-radius: var(--radius-sm, 6px);
    cursor: pointer;
  }
  .btn-icon:hover {
    color: var(--text-primary, #e4e1ee);
    border-color: var(--accent-lavender, #ae89ff);
  }
  .btn-redacted {
    background: rgba(253, 125, 166, 0.2);
    color: var(--accent-pink, #fd7da6);
    border-color: var(--accent-pink, #fd7da6);
  }
  .value-display {
    font-size: 13px;
  }
  .value-row {
    display: flex;
    align-items: center;
    gap: 8px;
  }
  .current-value {
    font-weight: 500;
  }
  .edited-tag {
    font-size: 11px;
    color: var(--accent-yellow, #ffe082);
    font-style: italic;
  }
  .redacted-text {
    color: var(--accent-pink, #fd7da6);
    font-style: italic;
    font-size: 12px;
  }
  .annotation-text {
    font-size: 11px;
    color: var(--accent-blue, #75beff);
    margin-top: 2px;
  }
  .accessible-label {
    font-size: 11px;
    color: var(--text-muted, #a6a3b8);
  }
  .citation-tag {
    font-size: 10px;
    color: var(--text-muted, #a6a3b8);
    font-family: var(--font-mono, monospace);
    background: var(--surface-low, #161724);
    padding: 3px 6px;
    border-radius: 4px;
    align-self: flex-start;
  }
  .inline-editor {
    display: flex;
    flex-direction: column;
    gap: 4px;
    background: var(--surface-container, #1f2030);
    padding: 8px;
    border-radius: var(--radius-sm, 6px);
  }
  .field-sub-label {
    font-size: 10px;
    color: var(--text-muted, #a6a3b8);
  }
  .edit-input, .notes-textarea, .paper-select {
    background: var(--surface-lowest, #0e0f18);
    border: 1px solid var(--border-subtle, #2a2b3c);
    border-radius: var(--radius-sm, 6px);
    padding: 6px 8px;
    color: var(--text-primary, #e4e1ee);
    font-size: 12px;
  }
  .edit-input:focus-visible, .notes-textarea:focus-visible, .paper-select:focus-visible {
    outline: 2px solid var(--accent-lavender, #ae89ff);
  }
  .editor-buttons {
    display: flex;
    gap: 6px;
    margin-top: 4px;
  }
  .notes-textarea {
    width: 100%;
    resize: vertical;
    box-sizing: border-box;
  }
  .notes-actions {
    display: flex;
    justify-content: flex-end;
    margin-top: 6px;
  }
  .audit-section {
    border-top: 1px solid var(--border-subtle, #2a2b3c);
    padding-top: 10px;
  }
  .audit-list {
    margin: 0;
    padding-left: 16px;
    font-size: 11px;
    color: var(--text-secondary, #c7c4d5);
  }
  .audit-item {
    margin-bottom: 4px;
  }
  .audit-time {
    color: var(--text-muted, #a6a3b8);
    margin-right: 6px;
    font-family: var(--font-mono, monospace);
  }
  .packet-export-section {
    border-top: 1px solid var(--border-subtle, #2a2b3c);
    padding-top: 12px;
    display: flex;
    flex-direction: column;
    gap: 10px;
  }
  .export-controls {
    display: flex;
    justify-content: space-between;
    align-items: flex-end;
    flex-wrap: wrap;
    gap: 8px;
  }
  .paper-select-group {
    display: flex;
    flex-direction: column;
    gap: 4px;
  }
  .export-buttons {
    display: flex;
    gap: 8px;
  }
  .btn {
    border: none;
    border-radius: var(--radius-sm, 6px);
    padding: 8px 14px;
    font-size: 12px;
    font-weight: 600;
    cursor: pointer;
    min-height: 36px;
  }
  .btn-primary {
    background: var(--accent-lavender, #ae89ff);
    color: #191a28;
  }
  .btn-secondary {
    background: var(--surface-high, #2a2b3c);
    color: var(--text-primary, #e4e1ee);
    border: 1px solid var(--border-subtle, #2a2b3c);
  }
  .btn-save {
    background: var(--accent-lavender, #ae89ff);
    color: #191a28;
    padding: 4px 10px;
    font-size: 11px;
    min-height: 28px;
  }
  .btn-cancel {
    background: var(--surface-high, #2a2b3c);
    color: var(--text-secondary, #c7c4d5);
    padding: 4px 10px;
    font-size: 11px;
    min-height: 28px;
  }
  .btn-text {
    background: none;
    border: none;
    color: var(--accent-pink, #fd7da6);
    cursor: pointer;
    font-size: 11px;
  }
  .latex-preview-box {
    background: var(--surface-lowest, #0e0f18);
    border: 1px solid var(--border-subtle, #2a2b3c);
    border-radius: var(--radius-sm, 6px);
    padding: 10px;
    display: flex;
    flex-direction: column;
    gap: 6px;
  }
  .preview-header {
    display: flex;
    justify-content: space-between;
    font-size: 11px;
    font-weight: 600;
    color: var(--text-secondary, #c7c4d5);
  }
  .latex-code {
    margin: 0;
    max-height: 200px;
    overflow-y: auto;
    font-family: var(--font-mono, monospace);
    font-size: 11px;
    color: var(--text-secondary, #c7c4d5);
    background: var(--surface-low, #161724);
    padding: 8px;
    border-radius: 4px;
  }
  .feedback-banner {
    padding: 8px 12px;
    border-radius: var(--radius-sm, 6px);
    font-size: 12px;
  }
  .feedback-banner.neutral {
    background: rgba(117, 190, 255, 0.15);
    color: var(--accent-blue, #75beff);
    border: 1px solid var(--accent-blue, #75beff);
  }
  .feedback-banner.error {
    background: rgba(253, 125, 166, 0.15);
    color: var(--accent-pink, #fd7da6);
    border: 1px solid var(--accent-pink, #fd7da6);
  }
</style>
