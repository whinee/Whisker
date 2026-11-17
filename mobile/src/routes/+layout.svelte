<script lang="ts">
  import '$lib/theme/tokens.css';
  import 'katex/dist/katex.min.css';
  import Header from '$lib/components/Header.svelte';
  import NavBar from '$lib/components/NavBar.svelte';

  let { children } = $props();
</script>

<div class="app-shell">
  <Header />
  <main class="content-viewport">
    {@render children()}
  </main>
  <NavBar />
</div>

<style>
  .app-shell {
    display: flex;
    flex-direction: column;
    width: 100vw;
    height: 100vh;
    height: 100dvh;
    overflow: hidden;
    background-color: var(--md-sys-color-surface);
  }

  .content-viewport {
    flex: 1;
    overflow-y: auto;
    overflow-x: hidden;
    padding-bottom: calc(56px + var(--sab));
    -webkit-overflow-scrolling: touch;
  }
</style>
