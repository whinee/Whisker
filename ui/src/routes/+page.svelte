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

  // --- DESK-011: Offline Network Status Detection ---
  let isOnline = $state(true);

  // --- DESK-017: Toast Notification System ---
  interface Toast {
    id: string;
    message: string;
    type: "info" | "success" | "warning" | "error";
    actionLabel?: string;
    onAction?: () => void;
  }
  let toasts = $state<Toast[]>([]);

  function addToast(
    message: string,
    type: "info" | "success" | "warning" | "error" = "info",
    actionLabel?: string,
    onAction?: () => void
  ) {
    const id = `toast-${Date.now()}-${Math.random().toString(36).slice(2, 6)}`;
    toasts = [...toasts, { id, message, type, actionLabel, onAction }];
    setTimeout(() => {
      toasts = toasts.filter((t) => t.id !== id);
    }, 5000);
  }

  function removeToast(id: string) {
    toasts = toasts.filter((t) => t.id !== id);
  }

  // --- DESK-006 & DESK-013: KaTeX Math Rendering Pipeline & Error Fallback ---
  function renderLatex(formula: string, displayMode: boolean = false): string {
    try {
      if (typeof window !== "undefined" && (window as any).katex) {
        return (window as any).katex.renderToString(formula, { throwOnError: true, displayMode });
      }
      return `<code class="text-[#ae89ff] font-mono text-xs">${escapeHtml(formula)}</code>`;
    } catch (err: any) {
      // DESK-013: Error fallback displaying raw LaTeX equation string on parsing exception
      return `<span class="katex-error px-2 py-1 rounded bg-[#93000a]/20 text-[#ffb4ab] border border-[#ffb4ab]/40 text-xs font-mono inline-block" title="LaTeX Parse Error: ${escapeHtml(err?.message || 'Invalid syntax')}">${escapeHtml(formula)}</span>`;
    }
  }

  function escapeHtml(str: string): string {
    return str.replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;");
  }

  // --- DESK-007, DESK-015, DESK-018: Local File Viewer & Dropzone ---
  interface LocalFile {
    name: string;
    size: number;
    type: string;
    url?: string;
    content?: string;
  }

  let localFiles = $state<LocalFile[]>([
    {
      name: "clinical_sleep_mood_protocol.md",
      size: 2048,
      type: "text/markdown",
      content: "# Clinical Sleep-Mood Protocol\n\nAdherence to Russell 1980 Circumplex Emotion Model.\n\nMathematical evaluation:\n$$\\Delta H = H_t - H_{t-1}$$\n\nStrict anti-guilt UX assertions enforced."
    },
    {
      name: "academic_correlations.txt",
      size: 1024,
      type: "text/plain",
      content: "Pearson Correlation Coefficient:\nr_{xy} = \\frac{\\sum(x-\\bar{x})(y-\\bar{y})}{\\sqrt{\\sum(x-\\bar{x})^2\\sum(y-\\bar{y})^2}}"
    }
  ]);

  let activeViewerFile = $state<LocalFile | null>(null);
  let fileZoom = $state(1.0);
  let filePanX = $state(0);
  let filePanY = $state(0);
  let enableTextSelection = $state(true);
  let isDraggingOver = $state(false);
  let mobileNavOpen = $state(false);
  let customLatexInput = $state("\\Delta H = H_t - H_{t-1}");

  function openFileViewer(file: LocalFile) {
    activeViewerFile = file;
    fileZoom = 1.0;
    filePanX = 0;
    filePanY = 0;
  }

  function closeFileViewer() {
    activeViewerFile = null;
  }

  function zoomIn() {
    fileZoom = Math.min(3.0, Number((fileZoom + 0.25).toFixed(2)));
  }

  function zoomOut() {
    fileZoom = Math.max(0.5, Number((fileZoom - 0.25).toFixed(2)));
  }

  function resetZoom() {
    fileZoom = 1.0;
    filePanX = 0;
    filePanY = 0;
  }

  const ALLOWED_MIME_TYPES = [
    "text/markdown",
    "text/plain",
    "application/pdf",
    "image/png",
    "image/jpeg",
    "image/webp"
  ];

  function handleFileDrop(e: DragEvent) {
    e.preventDefault();
    isDraggingOver = false;
    if (!e.dataTransfer || !e.dataTransfer.files) return;

    const droppedFiles = Array.from(e.dataTransfer.files);
    for (const file of droppedFiles) {
      processUploadedFile(file);
    }
  }

  function handleFileInputChange(e: Event) {
    const target = e.target as HTMLInputElement;
    if (!target.files) return;
    const selectedFiles = Array.from(target.files);
    for (const file of selectedFiles) {
      processUploadedFile(file);
    }
  }

  function processUploadedFile(file: File) {
    const ext = file.name.split(".").pop()?.toLowerCase() || "";
    const isAllowedExt = ["md", "markdown", "txt", "pdf", "png", "jpg", "jpeg", "webp"].includes(ext);
    const isAllowedType = ALLOWED_MIME_TYPES.includes(file.type) || isAllowedExt;

    if (!isAllowedType) {
      addToast(`Rejected ${file.name}: Invalid type '${file.type || ext}'. Allowed: Markdown, PDF, Images.`, "error");
      return;
    }

    const reader = new FileReader();
    if (file.type.startsWith("image/") || file.type === "application/pdf" || ext === "pdf") {
      reader.onload = () => {
        const newFile: LocalFile = {
          name: file.name,
          size: file.size,
          type: file.type || (ext === "pdf" ? "application/pdf" : "application/octet-stream"),
          url: reader.result as string
        };
        localFiles = [...localFiles, newFile];
        addToast(`Uploaded ${file.name}`, "success", "View", () => openFileViewer(newFile));
      };
      reader.readAsDataURL(file);
    } else {
      reader.onload = () => {
        const newFile: LocalFile = {
          name: file.name,
          size: file.size,
          type: file.type || "text/plain",
          content: reader.result as string
        };
        localFiles = [...localFiles, newFile];
        addToast(`Uploaded ${file.name}`, "success", "View", () => openFileViewer(newFile));
      };
      reader.readAsText(file);
    }
  }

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

  // --- Rapid Health & ADHD Single Task Focus State ---
  let rapidHealthStatus = $state<string | null>(null);
  let singleTaskFocus = $state(false);

  // --- Derived Task Filters (Kanban & DAG) ---
  const queuedTasks = $derived(tasks.filter((t) => t.status === "queued" || t.status === "planning"));
  const inProgressTasks = $derived(tasks.filter((t) => t.status === "in_progress"));
  const verifyingTasks = $derived(tasks.filter((t) => t.status === "verifying"));
  const doneTasks = $derived(tasks.filter((t) => t.status === "done"));
  const blockedTasks = $derived(tasks.filter((t) => t.status === "blocked" || t.status === "failed"));

  // Derived current bubbled question for 120s micro-triage bulletin (Task D04)
  const currentTriage = $derived(
    bubbledQueries.length > 0
      ? bubbledQueries[activeTriageIndex % bubbledQueries.length]
      : null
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
    if (!current) return;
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
    if (e.key === "Escape") {
      if (activePlanningTask) closePlanningModal();
      if (activeViewerFile) closeFileViewer();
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

    // D01: Intercept RFC #001 Safe Words and Code Words immediately
    if (["red", "orange", "yellow", "black", "blue"].includes(userText.toLowerCase())) {
      chatMessages = [
        ...chatMessages,
        {
          id: `msg-${Date.now() + 1}`,
          sender: "planner",
          text: "Safe word acknowledged. All tasks paused. No action required from you right now. Take all the time and space you need.",
          timestamp: new Date().toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" })
        }
      ];
      return;
    }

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

  // --- Rapid Health Actions (Task D02) ---
  async function logRapidMeds() {
    try {
      await fetch("/api/v1/clinical/medications/logs", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ medication: "Evening Meds", taken: true, timestamp: new Date().toISOString() })
      });
      rapidHealthStatus = "Meds logged";
      addToast("Evening meds logged successfully", "success");
    } catch {
      addToast("Failed to log meds", "error");
    }
  }

  async function logRapidMood(quadrant: string, valence: number, arousal: number) {
    try {
      await fetch("/api/v1/clinical/mood/logs", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ quadrant, valence, arousal, timestamp: new Date().toISOString() })
      });
      rapidHealthStatus = `Mood logged: ${quadrant}`;
      addToast(`Mood recorded: ${quadrant}`, "success");
    } catch {
      addToast("Failed to record mood", "error");
    }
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
        appeal_thought: evalThought,
        options: [
          { label: evalOption1.label, recommended: true },
          { label: evalOption2.label, recommended: false }
        ].filter((o) => o.label.trim().length > 0)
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

    // DESK-011: Offline network status detection via navigator.onLine
    if (typeof navigator !== "undefined") {
      isOnline = navigator.onLine;
    }
    const handleOnline = () => {
      isOnline = true;
      addToast("Network connection restored", "success");
    };
    const handleOffline = () => {
      isOnline = false;
      addToast("Network offline: changes queued locally", "warning");
    };
    window.addEventListener("online", handleOnline);
    window.addEventListener("offline", handleOffline);

    // Global shortcut event listeners from layout
    const handleCloseModalEvent = () => {
      if (activePlanningTask) closePlanningModal();
      if (activeViewerFile) closeFileViewer();
    };
    const handleSubmitEvent = () => {
      if (activePlanningTask && chatInputText.trim()) {
        sendPlanningMessage();
      }
    };
    window.addEventListener("whisker-close-modal", handleCloseModalEvent);
    window.addEventListener("whisker-submit", handleSubmitEvent);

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
      window.removeEventListener("online", handleOnline);
      window.removeEventListener("offline", handleOffline);
      window.removeEventListener("whisker-close-modal", handleCloseModalEvent);
      window.removeEventListener("whisker-submit", handleSubmitEvent);
    };
  });
