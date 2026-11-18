<script lang="ts">
  /**
   * MoodLogCard.svelte: Low-friction 2D circumplex mood logger (Russell circumplex model).
   * Enforces strict anti-guilt rules: zero streak tracking, neutral empty states, no shame copy, and backdating support.
   */
  interface Props {
    onLogged?: (log: any) => void;
  }

  let { onLogged }: Props = $props();

  let valence = $state(0.0);
  let arousal = $state(0.0);
  let note = $state('');
  let customDate = $state('');
  let submitting = $state(false);
  let feedback = $state<{ type: 'neutral' | 'error'; message: string } | null>(null);

  // Prohibited guilt terms strictly rejected in client copy
  const PROHIBITED_TERMS = ['streak', 'streaks', 'consecutive', 'you missed', 'missed days', 'shame', 'failure', 'broken streak', 'unproductive', 'bad habit', 'penalty'];

  let matchedEmotion = $derived.by(() => {
    // Quick reference circumplex coordinates (-1.0 to 1.0)
    const emotions: [string, number, number][] = [
      ['calm', 0.4, -0.5], ['serene', 0.5, -0.6], ['relaxed', 0.5, -0.4], ['content', 0.6, -0.3],
      ['happy', 0.7, 0.1], ['excited', 0.7, 0.7], ['energized', 0.6, 0.7], ['motivated', 0.5, 0.6],
      ['neutral', 0.0, 0.0], ['tired', -0.4, -0.8], ['sad', -0.6, -0.4], ['anxious', -0.6, 0.5],
      ['stressed', -0.7, 0.6], ['distressed', -0.7, 0.0], ['exhausted', -0.4, -0.8]
    ];
    let best = 'neutral';
    let minD = 999;
    for (const [name, ev, ea] of emotions) {
      const d = Math.hypot(ev - valence, ea - arousal);
      if (d < minD) {
        minD = d;
        best = name;
      }
    }
    return minD <= 0.6 ? best : 'custom coordinate';
  });

  async function handleLogMood() {
    const lowerNote = note.toLowerCase();
    for (const term of PROHIBITED_TERMS) {
      if (lowerNote.includes(term)) {
        feedback = { type: 'error', message: `Anti-guilt rule: notes must not contain streak or shame indicator '${term}'` };
        return;
      }
    }

    submitting = true;
    feedback = null;
    try {
      const payload: Record<string, any> = {
        valence: Number(valence),
        arousal: Number(arousal),
        note: note.trim(),
      };
      if (customDate) {
        payload.timestamp = new Date(customDate).toISOString();
      }

      let resData;
      if (typeof window !== 'undefined' && (window as any).whiskerDesktop?.api?.clinical?.addMood) {
        resData = await (window as any).whiskerDesktop.api.clinical.addMood(payload);
      } else {
        const res = await fetch('/api/v1/clinical/moods', {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify(payload),
        });
        if (!res.ok) {
          const err = await res.json().catch(() => ({ detail: 'Failed to record mood' }));
          throw new Error(err.detail || 'Failed to record mood');
        }
        resData = await res.json();
      }

      feedback = { type: 'neutral', message: `Mood recorded (${matchedEmotion}) without streak pressure.` };
      note = '';
      customDate = '';
      if (onLogged) onLogged(resData);
    } catch (e: any) {
      feedback = { type: 'error', message: e.message || 'Error saving mood entry' };
    } finally {
      submitting = false;
    }
  }
</script>

