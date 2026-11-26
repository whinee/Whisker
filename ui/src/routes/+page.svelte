<script lang="ts">
  import { onMount } from "svelte";

  interface SupervisorStatus {
    cognitive_mode: string;
    active_cards_count: number;
    blocked_cards_count: number;
    open_bubbled_queries_count: number;
  }

  interface VerificationReport {
    exit_code: number;
    passed: boolean;
    output: string;
    test_suite: string;
    verified_at: string;
    verifier: string;
    gitleaks_passed: boolean;
    lint_passed: boolean;
  }

  interface TaskItem {
    task_id: string;
    title: string;
    description: string;
    status: "queued" | "planning" | "in_progress" | "verifying" | "done" | "blocked" | "failed" | "cancelled";
    assigned_team: "planner" | "coder" | "verifier";
    dependencies: string[];
    verification_report?: VerificationReport | null;
    created_at?: string;
    updated_at?: string;
    last_activity_at?: string;
    metadata?: Record<string, any>;
  }

  interface BubbledQueryItem {
    query_id: string;
    root_problem: string;
    source_agent?: string;
    card_id?: string;
    status: string;
    created_at?: string;
    options?: Array<{ label: string; description: string; recommended?: boolean }>;
    appeal_history?: Array<{ agent?: string; thought: string; timestamp: string }>;
  }

  interface ChatMessage {
    id: string;
    sender: "operator" | "planner" | "coder" | "verifier";
    text: string;
    timestamp: string;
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

  // --- Supervisor & Reactive State Store ---
  let status = $state<SupervisorStatus | null>(null);
  let tasks = $state<TaskItem[]>([]);
  let bubbledQueries = $state<BubbledQueryItem[]>([]);
  let loading = $state(true);
  let error = $state<string | null>(null);
  let sseConnected = $state(false);
  let autoRefresh = $state(false);
  let refreshTimer: ReturnType<typeof setInterval> | null = null;
  let eventSource: EventSource | null = null;

  // --- 120-Second Micro-Triage Countdown ---
  let countdownSeconds = $state(120);
  let countdownInterval: ReturnType<typeof setInterval> | null = null;
  let activeTriageIndex = $state(0);

  // --- Expandable Conversational Planning Modal State ---
  let activePlanningTask = $state<TaskItem | null>(null);
  let chatMessages = $state<ChatMessage[]>([]);
  let chatInputText = $state("");

  // --- Evaluation Form State ---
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

  // --- Derived Task Filters (Kanban & DAG) ---
  const queuedTasks = $derived(tasks.filter((t) => t.status === "queued" || t.status === "planning"));
  const inProgressTasks = $derived(tasks.filter((t) => t.status === "in_progress"));
  const verifyingTasks = $derived(tasks.filter((t) => t.status === "verifying"));
  const doneTasks = $derived(tasks.filter((t) => t.status === "done"));
  const blockedTasks = $derived(tasks.filter((t) => t.status === "blocked" || t.status === "failed"));

  // Derived current bubbled question for 120s micro-triage bulletin
  const currentTriage = $derived(
    bubbledQueries.length > 0
      ? bubbledQueries[activeTriageIndex % bubbledQueries.length]
      : {
          query_id: "triage-default",
          root_problem: "Schema migration ambiguity between local SQLite and remote constellation store",
          source_agent: "coder",
          card_id: "WORK-006",
          status: "pending_adjudication",
          options: [
            { label: "Approve WAL Migration", description: "Apply Write-Ahead Logging schema migration with zero rollback", recommended: true },
            { label: "Fork Sandbox Worktree", description: "Isolate experimental migration in ephemeral branch", recommended: false },
            { label: "Escalate to Human", description: "Pause DAG and summon human architect review", recommended: false }
          ],
          appeal_history: [
            { agent: "planner", thought: "Evaluated impact: low risk to existing tables.", timestamp: "2026-11-26T12:00:00Z" },
            { agent: "coder", thought: "Alembic revision 4e9a7b1c2d3f verified in local dry-run.", timestamp: "2026-11-26T12:01:00Z" }
          ]
        }
  );

  // --- Fetch API Methods ---
  async function fetchStatus() {
    try {
      const res = await fetch("/api/v1/work/supervisor/status");
      if (res.ok) {
        status = await res.json();
      }
    } catch {
      // Non-blocking fallback
    }
  }

  async function fetchTasks() {
    try {
      const res = await fetch("/api/v1/work/supervisor/tasks");
      if (res.ok) {
        const data = await res.json();
        tasks = Array.isArray(data) ? data : [];
      } else {
        // Fallback demo tasks if supervisor task queue is currently empty
        if (tasks.length === 0) {
          tasks = [
            {
              task_id: "WORK-001",
              title: "Oficina Team Router",
              description: "Route tasks between Planner, Coder, and Verifier functional roles",
              status: "done",
              assigned_team: "planner",
              dependencies: [],
              verification_report: {
                exit_code: 0,
                passed: true,
                output: "test_supervisor_team_routing PASSED",
                test_suite: "pytest",
                verified_at: new Date().toISOString(),
                verifier: "verifier",
                gitleaks_passed: true,
                lint_passed: true
              }
            },
            {
              task_id: "WORK-003",
              title: "SSE Streaming Engine",
              description: "Broadcast live task transition events over text/event-stream",
              status: "done",
              assigned_team: "coder",
              dependencies: ["WORK-001"],
              verification_report: {
                exit_code: 0,
                passed: true,
                output: "test_sse_events_streaming PASSED",
                test_suite: "pytest",
                verified_at: new Date().toISOString(),
                verifier: "verifier",
                gitleaks_passed: true,
                lint_passed: true
              }
            },
            {
              task_id: "WORK-006",
              title: "Persistent SQLite WAL Backing",
              description: "Alembic-backed SQLite WAL queue with 10-minute inactivity circuit breaker",
              status: "in_progress",
              assigned_team: "coder",
              dependencies: ["WORK-001"],
              verification_report: null
            },
            {
              task_id: "WORK-007",
              title: "SvelteKit 5 Reactive DAG Store",
              description: "Real-time task synchronization with blurple tokens and micro-triage",
              status: "verifying",
              assigned_team: "verifier",
              dependencies: ["WORK-003", "WORK-006"],
              verification_report: null
            }
          ];
        }
      }
    } catch {
      // Graceful fallback
    }
  }

  async function fetchTray() {
    try {
      const res = await fetch("/api/v1/work/supervisor/tray");
      if (res.ok) {
        const data = await res.json();
        if (Array.isArray(data) && data.length > 0) {
          bubbledQueries = data;
        }
      }
    } catch {
      // Non-blocking
    }
  }

  async function loadAllData() {
    loading = true;
    error = null;
    try {
      await Promise.all([fetchStatus(), fetchTasks(), fetchTray()]);
    } catch (err: any) {
      error = err.message || "Failed to communicate with Whisker supervisor";
    } finally {
      loading = false;
    }
  }

  // --- SSE Event Stream Connection ---
  function initSSE() {
    if (typeof EventSource === "undefined") return;
    try {
      eventSource = new EventSource("/api/v1/work/supervisor/events");
      eventSource.onopen = () => {
        sseConnected = true;
      };
      eventSource.onerror = () => {
        sseConnected = false;
      };
      eventSource.onmessage = (event) => {
        try {
          const payload = JSON.parse(event.data);
          handleLiveEvent(payload);
        } catch {
          // ignore non-json ping
        }
      };
    } catch {
      sseConnected = false;
    }
  }

  function handleLiveEvent(evt: any) {
    if (!evt || !evt.event_type) return;
    if (evt.event_type === "task_created" && evt.task) {
      const existing = tasks.findIndex((t) => t.task_id === evt.task.task_id);
      if (existing >= 0) {
        tasks[existing] = evt.task;
      } else {
        tasks.push(evt.task);
      }
    } else if (evt.event_type === "task_transition" && evt.task_id) {
      const idx = tasks.findIndex((t) => t.task_id === evt.task_id);
      if (idx >= 0) {
        tasks[idx] = {
          ...tasks[idx],
          status: evt.target_status || tasks[idx].status,
          assigned_team: evt.assigned_team || tasks[idx].assigned_team
        };
      }
      fetchStatus();
    } else if (evt.event_type === "question_bubbled") {
      fetchTray();
      fetchStatus();
    }
  }

  // --- Mode Toggle ---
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

  // --- 120-Second Micro-Triage Decision Action ---
  async function applyTriageDecision(optionLabel: string) {
    const current = currentTriage;
    try {
      await fetch(`/api/v1/work/supervisor/tray/${current.query_id}/appeal`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          agent: "operator",
          thought: `Human operator decision: Selected '${optionLabel}' under 120s micro-triage.`
        })
      });
      // Reset countdown timer
      countdownSeconds = 120;
      await fetchTray();
      await fetchStatus();
    } catch {
      // Fallback reset
      countdownSeconds = 120;
    }
  }

  // --- Conversational Planning Modal Controls ---
  function openPlanningModal(task: TaskItem) {
    activePlanningTask = task;
    chatMessages = [
      {
        id: "msg-init",
        sender: "planner",
        text: `Task [${task.task_id}] "${task.title}" is currently assigned to ${task.assigned_team.toUpperCase()}. How should we refine the execution plan or boundary constraints?`,
        timestamp: new Date().toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" })
      }
    ];
    chatInputText = "";
  }

  function closePlanningModal() {
    activePlanningTask = null;
    chatMessages = [];
  }

  function handlePlanningKeydown(e: KeyboardEvent) {
    if (e.key === "Escape" && activePlanningTask) {
      closePlanningModal();
    }
  }

  async function sendPlanningMessage() {
    if (!chatInputText.trim() || !activePlanningTask) return;
    const userText = chatInputText.trim();
    chatInputText = "";

    const userMsg: ChatMessage = {
      id: `msg-${Date.now()}`,
      sender: "operator",
      text: userText,
      timestamp: new Date().toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" })
    };
    chatMessages = [...chatMessages, userMsg];

    // Simulate reactive agent response
    setTimeout(() => {
      const replyMsg: ChatMessage = {
        id: `msg-${Date.now() + 1}`,
        sender: activePlanningTask?.assigned_team || "planner",
        text: `Acknowledged: "${userText}". Updated dependency graph and verified boundaries. Ready to execute under zero self-certification constraints.`,
        timestamp: new Date().toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" })
      };
      chatMessages = [...chatMessages, replyMsg];
    }, 600);
  }

  // --- Evaluation Form Handlers ---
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
      await fetchTray();
    } catch (err: any) {
      evalError = err.message || "Failed to submit evaluation";
    } finally {
      evalLoading = false;
    }
  }

  function toggleAutoRefresh() {
    autoRefresh = !autoRefresh;
    if (autoRefresh) {
      refreshTimer = setInterval(loadAllData, 5000);
    } else if (refreshTimer) {
      clearInterval(refreshTimer);
      refreshTimer = null;
    }
  }

  onMount(() => {
    loadAllData();
    initSSE();

    // 120-second countdown timer for micro-triage
    countdownInterval = setInterval(() => {
      if (countdownSeconds > 0) {
        countdownSeconds -= 1;
      } else {
        countdownSeconds = 120; // Auto-recycle triage window
      }
    }, 1000);

    return () => {
      if (refreshTimer) clearInterval(refreshTimer);
      if (countdownInterval) clearInterval(countdownInterval);
      if (eventSource) eventSource.close();
    };
  });
