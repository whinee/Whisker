import { marked } from 'marked';
import katex from 'katex';

export function renderMarkdownAndLatex(raw: string): string {
  if (!raw) return '';

  const mathBlocks: string[] = [];

  // Replace block display math $$ ... $$
  let processed = raw.replace(/\$\$([\s\S]*?)\$\$/g, (_, tex) => {
    try {
      const rendered = katex.renderToString(tex.trim(), {
        displayMode: true,
        throwOnError: false
      });
      const placeholder = `<!--MATH_BLOCK_${mathBlocks.length}-->`;
      mathBlocks.push(rendered);
      return `\n\n${placeholder}\n\n`;
    } catch {
      return `<pre class="katex-error">${tex}</pre>`;
    }
  });

  // Replace inline math $ ... $ (excluding escaped \$)
  processed = processed.replace(/(?<!\\)\$([^\$\n]+?)\$/g, (_, tex) => {
    try {
      const rendered = katex.renderToString(tex.trim(), {
        displayMode: false,
        throwOnError: false
      });
      const placeholder = `<!--MATH_INLINE_${mathBlocks.length}-->`;
      mathBlocks.push(rendered);
      return placeholder;
    } catch {
      return `<code>${tex}</code>`;
    }
  });

  // Parse Markdown via marked
  const parsed = marked.parse(processed, {
    gfm: true,
    breaks: true
  }) as string;

  // Restore KaTeX rendered blocks
  const finalHtml = parsed.replace(/<!--MATH_(BLOCK|INLINE)_(\d+)-->/g, (_, __, indexStr) => {
    const idx = parseInt(indexStr, 10);
    return mathBlocks[idx] ?? '';
  });

  return finalHtml;
}

export interface HeadingItem {
  level: number;
  text: string;
  id: string;
}

export function extractHeadings(markdown: string): HeadingItem[] {
  const headings: HeadingItem[] = [];
  const lines = markdown.split('\n');
  for (const line of lines) {
    const match = line.match(/^(#{1,6})\s+(.+)$/);
    if (match) {
      const level = match[1].length;
      const text = match[2].trim();
      const id = text.toLowerCase().replace(/[^\w]+/g, '-');
      headings.push({ level, text, id });
    }
  }
  return headings;
}
