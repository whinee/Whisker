<script lang="ts">
  /**
   * SleepLogCard.svelte: Energy & sleep telemetry log card.
   * Explicitly notes open items per Pebble Recall Clinical Specification (Open Items #1 & #8):
   * Energy and sleep persistence fields remain unconfirmed in Round 4 core specifications.
   */
  interface Props {
    onLogged?: (log: any) => void;
  }

  let { onLogged }: Props = $props();

  let energyLevel = $state(0.5);
  let sleepHours = $state(7.5);
  let notes = $state('');
  let customDate = $state('');
  let submitting = $state(false);
  let feedback = $state<{ type: 'neutral' | 'error'; message: string } | null>(null);

  const PROHIBITED_TERMS = ['streak', 'streaks', 'consecutive', 'you missed', 'missed days', 'shame', 'failure', 'broken streak', 'unproductive', 'bad habit', 'penalty'];

  async function handleLogEnergySleep() {
    const lowerNotes = notes.toLowerCase();
    for (const term of PROHIBITED_TERMS) {
      if (lowerNotes.includes(term)) {
        feedback = { type: 'error', message: `Anti-guilt rule: notes must not contain streak or shame indicator '${term}'` };
        return;
      }
    }

    submitting = true;
    feedback = null;
    try {
      const payload: Record<string, any> = {
        energy_level: Number(energyLevel),
        sleep_hours: Number(sleepHours),
        notes: notes.trim(),
      };
      if (customDate) {
        payload.timestamp = new Date(customDate).toISOString();
      }

      let resData;
      if (typeof window !== 'undefined' && (window as any).whiskerDesktop?.api?.clinical?.addEnergySleep) {
        resData = await (window as any).whiskerDesktop.api.clinical.addEnergySleep(payload);
      } else {
        const res = await fetch('/api/v1/clinical/energy-sleep', {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify(payload),
        });
        if (!res.ok) {
          const err = await res.json().catch(() => ({ detail: 'Failed to record energy/sleep telemetry' }));
          throw new Error(err.detail || 'Failed to record energy/sleep telemetry');
        }
        resData = await res.json();
      }

      feedback = { type: 'neutral', message: 'Energy and sleep telemetry recorded.' };
      notes = '';
      customDate = '';
      if (onLogged) onLogged(resData);
    } catch (e: any) {
      feedback = { type: 'error', message: e.message || 'Error recording telemetry' };
    } finally {
      submitting = false;
    }
  }
</script>

