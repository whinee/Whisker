<script lang="ts">
  import { onMount } from "svelte";

  interface SupervisorStatus {
    cognitive_mode: string;
    active_cards_count: number;
    blocked_cards_count: number;
    open_bubbled_queries_count: number;
  }

  interface EvaluateOption {
    label: string;
    description: string;
  }

  interface EvaluateResponse {
    action: string;
    query: {
      query_id: string;
      root_problem: string;
      status: string;
      options: EvaluateOption[];
    } | null;
  }

  let status = $state<SupervisorStatus | null>(null);
  let loading = $state(true);
  let error = $state<string | null>(null);
  let autoRefresh = $state(false);
  let refreshTimer: ReturnType<typeof setInterval> | null = null;

  // Evaluation Form State
  let evalCardId = $state("card-ui-eval");
  let evalProblem = $state("Ambiguity in database synchronization model");
  let evalUncertainty = $state(0.75);
  let evalAgent = $state("claude-worker");
  let evalThought = $state("Alembic schema version mismatch detected between nodes");
  let evalOption1 = $state({ label: "Migrate Head", description: "Apply all pending Alembic migrations" });
  let evalOption2 = $state({ label: "Revert Revision", description: "Roll back to last verified snapshot" });

  let evalLoading = $state(false);
  let evalResult = $state<EvaluateResponse | null>(null);
  let evalError = $state<string | null>(null);

  async function fetchStatus() {
    loading = true;
    error = null;
    try {
      const res = await fetch("/api/v1/work/supervisor/status");
      if (!res.ok) {
        throw new Error(`HTTP ${res.status}: ${res.statusText}`);
      }
      status = await res.json();
    } catch (err: any) {
      error = err.message || "Failed to reach Whisker supervisor API";
    } finally {
      loading = false;
    }
  }

  async function setCognitiveMode(mode: string) {
    try {
      const res = await fetch("/api/v1/work/supervisor/mode", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ mode })
      });
      if (!res.ok) {
        throw new Error(`Failed to update mode: HTTP ${res.status}`);
      }
      status = await res.json();
    } catch (err: any) {
      error = err.message;
    }
  }

  async function submitEvaluation(e: Event) {
    e.preventDefault();
    evalLoading = true;
    evalError = null;
    evalResult = null;
    try {
      const payload = {
        card_id: evalCardId,
        root_problem: evalProblem,
        uncertainty: Number(evalUncertainty),
        appeal_agent: evalAgent,
        appeal_thought: { rationale: evalThought, timestamp: new Date().toISOString() },
        options: [evalOption1, evalOption2].filter((o) => o.label.trim().length > 0)
      };

      const res = await fetch("/api/v1/work/supervisor/evaluate", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(payload)
      });

      if (!res.ok) {
        throw new Error(`Evaluation failed: HTTP ${res.status}`);
      }
      evalResult = await res.json();
      await fetchStatus();
    } catch (err: any) {
      evalError = err.message || "Failed to submit evaluation";
    } finally {
      evalLoading = false;
    }
  }

  function toggleAutoRefresh() {
    autoRefresh = !autoRefresh;
    if (autoRefresh) {
      refreshTimer = setInterval(fetchStatus, 5000);
    } else if (refreshTimer) {
      clearInterval(refreshTimer);
      refreshTimer = null;
    }
  }

  onMount(() => {
    fetchStatus();
    return () => {
      if (refreshTimer) clearInterval(refreshTimer);
    };
  });
</script>

<svelte:head>
  <title>Oficina Supervisor Dashboard | Whisker</title>
</svelte:head>