<div class="clinical-card mood-card">
  <div class="card-header">
    <div class="title-row">
      <span class="card-title">2D Circumplex Mood Log</span>
      <span class="pill source-pill">[Source: mood_logs]</span>
    </div>
    <div class="anti-guilt-badge" title="Zero streak pressure, no absence penalties, neutral empty states">Zero-Streak UX</div>
  </div>

  <div class="coordinates-display" aria-live="polite">
    <span class="coord-label">Valence: <strong>{valence >= 0 ? `+${valence.toFixed(2)}` : valence.toFixed(2)}</strong> ({valence < -0.2 ? 'Unpleasant' : valence > 0.2 ? 'Pleasant' : 'Neutral'})</span>
    <span class="coord-label">Arousal: <strong>{arousal >= 0 ? `+${arousal.toFixed(2)}` : arousal.toFixed(2)}</strong> ({arousal < -0.2 ? 'Low Energy' : arousal > 0.2 ? 'High Activation' : 'Moderate'})</span>
    <span class="pill matched-emotion-pill">{matchedEmotion}</span>
  </div>

  <div class="slider-group">
    <label for="valence-slider" class="slider-label">
      <span>Valence (Pleasantness)</span>
      <span class="sub-label">-1.0 (unpleasant) to +1.0 (pleasant)</span>
    </label>
    <input
      id="valence-slider"
      type="range"
      min="-1.0"
      max="1.0"
      step="0.05"
      bind:value={valence}
      class="range-slider"
      aria-label="Valence pleasantness slider from minus one to plus one"
    />
  </div>

  <div class="slider-group">
    <label for="arousal-slider" class="slider-label">
      <span>Arousal (Activation)</span>
      <span class="sub-label">-1.0 (calm/low activation) to +1.0 (high energy/activation)</span>
    </label>
    <input
      id="arousal-slider"
      type="range"
      min="-1.0"
      max="1.0"
      step="0.05"
      bind:value={arousal}
      class="range-slider"
      aria-label="Arousal activation slider from minus one to plus one"
    />
  </div>

  <div class="input-group">
    <label for="mood-note-input" class="field-label">Optional Context / Observation</label>
    <input
      id="mood-note-input"
      type="text"
      placeholder="What's on your mind? (no pressure to write)"
      bind:value={note}
      class="text-input"
    />
  </div>

  <div class="input-group backdate-group">
    <label for="mood-custom-date" class="field-label">Backdate Entry (Optional, no penalty)</label>
    <input
      id="mood-custom-date"
      type="datetime-local"
      bind:value={customDate}
      class="date-input"
      aria-label="Optional backdating timestamp for mood log"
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
      onclick={handleLogMood}
      aria-label="Log current mood without streak tracking"
    >
      {submitting ? 'Recording...' : 'Record Mood Point'}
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
    color: var(--accent-lavender, #ae89ff);
  }
  .source-pill {
    font-size: 10px;
    padding: 2px 6px;
    border-radius: var(--radius-pill, 9999px);
    background: var(--surface-high, #2a2b3c);
    color: var(--text-muted, #8f8c9d);
    font-family: var(--font-mono, monospace);
  }
  .anti-guilt-badge {
    font-size: 10px;
    font-weight: 600;
    padding: 2px 8px;
    border-radius: var(--radius-pill, 9999px);
    background: rgba(174, 137, 255, 0.15);
    color: var(--accent-lavender, #ae89ff);
    border: 1px solid var(--accent-lavender, #ae89ff);
  }
  .coordinates-display {
    display: flex;
    align-items: center;
    gap: 12px;
    font-size: 12px;
    background: var(--surface-low, #161724);
    padding: 8px 12px;
    border-radius: var(--radius-sm, 6px);
  }
  .matched-emotion-pill {
    margin-left: auto;
    font-size: 11px;
    text-transform: capitalize;
    color: var(--accent-pink, #fd7da6);
    background: rgba(253, 125, 166, 0.15);
    padding: 2px 8px;
    border-radius: var(--radius-pill, 9999px);
  }
  .slider-group {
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
    font-size: 10px;
    color: var(--text-muted, #8f8c9d);
  }
  .range-slider {
    width: 100%;
    accent-color: var(--accent-lavender, #ae89ff);
    cursor: pointer;
  }
  .input-group {
    display: flex;
    flex-direction: column;
    gap: 4px;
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
    outline: 2px solid var(--accent-lavender, #ae89ff);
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
    background: var(--accent-lavender, #ae89ff);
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