<div class="clinical-card sleep-card">
  <div class="card-header">
    <div class="title-row">
      <span class="card-title">Sleep &amp; Energy Telemetry</span>
      <span class="pill source-pill">[Source: energy_sleep_logs]</span>
    </div>
    <div class="open-item-badge" title="Pebble Spec Open Item #1 and #8: Energy & sleep fields not yet finalized in core spec">Spec Open Item</div>
  </div>

  <div class="open-spec-notice">
    <strong>Specification Note (Open Items #1 &amp; #8):</strong> Energy and sleep fields are unconfirmed in core Pebble Recall spec. Values are recorded as telemetry without rigid constraints.
  </div>

  <div class="slider-group">
    <label for="energy-slider" class="slider-label">
      <span>Subjective Energy Level</span>
      <span class="sub-label">{Math.round(energyLevel * 100)}% (0.0 to 1.0)</span>
    </label>
    <input
      id="energy-slider"
      type="range"
      min="0.0"
      max="1.0"
      step="0.05"
      bind:value={energyLevel}
      class="range-slider"
      aria-label="Subjective energy level slider from zero to one hundred percent"
    />
  </div>

  <div class="slider-group">
    <label for="sleep-slider" class="slider-label">
      <span>Sleep Duration (Hours)</span>
      <span class="sub-label">{sleepHours.toFixed(1)} hours</span>
    </label>
    <input
      id="sleep-slider"
      type="range"
      min="0.0"
      max="16.0"
      step="0.5"
      bind:value={sleepHours}
      class="range-slider"
      aria-label="Sleep duration in hours from zero to sixteen"
    />
  </div>

  <div class="input-group">
    <label for="sleep-notes-input" class="field-label">Sleep Observations / Dreams (Optional)</label>
    <input
      id="sleep-notes-input"
      type="text"
      placeholder="Woke up refreshed, restless, or vivid dreams?"
      bind:value={notes}
      class="text-input"
    />
  </div>

  <div class="input-group backdate-group">
    <label for="sleep-custom-date" class="field-label">Backdate Entry (Optional)</label>
    <input
      id="sleep-custom-date"
      type="datetime-local"
      bind:value={customDate}
      class="date-input"
      aria-label="Optional backdating timestamp for sleep entry"
    />
  </div>

  {#if feedback}
    <div class="feedback-banner {feedback.type}" role="status">
      {feedback.message}
    </div>
  {/if}

  <div class="action-row">
    <button
      type="button"
      class="btn btn-primary"
      disabled={submitting}
      onclick={handleLogEnergySleep}
      aria-label="Record sleep and energy telemetry"
    >
      {submitting ? 'Recording...' : 'Record Telemetry'}
    </button>
  </div>
</div>

<style>
  .clinical-card {
    background: var(--surface-container, #1f2030);
    border: 1px solid var(--border-subtle, #2a2b3c);
    border-radius: var(--radius-md, 10px);
    padding: 16px;
    color: var(--text-primary, #e4e1ee);
    font-family: var(--font-sans, sans-serif);
    display: flex;
    flex-direction: column;
    gap: 12px;
  }
  .card-header {
    display: flex;
    justify-content: space-between;
    align-items: center;
    border-bottom: 1px solid var(--border-subtle, #2a2b3c);
    padding-bottom: 8px;
  }
  .title-row {
    display: flex;
    align-items: center;
    gap: 8px;
  }
  .card-title {
    font-size: 14px;
    font-weight: 600;
    color: var(--accent-blue, #75beff);
  }
  .source-pill {
    font-size: 10px;
    padding: 2px 6px;
    border-radius: var(--radius-pill, 9999px);
    background: var(--surface-high, #2a2b3c);
    color: var(--text-muted, #a6a3b8);
    font-family: var(--font-mono, monospace);
  }
  .open-item-badge {
    font-size: 10px;
    font-weight: 600;
    padding: 2px 8px;
    border-radius: var(--radius-pill, 9999px);
    background: rgba(255, 224, 130, 0.15);
    color: var(--accent-yellow, #ffe082);
    border: 1px solid var(--accent-yellow, #ffe082);
  }
  .open-spec-notice {
    font-size: 11px;
    background: rgba(255, 224, 130, 0.08);
    border-left: 3px solid var(--accent-yellow, #ffe082);
    padding: 6px 10px;
    color: var(--text-secondary, #c7c4d5);
    border-radius: 0 var(--radius-sm, 6px) var(--radius-sm, 6px) 0;
  }
  .slider-group, .input-group {
    display: flex;
    flex-direction: column;
    gap: 4px;
  }
  .slider-label {
    display: flex;
    justify-content: space-between;
    font-size: 12px;
  }
  .sub-label {
    font-size: 11px;
    color: var(--accent-blue, #75beff);
  }
  .range-slider {
    width: 100%;
    accent-color: var(--accent-blue, #75beff);
    cursor: pointer;
  }
  .field-label {
    font-size: 11px;
    color: var(--text-secondary, #c7c4d5);
  }
  .text-input, .date-input {
    background: var(--surface-lowest, #0e0f18);
    border: 1px solid var(--border-subtle, #2a2b3c);
    border-radius: var(--radius-sm, 6px);
    padding: 8px 10px;
    color: var(--text-primary, #e4e1ee);
    font-size: 12px;
  }
  .text-input:focus-visible, .date-input:focus-visible {
    outline: 2px solid var(--accent-blue, #75beff);
    outline-offset: 1px;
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
  .action-row {
    display: flex;
    justify-content: flex-end;
  }
  .btn-primary {
    background: var(--accent-blue, #75beff);
    color: #191a28;
    border: none;
    border-radius: var(--radius-sm, 6px);
    padding: 8px 16px;
    font-size: 12px;
    font-weight: 600;
    cursor: pointer;
    min-height: 36px;
  }
  .btn-primary:hover:not(:disabled) {
    opacity: 0.9;
  }
  .btn-primary:disabled {
    opacity: 0.5;
    cursor: not-allowed;
  }
</style>