<main class="max-w-6xl w-full mx-auto p-4 sm:p-6 lg:p-8 flex flex-col gap-6">
  <!-- Top Navigation Bar -->
  <header class="flex flex-col sm:flex-row justify-between items-start sm:items-center gap-4 bg-[#222436] p-4 rounded-xl border border-[#353648]">
    <div class="flex items-center gap-3">
      <div class="w-10 h-10 rounded-lg bg-[#ae89ff]/20 border border-[#ae89ff] flex items-center justify-center font-bold text-[#ae89ff] text-xl">
        W
      </div>
      <div>
        <h1 class="text-xl font-bold tracking-tight text-[#e4e1ee]">Oficina Supervisor</h1>
        <p class="text-xs text-[#8f8c9d]">Cognitive Task Orchestration & Ambiguity Evaluator</p>
      </div>
    </div>

    <!-- Mode Selector & Controls -->
    <div class="flex flex-wrap items-center gap-2">
      <span class="text-xs text-[#8f8c9d] mr-1">Cognitive Mode:</span>
      <button
        type="button"
        onclick={() => setCognitiveMode("low_energy")}
        class="px-3 py-1.5 text-xs rounded-lg font-medium transition-colors border {status?.cognitive_mode === 'low_energy' ? 'bg-[#75beff] text-[#003256] border-[#75beff]' : 'bg-[#191a28] text-[#8f8c9d] border-[#353648] hover:text-[#e4e1ee]'}"
      >
        Low Energy
      </button>
      <button
        type="button"
        onclick={() => setCognitiveMode("steady")}
        class="px-3 py-1.5 text-xs rounded-lg font-medium transition-colors border {status?.cognitive_mode === 'steady' ? 'bg-[#ae89ff] text-[#2a0068] border-[#ae89ff]' : 'bg-[#191a28] text-[#8f8c9d] border-[#353648] hover:text-[#e4e1ee]'}"
      >
        Steady
      </button>
      <button
        type="button"
        onclick={() => setCognitiveMode("high_dopamine")}
        class="px-3 py-1.5 text-xs rounded-lg font-medium transition-colors border {status?.cognitive_mode === 'high_dopamine' ? 'bg-[#fd7da6] text-[#5c002f] border-[#fd7da6]' : 'bg-[#191a28] text-[#8f8c9d] border-[#353648] hover:text-[#e4e1ee]'}"
      >
        High Dopamine
      </button>
      <button
        type="button"
        onclick={fetchStatus}
        class="ml-2 px-3 py-1.5 text-xs rounded-lg bg-[#2a2b3c] text-[#e4e1ee] border border-[#353648] hover:bg-[#353648] transition-colors"
        aria-label="Refresh supervisor status"
      >
        Refresh
      </button>
      <button
        type="button"
        onclick={toggleAutoRefresh}
        class="px-3 py-1.5 text-xs rounded-lg border transition-colors {autoRefresh ? 'bg-[#ae89ff]/20 text-[#ae89ff] border-[#ae89ff]' : 'bg-[#191a28] text-[#8f8c9d] border-[#353648]'}"
      >
        Auto: {autoRefresh ? "ON" : "OFF"}
      </button>
    </div>
  </header>

  <!-- Error State Banner -->
  {#if error}
    <div class="bg-[#93000a]/20 border border-[#ffb4ab] text-[#ffdad6] p-4 rounded-xl flex items-center justify-between gap-4">
      <div class="flex items-center gap-3">
        <span class="font-bold">Error:</span>
        <span class="text-sm">{error}</span>
      </div>
      <button
        type="button"
        onclick={fetchStatus}
        class="px-3 py-1 text-xs rounded-md bg-[#ffb4ab] text-[#690005] font-semibold hover:bg-white"
      >
        Retry
      </button>
    </div>
  {/if}

  <!-- KPI Metric Cards Grid -->
  <section class="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4" aria-label="Supervisor KPI metrics">
    <!-- Active Cards -->
    <div class="bg-[#222436] p-5 rounded-xl border border-[#353648] flex flex-col gap-1">
      <span class="text-xs uppercase font-medium text-[#8f8c9d] tracking-wider">Active Cards</span>
      {#if loading && !status}
        <div class="h-8 w-16 bg-[#2a2b3c] animate-pulse rounded mt-1"></div>
      {:else}
        <span class="text-3xl font-extrabold text-[#ae89ff]">{status?.active_cards_count ?? 0}</span>
      {/if}
      <span class="text-xs text-[#8f8c9d] mt-1">Tasks in progress or triage</span>
    </div>

    <!-- Blocked Cards -->
    <div class="bg-[#222436] p-5 rounded-xl border border-[#353648] flex flex-col gap-1">
      <span class="text-xs uppercase font-medium text-[#8f8c9d] tracking-wider">Blocked Cards</span>
      {#if loading && !status}
        <div class="h-8 w-16 bg-[#2a2b3c] animate-pulse rounded mt-1"></div>
      {:else}
        <span class="text-3xl font-extrabold text-[#fd7da6]">{status?.blocked_cards_count ?? 0}</span>
      {/if}
      <span class="text-xs text-[#8f8c9d] mt-1">Dependency gate stalls</span>
    </div>

    <!-- Open Bubbled Queries -->
    <div class="bg-[#222436] p-5 rounded-xl border border-[#353648] flex flex-col gap-1">
      <span class="text-xs uppercase font-medium text-[#8f8c9d] tracking-wider">Bubbled Decisions</span>
      {#if loading && !status}
        <div class="h-8 w-16 bg-[#2a2b3c] animate-pulse rounded mt-1"></div>
      {:else}
        <span class="text-3xl font-extrabold text-[#75beff]">{status?.open_bubbled_queries_count ?? 0}</span>
      {/if}
      <span class="text-xs text-[#8f8c9d] mt-1">Awaiting human adjudication</span>
    </div>

    <!-- Current Cognitive Mode -->
    <div class="bg-[#222436] p-5 rounded-xl border border-[#353648] flex flex-col gap-1">
      <span class="text-xs uppercase font-medium text-[#8f8c9d] tracking-wider">Active Mode</span>
      {#if loading && !status}
        <div class="h-8 w-24 bg-[#2a2b3c] animate-pulse rounded mt-1"></div>
      {:else}
        <div class="flex items-center gap-2 mt-1">
          <span class="inline-block w-3 h-3 rounded-full {status?.cognitive_mode === 'low_energy' ? 'bg-[#75beff]' : status?.cognitive_mode === 'high_dopamine' ? 'bg-[#fd7da6]' : 'bg-[#ae89ff]'}"></span>
          <span class="text-lg font-bold capitalize text-[#e4e1ee]">{status?.cognitive_mode?.replace('_', ' ') ?? 'None'}</span>
        </div>
      {/if}
      <span class="text-xs text-[#8f8c9d] mt-1">Energy-adaptive DAG policy</span>
    </div>
  </section>

  <!-- Evaluation Form Section -->
  <section class="bg-[#222436] p-6 rounded-xl border border-[#353648] flex flex-col gap-5">
    <div class="border-b border-[#353648] pb-3">
      <h2 class="text-lg font-semibold text-[#e4e1ee]">Orchestrator Decision Evaluation</h2>
      <p class="text-xs text-[#8f8c9d] mt-0.5">Evaluate task uncertainty against the supervisor threshold to auto-resolve or bubble to human.</p>
    </div>

    <form onsubmit={submitEvaluation} class="flex flex-col gap-4">
      <div class="grid grid-cols-1 md:grid-cols-2 gap-4">
        <div class="flex flex-col gap-1.5">
          <label for="card-id-input" class="text-xs font-medium text-[#8f8c9d]">Card ID</label>
          <input
            id="card-id-input"
            type="text"
            bind:value={evalCardId}
            required
            class="px-3 py-2 rounded-lg bg-[#191a28] border border-[#353648] text-sm text-[#e4e1ee] focus:border-[#ae89ff]"
          />
        </div>

        <div class="flex flex-col gap-1.5">
          <label for="agent-input" class="text-xs font-medium text-[#8f8c9d]">Requesting Agent</label>
          <input
            id="agent-input"
            type="text"
            bind:value={evalAgent}
            required
            class="px-3 py-2 rounded-lg bg-[#191a28] border border-[#353648] text-sm text-[#e4e1ee] focus:border-[#ae89ff]"
          />
        </div>
      </div>

      <div class="flex flex-col gap-1.5">
        <label for="problem-input" class="text-xs font-medium text-[#8f8c9d]">Root Problem Description</label>
        <input
          id="problem-input"
          type="text"
          bind:value={evalProblem}
          required
          class="px-3 py-2 rounded-lg bg-[#191a28] border border-[#353648] text-sm text-[#e4e1ee] focus:border-[#ae89ff]"
        />
      </div>

      <div class="flex flex-col gap-1.5">
        <div class="flex justify-between items-center">
          <label for="uncertainty-range" class="text-xs font-medium text-[#8f8c9d]">
            Uncertainty Score (Threshold: 0.25)
          </label>
          <span class="text-xs font-bold text-[#ae89ff]">{Number(evalUncertainty).toFixed(2)}</span>
        </div>
        <input
          id="uncertainty-range"
          type="range"
          min="0"
          max="1"
          step="0.05"
          bind:value={evalUncertainty}
          class="w-full accent-[#ae89ff] h-2 bg-[#191a28] rounded-lg appearance-none cursor-pointer"
        />
        <span class="text-[11px] text-[#8f8c9d]">
          {evalUncertainty >= 0.25 ? "⚠️ Will trigger human escalation (bubble)" : "✅ Below threshold: auto-approved"}
        </span>
      </div>

      <div class="flex flex-col gap-1.5">
        <label for="thought-input" class="text-xs font-medium text-[#8f8c9d]">Appeal Rationale / Thought</label>
        <textarea
          id="thought-input"
          bind:value={evalThought}
          rows="2"
          class="px-3 py-2 rounded-lg bg-[#191a28] border border-[#353648] text-sm text-[#e4e1ee] focus:border-[#ae89ff]"
        ></textarea>
      </div>

      <!-- Decision Options -->
      <div class="flex flex-col gap-3 mt-1">
        <span class="text-xs font-medium text-[#8f8c9d]">Suggested Resolution Options</span>
        <div class="grid grid-cols-1 md:grid-cols-2 gap-3">
          <div class="p-3 bg-[#191a28] rounded-lg border border-[#353648] flex flex-col gap-2">
            <input
              type="text"
              aria-label="Option 1 Label"
              bind:value={evalOption1.label}
              placeholder="Option 1 Label"
              class="px-2 py-1 bg-[#222436] rounded text-xs text-[#e4e1ee] border border-[#353648]"
            />
            <input
              type="text"
              aria-label="Option 1 Description"
              bind:value={evalOption1.description}
              placeholder="Option 1 Description"
              class="px-2 py-1 bg-[#222436] rounded text-xs text-[#8f8c9d] border border-[#353648]"
            />
          </div>
          <div class="p-3 bg-[#191a28] rounded-lg border border-[#353648] flex flex-col gap-2">
            <input
              type="text"
              aria-label="Option 2 Label"
              bind:value={evalOption2.label}
              placeholder="Option 2 Label"
              class="px-2 py-1 bg-[#222436] rounded text-xs text-[#e4e1ee] border border-[#353648]"
            />
            <input
              type="text"
              aria-label="Option 2 Description"
              bind:value={evalOption2.description}
              placeholder="Option 2 Description"
              class="px-2 py-1 bg-[#222436] rounded text-xs text-[#8f8c9d] border border-[#353648]"
            />
          </div>
        </div>
      </div>

      <div class="flex items-center justify-end gap-3 pt-2">
        <button
          type="submit"
          disabled={evalLoading}
          class="px-5 py-2.5 rounded-lg font-semibold text-sm bg-[#ae89ff] text-[#2a0068] hover:bg-[#ae89ff]/90 disabled:opacity-50 transition-colors"
        >
          {evalLoading ? "Evaluating..." : "Evaluate Decision"}
        </button>
      </div>
    </form>

    <!-- Evaluation Output Display -->
    {#if evalError}
      <div class="p-3 bg-[#93000a]/20 border border-[#ffb4ab] text-[#ffdad6] text-xs rounded-lg">
        {evalError}
      </div>
    {/if}

    {#if evalResult}
      <div class="p-4 bg-[#191a28] rounded-lg border border-[#ae89ff] flex flex-col gap-2">
        <div class="flex items-center justify-between">
          <span class="text-xs uppercase font-bold text-[#ae89ff]">Evaluation Outcome: {evalResult.action.toUpperCase()}</span>
          <span class="text-xs px-2 py-0.5 rounded bg-[#ae89ff]/20 text-[#ae89ff]">
            {evalResult.action === "bubble" ? "Escalated to Operator" : "Proceeded Deterministically"}
          </span>
        </div>
        {#if evalResult.query}
          <div class="text-xs text-[#8f8c9d] flex flex-col gap-1 mt-1">
            <div><strong class="text-[#e4e1ee]">Query ID:</strong> {evalResult.query.query_id}</div>
            <div><strong class="text-[#e4e1ee]">Problem:</strong> {evalResult.query.root_problem}</div>
            <div><strong class="text-[#e4e1ee]">Status:</strong> {evalResult.query.status}</div>
          </div>
        {/if}
      </div>
    {/if}
  </section>
</main>
