<script lang="ts">
  /**
   * MedicationLogCard.svelte: Low-friction yes/no medication adherence check-in (Pebble Recall F4).
   * Adheres strictly to the anti-guilt specification: no streak counters, no guilt alerts on missed days, backdating support.
   */
  interface MedicationItem {
    medication_id?: string;
    name: string;
    dosage?: { amount: number; unit: string };
    frequency?: { every: number; unit: string; times_per: number };
  }

  interface Props {
    medications?: MedicationItem[];
    onLogged?: (log: any) => void;
  }

  let { medications = [], onLogged }: Props = $props();

  let selectedMedName = $state('');
  let taken = $state(true);
  let sideEffectsNote = $state('');
  let customDate = $state('');
  let submitting = $state(false);
  let feedback = $state<{ type: 'neutral' | 'error'; message: string } | null>(null);

  const PROHIBITED_TERMS = ['streak', 'streaks', 'consecutive', 'you missed', 'missed days', 'shame', 'failure', 'broken streak', 'unproductive', 'bad habit', 'penalty'];

  $effect(() => {
    if (!selectedMedName && medications.length > 0) {
      selectedMedName = medications[0].name;
    }
  });

  async function handleLogAdherence() {
    if (!selectedMedName) {
      feedback = { type: 'error', message: 'Please select or enter a medication name' };
      return;
    }

    const lowerNote = sideEffectsNote.toLowerCase();
    for (const term of PROHIBITED_TERMS) {
      if (lowerNote.includes(term)) {
        feedback = { type: 'error', message: `Anti-guilt rule: notes must not contain streak or shame term '${term}'` };
        return;
      }
    }

    submitting = true;
    feedback = null;
    try {
      const payload: Record<string, any> = {
        medication_name: selectedMedName,
        taken: Boolean(taken),
        side_effects_note: sideEffectsNote.trim(),
      };
      if (customDate) {
        payload.timestamp = new Date(customDate).toISOString();
      }

      let resData;
      if (typeof window !== 'undefined' && (window as any).whiskerDesktop?.api?.clinical?.addAdherence) {
        resData = await (window as any).whiskerDesktop.api.clinical.addAdherence(payload);
      } else {
        const res = await fetch('/api/v1/clinical/medications/logs', {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify(payload),
        });
        if (!res.ok) {
          const err = await res.json().catch(() => ({ detail: 'Failed to record check-in' }));
          throw new Error(err.detail || 'Failed to record check-in');
        }
        resData = await res.json();
      }

      const statusText = taken ? 'Recorded intake' : 'Recorded non-intake neutrally';
      feedback = { type: 'neutral', message: `${statusText} for ${selectedMedName}. No streaks, no shame.` };
      sideEffectsNote = '';
      customDate = '';
      if (onLogged) onLogged(resData);
    } catch (e: any) {
      feedback = { type: 'error', message: e.message || 'Error recording adherence' };
    } finally {
      submitting = false;
    }
  }
</script>