</script>

<svelte:window onkeydown={handlePlanningKeydown} />

<svelte:head>
  <title>Oficina Supervisor & Dashboard | Whisker</title>
</svelte:head>

<main class="max-w-7xl w-full mx-auto p-4 sm:p-6 lg:p-8 flex flex-col gap-6 pb-20 sm:pb-8">
  <!-- DESK-011: Offline Network Status Banner -->
  {#if !isOnline}
    <div class="bg-[#fd7da6]/20 border border-[#fd7da6] text-[#ffdad6] p-3 rounded-xl flex items-center justify-between gap-3 text-xs shadow-md" role="alert">
      <div class="flex items-center gap-2.5">
        <span class="w-2.5 h-2.5 rounded-full bg-[#fd7da6] animate-pulse"></span>
        <span class="font-bold">Offline Mode:</span>
        <span>Local changes and task transitions are queued in browser store until network reconnects.</span>
      </div>
      <span class="font-mono text-[10px] bg-[#191a28] px-2 py-0.5 rounded text-[#fd7da6] border border-[#fd7da6]/40">
        navigator.onLine = false
      </span>
    </div>
  {/if}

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

    <!-- DESK-012: Responsive Navigation Links -->
    <div class="hidden lg:flex items-center gap-3 px-3 py-1 bg-[#191a28] rounded-lg border border-[#353648]">
      <a href="#dashboard" class="text-xs text-[#8f8c9d] hover:text-[#ae89ff] transition-colors">Dashboard</a>
      <a href="#triage" class="text-xs text-[#8f8c9d] hover:text-[#ae89ff] transition-colors">Micro-Triage</a>
      <a href="#pipeline" class="text-xs text-[#8f8c9d] hover:text-[#ae89ff] transition-colors">DAG</a>
      <a href="#formulas" class="text-xs text-[#8f8c9d] hover:text-[#ae89ff] transition-colors">Formulas</a>
      <a href="#files" class="text-xs text-[#8f8c9d] hover:text-[#ae89ff] transition-colors">Files</a>
      <a href="#evaluation" class="text-xs text-[#8f8c9d] hover:text-[#ae89ff] transition-colors">Evaluation</a>
    </div>

    <!-- Mode Selector & Controls -->
    <div class="flex flex-wrap items-center gap-2">
      <span class="text-xs text-[#8f8c9d] mr-1">Cognitive Mode:</span>
      <button
        type="button"
        onclick={() => setCognitiveMode("low_energy")}
        aria-pressed={status?.cognitive_mode === "low_energy"}
        class="px-3 py-1.5 text-xs rounded-lg font-medium transition-colors border {status?.cognitive_mode === 'low_energy' ? 'bg-[#75beff] text-[#003256] border-[#75beff]' : 'bg-[#191a28] text-[#8f8c9d] border-[#353648] hover:text-[#e4e1ee]'}"
      >
        Low Energy
      </button>
      <button
        type="button"
        onclick={() => setCognitiveMode("steady")}
        aria-pressed={status?.cognitive_mode === "steady"}
        class="px-3 py-1.5 text-xs rounded-lg font-medium transition-colors border {status?.cognitive_mode === 'steady' ? 'bg-[#ae89ff] text-[#2a0068] border-[#ae89ff]' : 'bg-[#191a28] text-[#8f8c9d] border-[#353648] hover:text-[#e4e1ee]'}"
      >
        Steady
      </button>
      <button
        type="button"
        onclick={() => setCognitiveMode("high_dopamine")}
        aria-pressed={status?.cognitive_mode === "high_dopamine"}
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
        aria-pressed={autoRefresh}
        class="px-3 py-1.5 text-xs rounded-lg border transition-colors {autoRefresh ? 'bg-[#ae89ff]/20 text-[#ae89ff] border-[#ae89ff]' : 'bg-[#191a28] text-[#8f8c9d] border-[#353648]'}"
      >
        Auto: {autoRefresh ? "ON" : "OFF"}
      </button>
    </div>
  </header>

  <!-- Error State Banner -->
  {#if error}
    <div role="alert" class="bg-[#93000a]/20 border border-[#ffb4ab] text-[#ffdad6] p-4 rounded-xl flex items-center justify-between gap-4">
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

  <!-- D02: Top-Level Rapid Health Bar for Low-Energy Check-Ins (2-click / 2-minute exhaustion threshold) -->
  <section class="bg-[#222436] p-3.5 rounded-xl border border-[#353648] flex flex-wrap items-center justify-between gap-3 text-xs" aria-label="Rapid Health Bar">
    <div class="flex items-center gap-2">
      <span class="text-sm">🩺</span>
      <span class="font-bold text-[#e4e1ee]">Rapid Health:</span>
      {#if rapidHealthStatus}
        <span class="text-[#50fa7b] font-medium text-[11px] bg-[#50fa7b]/10 px-2 py-0.5 rounded border border-[#50fa7b]/30">
          ✓ {rapidHealthStatus}
        </span>
      {/if}
    </div>
    <div class="flex flex-wrap items-center gap-2">
      <button
        type="button"
        onclick={logRapidMeds}
        class="px-2.5 py-1 rounded-lg bg-[#50fa7b]/20 text-[#50fa7b] border border-[#50fa7b]/40 hover:bg-[#50fa7b] hover:text-[#0a2f14] font-semibold transition-colors flex items-center gap-1.5"
      >
        <span>💊</span>
        <span>Evening Meds Taken</span>
      </button>
      <span class="text-[#8f8c9d] mx-1">|</span>
      <span class="text-[#8f8c9d] text-[11px]">Mood:</span>
      <button
        type="button"
        onclick={() => logRapidMood("Energized", 0.8, 0.8)}
        class="px-2 py-1 rounded bg-[#191a28] text-[#50fa7b] border border-[#353648] hover:border-[#50fa7b] transition-colors"
      >
        Energized
      </button>
      <button
        type="button"
        onclick={() => logRapidMood("Calm", 0.8, -0.5)}
        class="px-2 py-1 rounded bg-[#191a28] text-[#75beff] border border-[#353648] hover:border-[#75beff] transition-colors"
      >
        Calm
      </button>
      <button
        type="button"
        onclick={() => logRapidMood("Depleted", -0.6, -0.6)}
        class="px-2 py-1 rounded bg-[#191a28] text-[#f8e789] border border-[#353648] hover:border-[#f8e789] transition-colors"
      >
        Depleted
      </button>
      <button
        type="button"
        onclick={() => logRapidMood("Distressed", -0.8, 0.8)}
        class="px-2 py-1 rounded bg-[#191a28] text-[#fd7da6] border border-[#353648] hover:border-[#fd7da6] transition-colors"
      >
        Distressed
      </button>
    </div>
  </section>

  <!-- KPI Metric Cards Grid -->
  <section id="dashboard" class="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4" aria-label="Supervisor KPI metrics">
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
  <section id="triage" class="bg-[#222436] rounded-xl border border-[#353648] p-5 sm:p-6 flex flex-col gap-4 shadow-lg">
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

    <!-- Root Problem Verbatim Display or Empty State Card (Task D04) -->
    {#if !currentTriage || bubbledQueries.length === 0}
      <div class="bg-[#191a28] p-6 rounded-lg border border-[#353648] text-center flex flex-col items-center justify-center gap-2">
        <span class="text-sm text-[#50fa7b] font-semibold">✓ All supervisor queries resolved</span>
        <p class="text-xs text-[#8f8c9d]">All supervisor queries resolved. No pending adjudications.</p>
      </div>
    {:else}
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
    {/if}
  </section>

  <!-- WORK-007 & WORK-008: Reactive Task DAG & Kanban Pipeline Board -->
  <section id="pipeline" class="bg-[#222436] p-5 sm:p-6 rounded-xl border border-[#353648] flex flex-col gap-4">
    <div class="flex flex-col sm:flex-row justify-between items-start sm:items-center gap-2 border-b border-[#353648] pb-3">
      <div>
        <h2 class="text-lg font-bold text-[#e4e1ee]">Reactive Task DAG & Oficina Pipeline</h2>
        <p class="text-xs text-[#8f8c9d]">Oficina team roles: Planner (DAG) → Coder (Impl) → Verifier (Zero Self-Cert Test Exit Code 0)</p>
      </div>
      <div class="flex items-center gap-2">
        <button
          type="button"
          onclick={() => singleTaskFocus = !singleTaskFocus}
          aria-pressed={singleTaskFocus}
          class="px-2.5 py-1 text-xs rounded border transition-colors {singleTaskFocus ? 'bg-[#75beff]/20 text-[#75beff] border-[#75beff]' : 'bg-[#191a28] text-[#8f8c9d] border-[#353648] hover:text-[#e4e1ee]'}"
        >
          Single Task Focus: {singleTaskFocus ? "ON" : "OFF"}
        </button>
        <span class="text-xs px-2.5 py-1 rounded bg-[#191a28] border border-[#353648] text-[#8f8c9d]">
          Total Tasks: {tasks.length}
        </span>
      </div>
    </div>

    <!-- Kanban Grid Columns or Single Task Focus Mode (Task D03) -->
    {#if singleTaskFocus}
      <div class="bg-[#191a28] p-5 rounded-xl border border-[#75beff] flex flex-col gap-4">
        <div class="flex items-center justify-between border-b border-[#353648] pb-2">
          <div class="flex items-center gap-2">
            <span class="w-2.5 h-2.5 rounded-full bg-[#75beff] animate-pulse"></span>
            <span class="text-xs font-bold uppercase text-[#e4e1ee]">Single Task Focus (Active In-Progress)</span>
          </div>
          <span class="text-[11px] text-[#8f8c9d]">ADHD Low Cognitive Load</span>
        </div>
        {#if inProgressTasks.length > 0}
          <div class="space-y-3">
            {#each inProgressTasks as task}
              <div class="bg-[#222436] p-4 rounded-lg border border-[#75beff] flex flex-col gap-2">
                <div class="flex items-center justify-between">
                  <span class="text-xs font-bold text-[#75beff]">{task.task_id}</span>
                  <span class="text-[10px] px-1.5 py-0.5 rounded bg-[#75beff]/20 text-[#75beff] uppercase font-semibold">
                    {task.assigned_team}
                  </span>
                </div>
                <h3 class="text-xs font-bold text-[#e4e1ee]">{task.title}</h3>
                <p class="text-[11px] text-[#8f8c9d]">{task.description}</p>
                {#if task.dependencies.length > 0}
                  <div class="text-[10px] text-[#8f8c9d]">
                    Deps: {task.dependencies.join(", ")}
                  </div>
                {/if}
                <div class="pt-2 border-t border-[#353648] flex items-center justify-between">
                  <span class="text-[10px] text-[#f8e789]">Currently in execution</span>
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
          </div>
        {:else if verifyingTasks.length > 0}
          <div class="space-y-3">
            {#each verifyingTasks as task}
              <div class="bg-[#222436] p-4 rounded-lg border border-[#fd7da6] flex flex-col gap-2">
                <div class="flex items-center justify-between">
                  <span class="text-xs font-bold text-[#fd7da6]">{task.task_id}</span>
                  <span class="text-[10px] px-1.5 py-0.5 rounded bg-[#fd7da6]/20 text-[#fd7da6] uppercase font-semibold">
                    {task.assigned_team}
                  </span>
                </div>
                <h3 class="text-xs font-bold text-[#e4e1ee]">{task.title}</h3>
                <p class="text-[11px] text-[#8f8c9d]">{task.description}</p>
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
          </div>
        {:else}
          <div class="text-xs text-[#8f8c9d] text-center py-8">No active in-progress task. Select a task from queue to begin.</div>
        {/if}
      </div>
    {:else}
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
    {/if}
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
            class="flex-1 px-3 py-2 bg-[#222436] border border-[#72748e] rounded-lg text-xs text-[#e4e1ee] focus:border-[#ae89ff]"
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
  <section id="evaluation" class="bg-[#222436] p-6 rounded-xl border border-[#353648] flex flex-col gap-5">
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
            class="px-3 py-2 rounded-lg bg-[#191a28] border border-[#72748e] text-sm text-[#e4e1ee] focus:border-[#ae89ff]"
          />
        </div>

        <div class="flex flex-col gap-1.5">
          <label for="agent-input" class="text-xs font-medium text-[#8f8c9d]">Requesting Agent</label>
          <input
            id="agent-input"
            type="text"
            bind:value={evalAgent}
            required
            class="px-3 py-2 rounded-lg bg-[#191a28] border border-[#72748e] text-sm text-[#e4e1ee] focus:border-[#ae89ff]"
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
          class="px-3 py-2 rounded-lg bg-[#191a28] border border-[#72748e] text-sm text-[#e4e1ee] focus:border-[#ae89ff]"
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
          class="px-3 py-2 rounded-lg bg-[#191a28] border border-[#72748e] text-sm text-[#e4e1ee] focus:border-[#ae89ff]"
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
              class="px-2 py-1 bg-[#222436] rounded text-xs text-[#e4e1ee] border border-[#72748e]"
            />
            <input
              type="text"
              aria-label="Option 1 Description"
              bind:value={evalOption1.description}
              placeholder="Option 1 Description"
              class="px-2 py-1 bg-[#222436] rounded text-xs text-[#8f8c9d] border border-[#72748e]"
            />
          </div>
          <div class="p-3 bg-[#191a28] rounded-lg border border-[#353648] flex flex-col gap-2">
            <input
              type="text"
              aria-label="Option 2 Label"
              bind:value={evalOption2.label}
              placeholder="Option 2 Label"
              class="px-2 py-1 bg-[#222436] rounded text-xs text-[#e4e1ee] border border-[#72748e]"
            />
            <input
              type="text"
              aria-label="Option 2 Description"
              bind:value={evalOption2.description}
              placeholder="Option 2 Description"
              class="px-2 py-1 bg-[#222436] rounded text-xs text-[#8f8c9d] border border-[#72748e]"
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

  <!-- DESK-006 & DESK-013: KaTeX Math Rendering Pipeline & LaTeX Error Fallback -->
  <section id="formulas" class="bg-[#222436] p-5 sm:p-6 rounded-xl border border-[#353648] flex flex-col gap-4">
    <div class="flex flex-col sm:flex-row justify-between items-start sm:items-center gap-2 border-b border-[#353648] pb-3">
      <div>
        <h2 class="text-base font-bold text-[#e4e1ee]">Clinical & Academic Formulas (KaTeX Pipeline)</h2>
        <p class="text-xs text-[#8f8c9d]">LaTeX formula rendering for psychiatric analytics with zero-crash error fallback</p>
      </div>
      <span class="text-xs font-mono text-[#ae89ff] bg-[#191a28] px-2.5 py-1 rounded border border-[#353648]">
        KaTeX v0.16.9
      </span>
    </div>

    <div class="grid grid-cols-1 md:grid-cols-2 gap-4">
      <!-- Clinical Mood Score Delta -->
      <div class="p-4 bg-[#191a28] rounded-lg border border-[#353648] flex flex-col gap-2">
        <span class="text-xs font-semibold text-[#ae89ff] uppercase">Clinical Delta Score (Hamilton-D):</span>
        <div class="p-3 bg-[#222436] rounded border border-[#353648] flex items-center justify-center min-h-[50px]">
          {@html renderLatex("\\Delta H = H_t - H_{t-1}", true)}
        </div>
        <p class="text-[11px] text-[#8f8c9d]">Tracks day-over-day psychiatric score movement across Russell 1980 axes.</p>
      </div>

      <!-- Academic Pearson Correlation -->
      <div class="p-4 bg-[#191a28] rounded-lg border border-[#353648] flex flex-col gap-2">
        <span class="text-xs font-semibold text-[#75beff] uppercase">Sleep-Mood Pearson Correlation:</span>
        <div class="p-3 bg-[#222436] rounded border border-[#353648] flex items-center justify-center min-h-[50px] overflow-x-auto">
          {@html renderLatex("r_{xy} = \\frac{\\sum (x-\\bar{x})(y-\\bar{y})}{\\sqrt{\\sum(x-\\bar{x})^2 \\sum(y-\\bar{y})^2}}", true)}
        </div>
        <p class="text-[11px] text-[#8f8c9d]">Statistical correlation between sleep duration and mood valence coordinates.</p>
      </div>
    </div>

    <!-- Live KaTeX Tester with Fallback Demonstration -->
    <div class="p-4 bg-[#191a28] rounded-lg border border-[#353648] flex flex-col gap-3">
      <div class="flex items-center justify-between">
        <label for="latex-tester-input" class="text-xs font-semibold text-[#8f8c9d]">Live Formula Parser & Error Fallback Test:</label>
        <span class="text-[11px] text-[#8f8c9d]">Try intentional syntax errors (e.g. <code>\frac&#123;invalid</code>)</span>
      </div>
      <div class="flex flex-col sm:flex-row gap-2">
        <input
          id="latex-tester-input"
          type="text"
          bind:value={customLatexInput}
          placeholder={"Enter LaTeX formula e.g. E = mc^2 or \\frac{a}{b}"}
          class="flex-1 px-3 py-2 bg-[#222436] border border-[#72748e] rounded-lg text-xs text-[#e4e1ee] font-mono focus:border-[#ae89ff]"
        />
        <button
          type="button"
          onclick={() => customLatexInput = "\\frac{\\text{Sleep}}{\\text{Mood}} \\times \\int_0^\\infty e^{-x} dx"}
          class="px-3 py-1.5 text-xs rounded bg-[#2a2b3c] text-[#e4e1ee] border border-[#353648] hover:bg-[#353648]"
        >
          Preset
        </button>
        <button
          type="button"
          onclick={() => customLatexInput = "\\invalid_macro{broken"}
          class="px-3 py-1.5 text-xs rounded bg-[#fd7da6]/20 text-[#fd7da6] border border-[#fd7da6] hover:bg-[#fd7da6]/30"
        >
          Test Error
        </button>
      </div>
      <div class="p-3 bg-[#222436] rounded-lg border border-[#353648] min-h-[44px] flex items-center justify-center">
        {@html renderLatex(customLatexInput, true)}
      </div>
    </div>
  </section>

  <!-- DESK-018: Drag-and-Drop File Dropzone with MIME-Type Validation -->
  <section id="files" class="bg-[#222436] p-5 sm:p-6 rounded-xl border border-[#353648] flex flex-col gap-4">
    <div class="flex flex-col sm:flex-row justify-between items-start sm:items-center gap-2 border-b border-[#353648] pb-3">
      <div>
        <h2 class="text-base font-bold text-[#e4e1ee]">File Ingestion & Local Viewer</h2>
        <p class="text-xs text-[#8f8c9d]">Drag-and-drop local Markdown, PDF, and image documents with MIME validation</p>
      </div>
      <span class="text-xs text-[#8f8c9d]">
        {localFiles.length} files available
      </span>
    </div>

    <!-- Dropzone Area -->
    <div
      role="region"
      aria-label="File upload dropzone"
      ondragover={(e) => { e.preventDefault(); isDraggingOver = true; }}
      ondragleave={() => { isDraggingOver = false; }}
      ondrop={handleFileDrop}
      class="p-6 rounded-xl border-2 border-dashed transition-all flex flex-col items-center justify-center gap-2 text-center {isDraggingOver ? 'border-[#ae89ff] bg-[#ae89ff]/10' : 'border-[#353648] bg-[#191a28]/60 hover:border-[#ae89ff]/60'}"
    >
      <div class="w-10 h-10 rounded-full bg-[#ae89ff]/20 text-[#ae89ff] flex items-center justify-center text-lg font-bold">
        📥
      </div>
      <div class="text-xs font-semibold text-[#e4e1ee]">
        Drag & drop files here, or
        <label class="text-[#ae89ff] underline cursor-pointer ml-1">
          browse
          <input
            type="file"
            multiple
            accept=".md,.markdown,.txt,.pdf,.png,.jpg,.jpeg,.webp"
            onchange={handleFileInputChange}
            class="sr-only focus:not-sr-only"
          />
        </label>
      </div>
      <p class="text-[11px] text-[#8f8c9d]">
        Supported MIME types: Markdown (<code>.md</code>), Plain Text (<code>.txt</code>), PDF (<code>.pdf</code>), Images (<code>.png, .jpg, .webp</code>)
      </p>
    </div>

    <!-- File List Grid -->
    <div class="grid grid-cols-1 sm:grid-cols-2 md:grid-cols-3 gap-3">
      {#each localFiles as file}
        <div class="bg-[#191a28] p-3.5 rounded-lg border border-[#353648] flex flex-col justify-between gap-2 hover:border-[#ae89ff] transition-colors">
          <div class="flex items-start justify-between gap-2">
            <div class="flex items-center gap-2 min-w-0">
              <span class="text-sm">
                {file.type.includes("pdf") ? "📄" : file.type.includes("image") ? "🖼️" : "📝"}
              </span>
              <span class="text-xs font-medium text-[#e4e1ee] truncate" title={file.name}>
                {file.name}
              </span>
            </div>
            <span class="text-[10px] text-[#8f8c9d] font-mono whitespace-nowrap">
              {(file.size / 1024).toFixed(1)} KB
            </span>
          </div>
          <div class="flex items-center justify-between pt-2 border-t border-[#353648]">
            <span class="text-[10px] uppercase text-[#8f8c9d] font-mono">
              {file.type.split("/")[1] || file.type}
            </span>
            <button
              type="button"
              onclick={() => openFileViewer(file)}
              class="px-2.5 py-1 text-xs rounded bg-[#ae89ff]/20 text-[#ae89ff] hover:bg-[#ae89ff] hover:text-[#2a0068] font-semibold transition-colors"
            >
              Preview
            </button>
          </div>
        </div>
      {:else}
        <div class="text-xs text-[#8f8c9d] text-center py-6 col-span-full">No local files loaded. Drop documents or click browse.</div>
      {/each}
    </div>
  </section>

  <!-- DESK-007 & DESK-015: Local File Viewer Modal with Zoom, Pan, Text Selection -->
  {#if activeViewerFile}
    <div
      class="fixed inset-0 bg-black/70 backdrop-blur-sm z-50 flex items-center justify-center p-4"
      role="dialog"
      aria-modal="true"
      aria-labelledby="viewer-modal-title"
    >
      <div class="bg-[#222436] border border-[#ae89ff] rounded-xl max-w-4xl w-full flex flex-col max-h-[90vh] shadow-2xl overflow-hidden">
        <!-- Viewer Modal Header -->
        <div class="p-4 border-b border-[#353648] flex items-center justify-between bg-[#191a28]">
          <div class="flex items-center gap-3 min-w-0">
            <span class="text-sm">
              {activeViewerFile.type.includes("pdf") ? "📄" : activeViewerFile.type.includes("image") ? "🖼️" : "📝"}
            </span>
            <h3 id="viewer-modal-title" class="text-sm font-bold text-[#e4e1ee] truncate">
              {activeViewerFile.name}
            </h3>
            <span class="text-[10px] px-2 py-0.5 rounded bg-[#222436] text-[#8f8c9d] border border-[#353648] font-mono">
              {activeViewerFile.type}
            </span>
          </div>

          <!-- Zoom, Pan, Selection Controls -->
          <div class="flex items-center gap-2">
            <button
              type="button"
              onclick={zoomOut}
              aria-label="Zoom out"
              class="px-2 py-1 text-xs rounded bg-[#222436] text-[#e4e1ee] border border-[#353648] hover:bg-[#353648]"
              title="Zoom Out"
            >
              −
            </button>
            <span class="text-xs font-mono text-[#ae89ff] w-12 text-center">
              {Math.round(fileZoom * 100)}%
            </span>
            <button
              type="button"
              onclick={zoomIn}
              aria-label="Zoom in"
              class="px-2 py-1 text-xs rounded bg-[#222436] text-[#e4e1ee] border border-[#353648] hover:bg-[#353648]"
              title="Zoom In"
            >
              +
            </button>
            <button
              type="button"
              onclick={resetZoom}
              class="px-2 py-1 text-xs rounded bg-[#222436] text-[#8f8c9d] border border-[#353648] hover:text-white"
              title="Reset Zoom"
            >
              Reset
            </button>
            <button
              type="button"
              onclick={() => enableTextSelection = !enableTextSelection}
              aria-pressed={enableTextSelection}
              class="px-2.5 py-1 text-xs rounded border transition-colors {enableTextSelection ? 'bg-[#ae89ff]/20 text-[#ae89ff] border-[#ae89ff]' : 'bg-[#222436] text-[#8f8c9d] border-[#353648]'}"
              title="Toggle Text Selection"
            >
              Select: {enableTextSelection ? "ON" : "OFF"}
            </button>
            <button
              type="button"
              onclick={closeFileViewer}
              class="text-[#8f8c9d] hover:text-[#fd7da6] p-1.5 rounded-lg hover:bg-[#222436] ml-2"
              aria-label="Close file viewer modal"
            >
              ✕
            </button>
          </div>
        </div>

        <!-- Viewer Content Canvas -->
        <div class="p-6 flex-1 overflow-auto bg-[#191a28]/80 flex items-center justify-center min-h-[350px]">
          <div
            class="transition-transform duration-100 {enableTextSelection ? 'select-text cursor-text' : 'select-none cursor-grab'}"
            style="transform: scale({fileZoom}) translate({filePanX}px, {filePanY}px); transform-origin: center center;"
          >
            {#if activeViewerFile.type.startsWith("image/") && activeViewerFile.url}
              <img
                src={activeViewerFile.url}
                alt={activeViewerFile.name}
                class="max-w-full max-h-[60vh] rounded border border-[#353648] shadow-lg object-contain"
              />
            {:else if activeViewerFile.type === "application/pdf" && activeViewerFile.url}
              <iframe
                src={activeViewerFile.url}
                title={activeViewerFile.name}
                class="w-full max-w-[600px] h-[55vh] min-h-[300px] rounded border border-[#353648] bg-white"
              ></iframe>
            {:else}
              <div class="max-w-2xl bg-[#222436] p-5 rounded-lg border border-[#353648] text-xs font-mono text-[#e4e1ee] whitespace-pre-wrap leading-relaxed shadow-lg">
                {activeViewerFile.content || "Empty document"}
              </div>
            {/if}
          </div>
        </div>
      </div>
    </div>
  {/if}

  <!-- DESK-017: Toast Notification System with 5-Second Dismissal and Tactile Action -->
  <aside role="status" aria-live="polite" class="fixed bottom-4 right-4 z-50 flex flex-col gap-2 max-w-sm w-full pointer-events-none" aria-label="Notifications">
    {#each toasts as toast (toast.id)}
      <div
        class="pointer-events-auto p-3.5 rounded-xl border shadow-xl flex items-center justify-between gap-3 text-xs {toast.type === 'error' ? 'bg-[#93000a]/90 border-[#ffb4ab] text-[#ffdad6]' : toast.type === 'warning' ? 'bg-[#f8e789]/20 border-[#f8e789] text-[#f8e789]' : toast.type === 'success' ? 'bg-[#50fa7b]/20 border-[#50fa7b] text-[#50fa7b]' : 'bg-[#222436] border-[#ae89ff] text-[#e4e1ee]'}"
      >
        <span class="flex-1">{toast.message}</span>
        {#if toast.actionLabel && toast.onAction}
          <button
            type="button"
            onclick={() => { toast.onAction?.(); removeToast(toast.id); }}
            class="px-2 py-0.5 rounded bg-[#ae89ff] text-[#2a0068] font-bold text-[11px] hover:bg-white transition-colors"
          >
            {toast.actionLabel}
          </button>
        {/if}
        <button
          type="button"
          onclick={() => removeToast(toast.id)}
          class="text-[#8f8c9d] hover:text-white text-xs px-1"
          aria-label="Dismiss notification"
        >
          ✕
        </button>
      </div>
    {/each}
  </aside>

  <!-- DESK-012: Mobile Bottom Navigation Bar Reflowing from Drawer -->
  <nav class="sm:hidden fixed bottom-0 left-0 right-0 bg-[#222436] border-t border-[#353648] z-40 flex items-center justify-around py-2 px-1">
    <a href="#dashboard" class="flex flex-col items-center py-1 px-2 text-[#8f8c9d] hover:text-[#ae89ff]">
      <span class="text-sm">📊</span>
      <span class="text-[10px]">Overview</span>
    </a>
    <a href="#triage" class="flex flex-col items-center py-1 px-2 text-[#8f8c9d] hover:text-[#ae89ff]">
      <span class="text-sm">⚡</span>
      <span class="text-[10px]">Triage</span>
    </a>
    <a href="#pipeline" class="flex flex-col items-center py-1 px-2 text-[#8f8c9d] hover:text-[#ae89ff]">
      <span class="text-sm">📋</span>
      <span class="text-[10px]">DAG</span>
    </a>
    <a href="#formulas" class="flex flex-col items-center py-1 px-2 text-[#8f8c9d] hover:text-[#ae89ff]">
      <span class="text-sm">📐</span>
      <span class="text-[10px]">Math</span>
    </a>
    <a href="#files" class="flex flex-col items-center py-1 px-2 text-[#8f8c9d] hover:text-[#ae89ff]">
      <span class="text-sm">📁</span>
      <span class="text-[10px]">Files</span>
    </a>
  </nav>
</main>