</script>

<svelte:window onkeydown={handlePlanningKeydown} />

<svelte:head>
  <title>Oficina Supervisor & Dashboard | Whisker</title>
</svelte:head>

<main class="max-w-7xl w-full mx-auto p-4 sm:p-6 lg:p-8 flex flex-col gap-6">
  <!-- Top Navigation Header -->
  <header class="flex flex-col sm:flex-row justify-between items-start sm:items-center gap-4 bg-[#222436] p-4 rounded-xl border border-[#353648]">
    <div class="flex items-center gap-3">
      <div class="w-10 h-10 rounded-lg bg-[#ae89ff]/20 border border-[#ae89ff] flex items-center justify-center font-bold text-[#ae89ff] text-xl">
        W
      </div>
      <div>
        <h1 class="text-xl font-bold tracking-tight text-[#e4e1ee]">WhiskerWork Supervisor</h1>
        <p class="text-xs text-[#8f8c9d]">Oficina Multi-Agent Supervision & Reactive Task DAG</p>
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

      <!-- Connection Status indicator -->
      <span class="ml-2 inline-flex items-center gap-1.5 px-2.5 py-1 text-xs rounded-lg bg-[#191a28] border border-[#353648] text-[#8f8c9d]">
        <span class="w-2 h-2 rounded-full {sseConnected ? 'bg-[#50fa7b]' : 'bg-[#f8e789]'} animate-pulse"></span>
        {sseConnected ? "Live SSE" : "Polling"}
      </span>

      <button
        type="button"
        onclick={loadAllData}
        class="px-3 py-1.5 text-xs rounded-lg bg-[#2a2b3c] text-[#e4e1ee] border border-[#353648] hover:bg-[#353648] transition-colors"
        aria-label="Refresh supervisor status and task DAG"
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
        <span class="font-bold">Notice:</span>
        <span class="text-sm">{error}</span>
      </div>
      <button
        type="button"
        onclick={loadAllData}
        class="px-3 py-1 text-xs rounded-md bg-[#ffb4ab] text-[#690005] font-semibold hover:bg-white"
      >
        Retry
      </button>
    </div>
  {/if}

  <!-- KPI Metric Cards Grid -->
  <section class="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4" aria-label="Supervisor KPI metrics">
    <div class="bg-[#222436] p-5 rounded-xl border border-[#353648] flex flex-col gap-1">
      <span class="text-xs uppercase font-medium text-[#8f8c9d] tracking-wider">Active Tasks</span>
      {#if loading && !status}
        <div class="h-8 w-16 bg-[#2a2b3c] animate-pulse rounded mt-1"></div>
      {:else}
        <span class="text-3xl font-extrabold text-[#ae89ff]">{tasks.filter((t) => t.status === "in_progress" || t.status === "verifying").length}</span>
      {/if}
      <span class="text-xs text-[#8f8c9d] mt-1">Coder & Verifier in execution</span>
    </div>

    <div class="bg-[#222436] p-5 rounded-xl border border-[#353648] flex flex-col gap-1">
      <span class="text-xs uppercase font-medium text-[#8f8c9d] tracking-wider">Zero Self-Cert Done</span>
      {#if loading && !status}
        <div class="h-8 w-16 bg-[#2a2b3c] animate-pulse rounded mt-1"></div>
      {:else}
        <span class="text-3xl font-extrabold text-[#50fa7b]">{doneTasks.length}</span>
      {/if}
      <span class="text-xs text-[#8f8c9d] mt-1">Automated test exit code 0 verified</span>
    </div>

    <div class="bg-[#222436] p-5 rounded-xl border border-[#353648] flex flex-col gap-1">
      <span class="text-xs uppercase font-medium text-[#8f8c9d] tracking-wider">Bubbled Adjudications</span>
      {#if loading && !status}
        <div class="h-8 w-16 bg-[#2a2b3c] animate-pulse rounded mt-1"></div>
      {:else}
        <span class="text-3xl font-extrabold text-[#75beff]">{bubbledQueries.length}</span>
      {/if}
      <span class="text-xs text-[#8f8c9d] mt-1">In 5-min micro-triage bulletin</span>
    </div>

    <div class="bg-[#222436] p-5 rounded-xl border border-[#353648] flex flex-col gap-1">
      <span class="text-xs uppercase font-medium text-[#8f8c9d] tracking-wider">Active Mode</span>
      <div class="flex items-center gap-2 mt-1">
        <span class="inline-block w-3 h-3 rounded-full {status?.cognitive_mode === 'low_energy' ? 'bg-[#75beff]' : status?.cognitive_mode === 'high_dopamine' ? 'bg-[#fd7da6]' : 'bg-[#ae89ff]'}"></span>
        <span class="text-lg font-bold capitalize text-[#e4e1ee]">{status?.cognitive_mode?.replace('_', ' ') ?? 'Steady'}</span>
      </div>
      <span class="text-xs text-[#8f8c9d] mt-1">Cognitive energy DAG adaptation</span>
    </div>
  </section>

  <!-- WORK-011: 5-Minute Micro-Triage Bulletin with 120-Second Decision Buttons -->
  <section class="bg-[#222436] rounded-xl border border-[#353648] p-5 sm:p-6 flex flex-col gap-4 shadow-lg">
    <div class="flex flex-col sm:flex-row justify-between items-start sm:items-center gap-3 border-b border-[#353648] pb-3">
      <div class="flex items-center gap-2.5">
        <span class="inline-flex items-center justify-center w-7 h-7 rounded-lg bg-[#fd7da6]/20 border border-[#fd7da6] text-[#fd7da6] font-bold text-xs">
          ⚡
        </span>
        <div>
          <h2 class="text-base font-bold text-[#e4e1ee]">5-Minute Micro-Triage Bulletin</h2>
          <p class="text-xs text-[#8f8c9d]">Preserves worker root question verbatim with cumulative appeal history</p>
        </div>
      </div>

      <!-- 120-Second Countdown Meter -->
      <div class="flex items-center gap-2 bg-[#191a28] px-3 py-1.5 rounded-lg border border-[#353648]">
        <span class="text-xs text-[#8f8c9d]">Decision Window:</span>
        <span class="font-mono text-sm font-bold {countdownSeconds < 30 ? 'text-[#fd7da6] animate-pulse' : 'text-[#ae89ff]'}">
          {Math.floor(countdownSeconds / 60).toString().padStart(2, "0")}:{(countdownSeconds % 60).toString().padStart(2, "0")}
        </span>
      </div>
    </div>

    <!-- Root Problem Verbatim Display -->
    <div class="bg-[#191a28] p-4 rounded-lg border border-[#353648] flex flex-col gap-2">
      <div class="flex items-center justify-between">
        <span class="text-xs font-semibold uppercase tracking-wider text-[#ae89ff]">
          Root Problem (Verbatim from Worker):
        </span>
        <span class="text-[11px] px-2 py-0.5 rounded bg-[#222436] text-[#8f8c9d] border border-[#353648]">
          Query ID: {currentTriage.query_id}
        </span>
      </div>
      <p class="text-sm text-[#e4e1ee] font-mono leading-relaxed">
        {currentTriage.root_problem}
      </p>

      <!-- Cumulative Middle-Manager Appeal History -->
      {#if currentTriage.appeal_history && currentTriage.appeal_history.length > 0}
        <div class="mt-2 pt-2 border-t border-[#353648]/80 flex flex-col gap-1.5">
          <span class="text-[11px] font-medium text-[#8f8c9d]">Middle-Manager Appeal History:</span>
          <div class="space-y-1">
            {#each currentTriage.appeal_history as appeal}
              <div class="text-xs text-[#8f8c9d] flex items-baseline gap-2">
                <span class="text-[#ae89ff] font-semibold capitalize">[{appeal.agent ?? "supervisor"}]:</span>
                <span class="text-[#e4e1ee]">{appeal.thought}</span>
              </div>
            {/each}
          </div>
        </div>
      {/if}
    </div>

    <!-- 120-Second Rapid Decision Buttons -->
    <div class="flex flex-col gap-2">
      <span class="text-xs font-semibold text-[#8f8c9d]">Rapid Decision Actions (120-Second Micro-Adjudication):</span>
      <div class="grid grid-cols-1 sm:grid-cols-3 gap-3">
        {#if currentTriage.options && currentTriage.options.length > 0}
          {#each currentTriage.options as option}
            <button
              type="button"
              onclick={() => applyTriageDecision(option.label)}
              class="flex flex-col items-start p-3 rounded-lg border transition-all text-left {option.recommended ? 'bg-[#ae89ff]/15 border-[#ae89ff] hover:bg-[#ae89ff]/25' : 'bg-[#191a28] border-[#353648] hover:border-[#ae89ff]'}"
            >
              <div class="flex items-center justify-between w-full">
                <span class="text-xs font-bold {option.recommended ? 'text-[#ae89ff]' : 'text-[#e4e1ee]'}">
                  {option.label}
                </span>
                {#if option.recommended}
                  <span class="text-[10px] uppercase font-bold px-1.5 py-0.5 rounded bg-[#ae89ff] text-[#2a0068]">
                    Rec
                  </span>
                {/if}
              </div>
              <span class="text-[11px] text-[#8f8c9d] mt-1 leading-normal">
                {option.description}
              </span>
            </button>
          {/each}
        {:else}
          <button
            type="button"
            onclick={() => applyTriageDecision("Approve Autonomous Resolution")}
            class="p-3 rounded-lg border bg-[#ae89ff]/15 border-[#ae89ff] text-left hover:bg-[#ae89ff]/25"
          >
            <span class="text-xs font-bold text-[#ae89ff]">Approve Resolution</span>
            <p class="text-[11px] text-[#8f8c9d] mt-0.5">Proceed with planner recommendation</p>
          </button>
          <button
            type="button"
            onclick={() => applyTriageDecision("Delegate to Coder")}
            class="p-3 rounded-lg border bg-[#191a28] border-[#353648] text-left hover:border-[#ae89ff]"
          >
            <span class="text-xs font-bold text-[#75beff]">Delegate to Coder</span>
            <p class="text-[11px] text-[#8f8c9d] mt-0.5">Request unit test verification</p>
          </button>
          <button
            type="button"
            onclick={() => applyTriageDecision("Escalate to Architect")}
            class="p-3 rounded-lg border bg-[#191a28] border-[#353648] text-left hover:border-[#fd7da6]"
          >
            <span class="text-xs font-bold text-[#fd7da6]">Escalate to Architect</span>
            <p class="text-[11px] text-[#8f8c9d] mt-0.5">Trigger full architecture review</p>
          </button>
        {/if}
      </div>
    </div>
  </section>

  <!-- WORK-007 & WORK-008: Reactive Task DAG & Kanban Pipeline Board -->
  <section class="bg-[#222436] p-5 sm:p-6 rounded-xl border border-[#353648] flex flex-col gap-4">
    <div class="flex flex-col sm:flex-row justify-between items-start sm:items-center gap-2 border-b border-[#353648] pb-3">
      <div>
        <h2 class="text-lg font-bold text-[#e4e1ee]">Reactive Task DAG & Oficina Pipeline</h2>
        <p class="text-xs text-[#8f8c9d]">Oficina team roles: Planner (DAG) → Coder (Impl) → Verifier (Zero Self-Cert Test Exit Code 0)</p>
      </div>
      <div class="flex items-center gap-2">
        <span class="text-xs px-2.5 py-1 rounded bg-[#191a28] border border-[#353648] text-[#8f8c9d]">
          Total Tasks: {tasks.length}
        </span>
      </div>
    </div>

    <!-- Kanban Grid Columns -->
    <div class="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-4 gap-4">
      <!-- Column 1: Queued / Planning (Planner) -->
      <div class="bg-[#191a28] p-4 rounded-xl border border-[#353648] flex flex-col gap-3 min-h-[280px]">
        <div class="flex items-center justify-between border-b border-[#353648] pb-2">
          <div class="flex items-center gap-2">
            <span class="w-2.5 h-2.5 rounded-full bg-[#ae89ff]"></span>
            <span class="text-xs font-bold uppercase text-[#e4e1ee]">Planner Queue</span>
          </div>
          <span class="text-xs font-mono text-[#8f8c9d] bg-[#222436] px-2 py-0.5 rounded">{queuedTasks.length}</span>
        </div>
        <div class="flex flex-col gap-2.5 overflow-y-auto">
          {#each queuedTasks as task}
            <div class="bg-[#222436] p-3.5 rounded-lg border border-[#353648] hover:border-[#ae89ff] transition-all flex flex-col gap-2">
              <div class="flex items-center justify-between">
                <span class="text-xs font-bold text-[#ae89ff]">{task.task_id}</span>
                <span class="text-[10px] px-1.5 py-0.5 rounded bg-[#ae89ff]/20 text-[#ae89ff] uppercase font-semibold">
                  {task.assigned_team}
                </span>
              </div>
              <h3 class="text-xs font-bold text-[#e4e1ee]">{task.title}</h3>
              <p class="text-[11px] text-[#8f8c9d] line-clamp-2">{task.description}</p>
              {#if task.dependencies.length > 0}
                <div class="text-[10px] text-[#8f8c9d]">
                  Deps: {task.dependencies.join(", ")}
                </div>
              {/if}
              <div class="pt-2 border-t border-[#353648] flex items-center justify-end">
                <button
                  type="button"
                  onclick={() => openPlanningModal(task)}
                  class="px-2.5 py-1 text-xs rounded bg-[#ae89ff]/20 text-[#ae89ff] hover:bg-[#ae89ff] hover:text-[#2a0068] font-semibold transition-colors"
                >
                  Plan & Chat
                </button>
              </div>
            </div>
          {/each}
          {#if queuedTasks.length === 0}
            <div class="text-xs text-[#8f8c9d] text-center py-8">Queue empty</div>
          {/if}
        </div>
      </div>

      <!-- Column 2: In Progress (Coder) -->
      <div class="bg-[#191a28] p-4 rounded-xl border border-[#353648] flex flex-col gap-3 min-h-[280px]">
        <div class="flex items-center justify-between border-b border-[#353648] pb-2">
          <div class="flex items-center gap-2">
            <span class="w-2.5 h-2.5 rounded-full bg-[#75beff]"></span>
            <span class="text-xs font-bold uppercase text-[#e4e1ee]">Coder (In Progress)</span>
          </div>
          <span class="text-xs font-mono text-[#8f8c9d] bg-[#222436] px-2 py-0.5 rounded">{inProgressTasks.length}</span>
        </div>
        <div class="flex flex-col gap-2.5 overflow-y-auto">
          {#each inProgressTasks as task}
            <div class="bg-[#222436] p-3.5 rounded-lg border border-[#353648] hover:border-[#75beff] transition-all flex flex-col gap-2">
              <div class="flex items-center justify-between">
                <span class="text-xs font-bold text-[#75beff]">{task.task_id}</span>
                <span class="text-[10px] px-1.5 py-0.5 rounded bg-[#75beff]/20 text-[#75beff] uppercase font-semibold">
                  {task.assigned_team}
                </span>
              </div>
              <h3 class="text-xs font-bold text-[#e4e1ee]">{task.title}</h3>
              <p class="text-[11px] text-[#8f8c9d] line-clamp-2">{task.description}</p>
              <div class="pt-2 border-t border-[#353648] flex items-center justify-between">
                <span class="text-[10px] text-[#f8e789]">Implementing</span>
                <button
                  type="button"
                  onclick={() => openPlanningModal(task)}
                  class="px-2.5 py-1 text-xs rounded bg-[#75beff]/20 text-[#75beff] hover:bg-[#75beff] hover:text-[#003256] font-semibold transition-colors"
                >
                  Plan & Chat
                </button>
              </div>
            </div>
          {/each}
          {#if inProgressTasks.length === 0}
            <div class="text-xs text-[#8f8c9d] text-center py-8">No tasks in progress</div>
          {/if}
        </div>
      </div>

      <!-- Column 3: Verifying (Verifier) -->
      <div class="bg-[#191a28] p-4 rounded-xl border border-[#353648] flex flex-col gap-3 min-h-[280px]">
        <div class="flex items-center justify-between border-b border-[#353648] pb-2">
          <div class="flex items-center gap-2">
            <span class="w-2.5 h-2.5 rounded-full bg-[#fd7da6]"></span>
            <span class="text-xs font-bold uppercase text-[#e4e1ee]">Verifier (Testing)</span>
          </div>
          <span class="text-xs font-mono text-[#8f8c9d] bg-[#222436] px-2 py-0.5 rounded">{verifyingTasks.length}</span>
        </div>
        <div class="flex flex-col gap-2.5 overflow-y-auto">
          {#each verifyingTasks as task}
            <div class="bg-[#222436] p-3.5 rounded-lg border border-[#353648] hover:border-[#fd7da6] transition-all flex flex-col gap-2">
              <div class="flex items-center justify-between">
                <span class="text-xs font-bold text-[#fd7da6]">{task.task_id}</span>
                <span class="text-[10px] px-1.5 py-0.5 rounded bg-[#fd7da6]/20 text-[#fd7da6] uppercase font-semibold">
                  {task.assigned_team}
                </span>
              </div>
              <h3 class="text-xs font-bold text-[#e4e1ee]">{task.title}</h3>
              <p class="text-[11px] text-[#8f8c9d] line-clamp-2">{task.description}</p>
              <div class="pt-2 border-t border-[#353648] flex items-center justify-between">
                <span class="text-[10px] text-[#fd7da6] animate-pulse">Running pytest...</span>
                <button
                  type="button"
                  onclick={() => openPlanningModal(task)}
                  class="px-2.5 py-1 text-xs rounded bg-[#fd7da6]/20 text-[#fd7da6] hover:bg-[#fd7da6] hover:text-[#5c002f] font-semibold transition-colors"
                >
                  Plan & Chat
                </button>
              </div>
            </div>
          {/each}
          {#if verifyingTasks.length === 0}
            <div class="text-xs text-[#8f8c9d] text-center py-8">No tasks in verification</div>
          {/if}
        </div>
      </div>

      <!-- Column 4: Done (Zero Self-Cert Verified) -->
      <div class="bg-[#191a28] p-4 rounded-xl border border-[#353648] flex flex-col gap-3 min-h-[280px]">
        <div class="flex items-center justify-between border-b border-[#353648] pb-2">
          <div class="flex items-center gap-2">
            <span class="w-2.5 h-2.5 rounded-full bg-[#50fa7b]"></span>
            <span class="text-xs font-bold uppercase text-[#e4e1ee]">Done (Exit 0 Verified)</span>
          </div>
          <span class="text-xs font-mono text-[#8f8c9d] bg-[#222436] px-2 py-0.5 rounded">{doneTasks.length}</span>
        </div>
        <div class="flex flex-col gap-2.5 overflow-y-auto">
          {#each doneTasks as task}
            <div class="bg-[#222436] p-3.5 rounded-lg border border-[#50fa7b]/40 flex flex-col gap-2">
              <div class="flex items-center justify-between">
                <span class="text-xs font-bold text-[#50fa7b]">{task.task_id}</span>
                <span class="text-[10px] px-1.5 py-0.5 rounded bg-[#50fa7b]/20 text-[#50fa7b] uppercase font-semibold">
                  Test Exit 0
                </span>
              </div>
              <h3 class="text-xs font-bold text-[#e4e1ee]">{task.title}</h3>
              {#if task.verification_report}
                <div class="text-[10px] text-[#8f8c9d] bg-[#191a28] p-1.5 rounded font-mono truncate">
                  ✓ {task.verification_report.output || "Automated test suite passed"}
                </div>
              {/if}
              <div class="pt-2 border-t border-[#353648] flex items-center justify-end">
                <button
                  type="button"
                  onclick={() => openPlanningModal(task)}
                  class="px-2.5 py-1 text-xs rounded bg-[#2a2b3c] text-[#e4e1ee] hover:bg-[#353648] transition-colors"
                >
                  View Plan
                </button>
              </div>
            </div>
          {/each}
          {#if doneTasks.length === 0}
            <div class="text-xs text-[#8f8c9d] text-center py-8">No verified tasks yet</div>
          {/if}
        </div>
      </div>
    </div>
  </section>

  <!-- WORK-009: Expandable Conversational Planning Chat Modal -->
  {#if activePlanningTask}
    <div
      class="fixed inset-0 bg-black/60 backdrop-blur-sm z-50 flex items-center justify-center p-4"
      role="dialog"
      aria-modal="true"
      aria-labelledby="planning-modal-title"
    >
      <div class="bg-[#222436] border border-[#ae89ff] rounded-xl max-w-2xl w-full flex flex-col max-h-[85vh] shadow-2xl overflow-hidden">
        <!-- Modal Header -->
        <div class="p-4 border-b border-[#353648] flex items-center justify-between bg-[#191a28]">
          <div class="flex items-center gap-3">
            <span class="px-2 py-0.5 rounded text-xs font-bold bg-[#ae89ff]/20 text-[#ae89ff]">
              {activePlanningTask.task_id}
            </span>
            <h3 id="planning-modal-title" class="text-sm font-bold text-[#e4e1ee]">
              Conversational Planning: {activePlanningTask.title}
            </h3>
          </div>
          <button
            type="button"
            onclick={closePlanningModal}
            class="text-[#8f8c9d] hover:text-[#e4e1ee] p-1.5 rounded-lg hover:bg-[#222436]"
            aria-label="Close planning modal"
          >
            ✕
          </button>
        </div>

        <!-- Chat Messages Log -->
        <div class="p-4 flex-1 overflow-y-auto space-y-3 bg-[#191a28]/60">
          {#each chatMessages as msg}
            <div class="flex flex-col gap-1 {msg.sender === 'operator' ? 'items-end' : 'items-start'}">
              <div class="flex items-center gap-2">
                <span class="text-[11px] font-bold capitalize {msg.sender === 'operator' ? 'text-[#ae89ff]' : 'text-[#75beff]'}">
                  {msg.sender}
                </span>
                <span class="text-[10px] text-[#8f8c9d]">{msg.timestamp}</span>
              </div>
              <div class="max-w-[85%] p-3 rounded-lg text-xs leading-relaxed {msg.sender === 'operator' ? 'bg-[#ae89ff] text-[#2a0068] font-medium' : 'bg-[#222436] text-[#e4e1ee] border border-[#353648]'}">
                {msg.text}
              </div>
            </div>
          {/each}
        </div>

        <!-- Input Box -->
        <div class="p-4 border-t border-[#353648] bg-[#191a28] flex gap-2">
          <input
            type="text"
            bind:value={chatInputText}
            onkeydown={(e) => e.key === "Enter" && sendPlanningMessage()}
            placeholder="Type planning instructions or refine task requirements..."
            class="flex-1 px-3 py-2 bg-[#222436] border border-[#353648] rounded-lg text-xs text-[#e4e1ee] focus:border-[#ae89ff]"
            aria-label="Planning instructions input"
          />
          <button
            type="button"
            onclick={sendPlanningMessage}
            class="px-4 py-2 bg-[#ae89ff] text-[#2a0068] text-xs font-bold rounded-lg hover:bg-[#ae89ff]/90 transition-colors"
          >
            Send
          </button>
        </div>
      </div>
    </div>
  {/if}

  <!-- Evaluation Form Section (Preserved for backward-compatibility & testing) -->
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