<div class="clinical-card med-card">
  <div class="card-header">
    <div class="title-row">
      <span class="card-title">Medication Adherence Check-in</span>
      <span class="pill source-pill">[Source: medication_adherence]</span>
    </div>
    <div class="anti-guilt-badge">Anti-Guilt Telemetry</div>
  </div>

  <div class="selection-group">
    <label for="med-select" class="field-label">Medication</label>
    {#if medications.length > 0}
      <select id="med-select" bind:value={selectedMedName} class="select-input">
        {#each medications as med}
          <option value={med.name}>
            {med.name} {med.dosage ? `(${med.dosage.amount} ${med.dosage.unit})` : ''}
          </option>
        {/each}
      </select>
    {:else}
      <input
        id="med-select"
        type="text"
        placeholder="Enter medication name (e.g. Escitalopram)"
        bind:value={selectedMedName}
        class="text-input"
      />
    {/if}
  </div>

  <div class="decision-group" role="radiogroup" aria-label="Medication intake confirmation">
    <span class="field-label">Did you take your medication?</span>
    <div class="toggle-buttons">
      <button
        type="button"
        class="btn-toggle {taken ? 'active-yes' : ''}"
        onclick={() => (taken = true)}
        aria-checked={taken}
        role="radio"
      >
        Yes, taken
      </button>
      <button
        type="button"
        class="btn-toggle {!taken ? 'active-no' : ''}"
        onclick={() => (taken = false)}
        aria-checked={!taken}
        role="radio"
      >
        No / Skipped (Neutral)
      </button>
    </div>
    <div class="sub-hint">Absence is recorded factually. No streaks broken, zero guilt messages.</div>
  </div>

  <div class="input-group">
    <label for="side-effects-input" class="field-label">Side Effects / Observations (Optional)</label>
    <input
      id="side-effects-input"
      type="text"
      placeholder="Any mild nausea, dry mouth, or headache?"
      bind:value={sideEffectsNote}
      class="text-input"
    />
  </div>

  <div class="input-group backdate-group">
    <label for="med-custom-date" class="field-label">Backdate Check-in (Optional)</label>
    <input
      id="med-custom-date"
      type="datetime-local"
      bind:value={customDate}
      class="date-input"
      aria-label="Optional backdating timestamp for medication check-in"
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
      onclick={handleLogAdherence}
      aria-label="Save medication check-in"
    >
      {submitting ? 'Saving...' : 'Record Check-in'}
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
    color: var(--accent-pink, #fd7da6);
  }
  .source-pill {
    font-size: 10px;
    padding: 2px 6px;
    border-radius: var(--radius-pill, 9999px);
    background: var(--surface-high, #2a2b3c);
    color: var(--text-muted, #a6a3b8);
    font-family: var(--font-mono, monospace);
  }
  .anti-guilt-badge {
    font-size: 10px;
    font-weight: 600;
    padding: 2px 8px;
    border-radius: var(--radius-pill, 9999px);
    background: rgba(253, 125, 166, 0.15);
    color: var(--accent-pink, #fd7da6);
    border: 1px solid var(--accent-pink, #fd7da6);
  }
  .selection-group, .input-group, .decision-group {
    display: flex;
    flex-direction: column;
    gap: 4px;
  }
  .field-label {
    font-size: 11px;
    color: var(--text-secondary, #c7c4d5);
  }
  .sub-hint {
    font-size: 10px;
    color: var(--text-muted, #a6a3b8);
  }
  .select-input, .text-input, .date-input {
    background: var(--surface-lowest, #0e0f18);
    border: 1px solid var(--border-subtle, #2a2b3c);
    border-radius: var(--radius-sm, 6px);
    padding: 8px 10px;
    color: var(--text-primary, #e4e1ee);
    font-size: 12px;
  }
  .select-input:focus-visible, .text-input:focus-visible, .date-input:focus-visible {
    outline: 2px solid var(--accent-pink, #fd7da6);
    outline-offset: 1px;
  }
  .toggle-buttons {
    display: flex;
    gap: 8px;
    margin-top: 4px;
  }
  .btn-toggle {
    flex: 1;
    min-height: 40px;
    background: var(--surface-lowest, #0e0f18);
    border: 1px solid var(--border-subtle, #2a2b3c);
    border-radius: var(--radius-sm, 6px);
    color: var(--text-secondary, #c7c4d5);
    font-size: 12px;
    font-weight: 500;
    cursor: pointer;
    transition: all 0.15s ease;
  }
  .btn-toggle.active-yes {
    background: rgba(117, 190, 255, 0.2);
    border-color: var(--accent-blue, #75beff);
    color: var(--accent-blue, #75beff);
    font-weight: 600;
  }
  .btn-toggle.active-no {
    background: rgba(174, 137, 255, 0.2);
    border-color: var(--accent-lavender, #ae89ff);
    color: var(--accent-lavender, #ae89ff);
    font-weight: 600;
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
    background: var(--accent-pink, #fd7da6);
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
