<script lang="ts">
  import { page } from '$app/stores';

  interface NavItem {
    href: string;
    label: string;
    icon: string;
  }

  const navItems: NavItem[] = [
    { href: '/', label: 'Overview', icon: 'grid' },
    { href: '/storage/', label: 'Systems SAF', icon: 'folder' },
    { href: '/hibi/', label: 'hibi.garden', icon: 'edit' },
    { href: '/triage/', label: 'WAL & Triage', icon: 'check-square' }
  ];
</script>

<nav class="bottom-nav">
  {#each navItems as item}
    {@const isActive = $page.url.pathname === item.href || ($page.url.pathname.startsWith(item.href) && item.href !== '/')}
    <a href={item.href} class="nav-item" class:active={isActive} aria-label={item.label}>
      <div class="icon-wrap">
        {#if item.icon === 'grid'}
          <svg viewBox="0 0 24 24" width="20" height="20" fill="none" stroke="currentColor" stroke-width="2">
            <rect x="3" y="3" width="7" height="7" rx="1.5" />
            <rect x="14" y="3" width="7" height="7" rx="1.5" />
            <rect x="14" y="14" width="7" height="7" rx="1.5" />
            <rect x="3" y="14" width="7" height="7" rx="1.5" />
          </svg>
        {:else if item.icon === 'folder'}
          <svg viewBox="0 0 24 24" width="20" height="20" fill="none" stroke="currentColor" stroke-width="2">
            <path d="M4 20h16a2 2 0 0 0 2-2V8a2 2 0 0 0-2-2h-7.93a2 2 0 0 1-1.66-.9l-.82-1.2A2 2 0 0 0 7.93 3H4a2 2 0 0 0-2 2v13c0 1.1.9 2 2 2Z" />
          </svg>
        {:else if item.icon === 'edit'}
          <svg viewBox="0 0 24 24" width="20" height="20" fill="none" stroke="currentColor" stroke-width="2">
            <path d="M12 20h9M16.5 3.5a2.12 2.12 0 0 1 3 3L7 19l-4 1 1-4Z" />
          </svg>
        {:else if item.icon === 'check-square'}
          <svg viewBox="0 0 24 24" width="20" height="20" fill="none" stroke="currentColor" stroke-width="2">
            <polyline points="9 11 12 14 22 4" />
            <path d="M21 12v7a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2h11" />
          </svg>
        {/if}
      </div>
      <span class="label">{item.label}</span>
    </a>
  {/each}
</nav>

<style>
  .bottom-nav {
    position: fixed;
    bottom: 0;
    left: 0;
    right: 0;
    display: flex;
    align-items: center;
    justify-content: space-around;
    height: calc(56px + var(--sab));
    padding-bottom: var(--sab);
    background-color: var(--md-sys-color-surface-container-low);
    border-top: 1px solid var(--md-sys-color-outline-variant);
    z-index: 100;
  }

  .nav-item {
    display: flex;
    flex-direction: column;
    align-items: center;
    justify-content: center;
    min-width: 64px;
    height: 48px;
    padding: 4px 8px;
    text-decoration: none;
    color: var(--md-sys-color-on-surface-variant);
    transition: color 0.15s ease;
    border-radius: var(--radius-md);
  }

  .nav-item.active {
    color: var(--accent-lavender);
  }

  .icon-wrap {
    display: flex;
    align-items: center;
    justify-content: center;
    width: 32px;
    height: 24px;
    border-radius: var(--radius-full);
    transition: background-color 0.15s ease;
  }

  .nav-item.active .icon-wrap {
    background-color: rgba(174, 137, 255, 0.15);
  }

  .label {
    font-size: 0.68rem;
    font-weight: 600;
    margin-top: 2px;
  }
</style>
