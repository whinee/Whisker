<script lang="ts">
  import { onMount, onDestroy } from 'svelte';
  import { EditorView, basicSetup } from 'codemirror';
  import { EditorState } from '@codemirror/state';
  import { markdown } from '@codemirror/lang-markdown';

  interface Props {
    doc?: string;
    onchange?: (text: string) => void;
  }

  let { doc = '', onchange }: Props = $props();

  let editorElement: HTMLDivElement | null = $state(null);
  let editorView: EditorView | null = $state(null);
  let internalUpdating = false;

  const lyraBlurpleTheme = EditorView.theme({
    '&': {
      height: '100%',
      fontSize: '0.88rem',
      fontFamily: 'var(--font-mono, monospace)',
      backgroundColor: 'var(--md-sys-color-surface-dim, #191a28)',
      color: 'var(--md-sys-color-on-surface, #e4e1e6)'
    },
    '.cm-content': {
      caretColor: 'var(--accent-pink, #fd7da6)',
      padding: '12px 0'
    },
    '.cm-cursor, .cm-dropCursor': {
      borderLeftColor: 'var(--accent-pink, #fd7da6)',
      borderLeftWidth: '2px'
    },
    '&.cm-focused .cm-selectionBackground, .cm-selectionBackground, .cm-content ::selection': {
      backgroundColor: 'rgba(174, 137, 255, 0.25) !important'
    },
    '.cm-panels': {
      backgroundColor: 'var(--md-sys-color-surface-container, #24263a)',
      color: 'var(--md-sys-color-on-surface, #e4e1e6)'
    },
    '.cm-panels.cm-panels-top': {
      borderBottom: '1px solid var(--md-sys-color-outline-variant, #46464f)'
    },
    '.cm-panels.cm-panels-bottom': {
      borderTop: '1px solid var(--md-sys-color-outline-variant, #46464f)'
    },
    '.cm-gutters': {
      backgroundColor: 'var(--md-sys-color-surface-container-low, #1e2030)',
      color: 'var(--md-sys-color-outline, #908f9c)',
      borderRight: '1px solid var(--md-sys-color-outline-variant, #46464f)',
      paddingRight: '6px'
    },
    '.cm-activeLine': {
      backgroundColor: 'rgba(174, 137, 255, 0.08)'
    },
    '.cm-activeLineGutter': {
      backgroundColor: 'rgba(174, 137, 255, 0.15)',
      color: 'var(--accent-lavender, #ae89ff)'
    },
    '.cm-foldPlaceholder': {
      backgroundColor: 'transparent',
      border: 'none',
      color: 'var(--accent-lavender, #ae89ff)'
    },
    '.cm-tooltip': {
      border: '1px solid var(--md-sys-color-outline-variant, #46464f)',
      backgroundColor: 'var(--md-sys-color-surface-container, #24263a)'
    },
    '.cm-tooltip .cm-tooltip-arrow:before': {
      borderTopColor: 'transparent',
      borderBottomColor: 'transparent'
    },
    '.cm-tooltip .cm-tooltip-arrow:after': {
      borderTopColor: 'var(--md-sys-color-surface-container, #24263a)',
      borderBottomColor: 'var(--md-sys-color-surface-container, #24263a)'
    },
    '.cm-scroller': {
      overflow: 'auto',
      lineHeight: '1.55'
    }
  }, { dark: true });

  onMount(() => {
    if (!editorElement) return;

    const startState = EditorState.create({
      doc: doc,
      extensions: [
        basicSetup,
        markdown(),
        EditorView.lineWrapping,
        lyraBlurpleTheme,
        EditorView.updateListener.of((update) => {
          if (update.docChanged && !internalUpdating) {
            const newDoc = update.state.doc.toString();
            if (onchange) {
              onchange(newDoc);
            }
          }
        })
      ]
    });

    editorView = new EditorView({
      state: startState,
      parent: editorElement
    });
  });

  onDestroy(() => {
    if (editorView) {
      editorView.destroy();
      editorView = null;
    }
  });

  export function updateDoc(newDoc: string) {
    if (!editorView) return;
    const currentDoc = editorView.state.doc.toString();
    if (currentDoc === newDoc) return;

    internalUpdating = true;
    try {
      editorView.dispatch({
        changes: { from: 0, to: currentDoc.length, insert: newDoc }
      });
    } finally {
      internalUpdating = false;
    }
  }

  export function insertSnippet(snippet: string, cursorOffset?: number) {
    if (!editorView) return;
    const state = editorView.state;
    const selection = state.selection.main;
    const from = selection.from;
    const to = selection.to;

    const offset = cursorOffset !== undefined ? cursorOffset : snippet.length;

    editorView.dispatch({
      changes: { from, to, insert: snippet },
      selection: { anchor: from + offset },
      scrollIntoView: true
    });
    editorView.focus();
  }

  export function scrollToHeading(headingText: string) {
    if (!editorView) return;
    const text = editorView.state.doc.toString();
    const index = text.indexOf(headingText);
    if (index >= 0) {
      editorView.dispatch({
        selection: { anchor: index },
        scrollIntoView: true
      });
      editorView.focus();
    }
  }

  export function getDoc(): string {
    return editorView ? editorView.state.doc.toString() : doc;
  }
</script>

<div class="codemirror-wrapper" bind:this={editorElement}></div>

<style>
  .codemirror-wrapper {
    width: 100%;
    height: 100%;
    overflow: hidden;
    position: relative;
  }

  :global(.cm-editor) {
    height: 100% !important;
  }
</style>
