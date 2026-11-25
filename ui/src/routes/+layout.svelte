<script lang="ts">
  import "../app.css";
  let { children } = $props();
</script>

<div class="min-h-screen flex flex-col bg-[#191a28] text-[#e4e1ee]">
  {@render children()}
</div>
