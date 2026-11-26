<script lang="ts">
  import "../app.css";
  import { onMount } from "svelte";

  let { children } = $props();

  let isElectron = $state(false);
  let theme = $state("dark");

  onMount(() => {
    isElectron = typeof window !== "undefined" && Boolean((window as any).electronAPI);

    // DESK-016: Dark/light theme toggle persisting user preference to localStorage with prefers-color-scheme fallback
    try {
      const storedTheme = localStorage.getItem("whisker-theme");
      if (storedTheme === "light" || storedTheme === "dark") {
        theme = storedTheme;
      } else if (window.matchMedia && window.matchMedia("(prefers-color-scheme: light)").matches) {
        theme = "light";
      }
    } catch {}
    document.documentElement.classList.toggle("dark", theme === "dark");
    document.documentElement.classList.toggle("light", theme === "light");

    // DESK-009: Global keyboard shortcuts handler (Mod+Enter submit, Escape close modal, Mod+K search command palette)
    const handleKeyDown = (e: KeyboardEvent) => {
      const isMod = e.metaKey || e.ctrlKey;
      if (isMod && e.key === "Enter") {
        window.dispatchEvent(new CustomEvent("whisker-submit"));
      } else if (e.key === "Escape") {
        window.dispatchEvent(new CustomEvent("whisker-close-modal"));
      } else if (isMod && (e.key === "k" || e.key === "K")) {
        e.preventDefault();
        window.dispatchEvent(new CustomEvent("whisker-command-palette"));
      }
    };
    window.addEventListener("keydown", handleKeyDown);
    return () => window.removeEventListener("keydown", handleKeyDown);
  });

  function toggleTheme() {
    theme = theme === "dark" ? "light" : "dark";
    try {
      localStorage.setItem("whisker-theme", theme);
    } catch {}
    document.documentElement.classList.toggle("dark", theme === "dark");
    document.documentElement.classList.toggle("light", theme === "light");
  }

  // DESK-001: Window controls
  function windowMinimize() {
    (window as any).electronAPI?.minimize?.();
  }
  function windowMaximize() {
    (window as any).electronAPI?.maximize?.();
  }
  function windowClose() {
    (window as any).electronAPI?.close?.();
  }
</script>

<div class="min-h-screen flex flex-col bg-[#191a28] text-[#e4e1ee]">
  {#if isElectron}
    <div class="h-8 bg-[#222436] flex items-center justify-between px-3 select-none app-drag-region border-b border-[#353648]">
      <span class="text-xs font-mono text-[#8f8c9d]">Whisker Desktop</span>
      <div class="flex items-center space-x-2 no-drag">
        <button onclick={toggleTheme} aria-label="Toggle theme" class="text-xs text-[#8f8c9d] hover:text-white px-2">
          {theme === "dark" ? "☀" : "🌙"}
        </button>
        <button onclick={windowMinimize} aria-label="Minimize window" class="text-xs text-[#8f8c9d] hover:text-white px-1">−</button>
        <button onclick={windowMaximize} aria-label="Maximize window" class="text-xs text-[#8f8c9d] hover:text-white px-1">□</button>
        <button onclick={windowClose} aria-label="Close window" class="text-xs text-[#8f8c9d] hover:text-[#fd7da6] px-1">✕</button>
      </div>
    </div>
  {/if}
  {@render children()}
</div>

