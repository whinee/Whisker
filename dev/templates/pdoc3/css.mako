<%!
    from pdoc.html_helpers import minify_css
%>

<%def name="mobile()" filter="minify_css">
  :root {
    --bg-color: #191a28;
    --surface-color: #222436;
    --surface-alt: #10111a;
    --text-primary: #f0f0f8;
    --text-muted: #b8b9cf;
    --border-color: #323550;
    --accent-lavender: #ae89ff;
    --accent-pink: #fd7da6;
    --accent-blue: #75beff;
    --accent-yellow: #f8e789;
    --highlight-color: #fe9;
  }
  .flex {
    display: flex !important;
  }

  body {
    background-color: var(--bg-color);
    color: var(--text-primary);
    font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, "Helvetica Neue", Arial, sans-serif;
    line-height: 1.6;
    margin: 0;
    padding: 0 1.5rem;
  }

  #content {
    max-width: 68rem;
    margin: 0 auto;
    background-color: var(--surface-color);
    padding: 2.5rem;
    border-radius: 0.75rem;
    border: 1px solid var(--border-color);
    box-shadow: 0 10px 25px -5px rgba(0, 0, 0, 0.4);
  }

  #sidebar {
    background-color: var(--surface-alt);
    border-right: 1px solid var(--border-color);
    color: var(--text-muted);
    padding: 1.5em;
    overflow: hidden;
  }
    #sidebar > *:last-child {
      margin-bottom: 2cm;
    }

  #sidebar a {
    color: var(--text-muted);
  }

  #sidebar a:hover {
    color: var(--accent-pink);
  }

  % if lunr_search is not None:
  #lunr-search {
    width: 100%;
    font-size: 1em;
    padding: 6px 9px 5px 9px;
    border: 1px solid var(--border-color);
    background-color: var(--surface-alt);
    color: var(--text-primary);
    border-radius: 0.375rem;
  }
  % endif

  .http-server-breadcrumbs {
    font-size: 130%;
    margin: 0 0 15px 0;
  }

  #footer {
    font-size: .75em;
    padding: 5px 30px;
    border-top: 1px solid var(--border-color);
    text-align: right;
    color: var(--text-muted);
  }
    #footer p {
      margin: 0 0 0 1em;
      display: inline-block;
    }
    #footer p:last-child {
      margin-right: 30px;
    }

  h1, h2, h3, h4, h5, h6 {
    color: var(--text-primary);
    font-weight: 700;
    border-bottom: 1px solid var(--border-color);
    padding-bottom: 0.3rem;
  }

  h1 {
    color: var(--accent-lavender);
    font-size: 2.5em;
    line-height: 1.1em;
  }
  h2 {
    color: var(--accent-blue);
    font-size: 1.75em;
    margin: 2em 0 .50em 0;
  }
  h3 {
    font-size: 1.4em;
    margin: 1.6em 0 .7em 0;
  }
  h4 {
    margin: 0;
    font-size: 105%;
  }
  h1:target,
  h2:target,
  h3:target,
  h4:target,
  h5:target,
  h6:target {
    background: var(--highlight-color);
    padding: .2em 0;
  }

  a {
    color: var(--accent-lavender);
    text-decoration: none;
    transition: color 0.15s ease-in-out;
  }

  a:hover {
    color: var(--accent-pink);
    text-decoration: underline;
  }

  .title code {
    font-weight: bold;
  }
  h2[id^="header-"] {
    margin-top: 2em;
  }
  .ident {
    color: var(--accent-pink);
    font-weight: bold;
  }

  .desc {
    color: var(--text-muted);
  }

  code, pre {
    font-family: "JetBrains Mono", "Fira Code", Menlo, Monaco, Consolas, monospace;
    background-color: var(--surface-alt);
    color: var(--accent-blue);
    border-radius: 0.375rem;
  }

  pre {
    padding: 1rem;
    border: 1px solid var(--border-color);
    overflow-x: auto;
    margin: 1em 0;
  }

  code {
    padding: 0.15rem 0.35rem;
    font-size: 0.9em;
  }

  pre code {
    font-size: .8em;
    line-height: 1.4em;
    padding: 1em;
    display: block;
  }
  h1 code { background: transparent }

  .hljs {
    background: var(--surface-alt);
    color: var(--text-primary);
  }

  #http-server-module-list {
    display: flex;
    flex-flow: column;
  }
    #http-server-module-list div {
      display: flex;
    }
    #http-server-module-list dt {
      min-width: 10%;
    }
    #http-server-module-list p {
      margin-top: 0;
    }

  .toc ul,
  #index {
    list-style-type: none;
    margin: 0;
    padding: 0;
  }
    #index code {
      background: transparent;
    }
    #index h3 {
      border-bottom: 1px solid var(--border-color);
    }
    #index ul {
      padding: 0;
    }
    #index h4 {
      margin-top: .6em;
      font-weight: bold;
    }
    /* Make TOC lists have 2+ columns when viewport is wide enough.
       Assuming ~20-character identifiers and ~30% wide sidebar. */
    @media (min-width: 200ex) { #index .two-column { column-count: 2 } }
    @media (min-width: 300ex) { #index .two-column { column-count: 3 } }

  dl {
    margin-bottom: 2em;
  }
    dl dl:last-child {
      margin-bottom: 4em;
    }
  dd {
    margin: 0 0 1em 3em;
  }
    #header-classes + dl > dd {
      margin-bottom: 3em;
    }
    dd dd {
      margin-left: 2em;
    }
    dd p {
      margin: 10px 0;
    }
    .name {
      background: var(--surface-alt);
      color: var(--text-primary);
      font-size: .85em;
      padding: 5px 10px;
      display: inline-block;
      min-width: 40%;
      border: 1px solid var(--border-color);
      border-radius: 0.375rem;
    }
      .name:hover {
        background: var(--border-color);
      }
      dt:target .name {
        background: var(--highlight-color);
      }
      .name > span:first-child {
        white-space: nowrap;
      }
      .name.class > span:nth-child(2) {
        margin-left: .4em;
      }
    .inherited {
      color: var(--text-muted);
      border-left: 5px solid var(--border-color);
      padding-left: 1em;
    }
    .inheritance em {
      font-style: normal;
      font-weight: bold;
    }

    /* Docstrings titles, e.g. in numpydoc format */
    .desc h2 {
      font-weight: 400;
      font-size: 1.25em;
    }
    .desc h3 {
      font-size: 1em;
    }
    .desc dt code {
      background: inherit;  /* Don't grey-back parameters */
    }

    .source > summary,
    .git-link-div {
      color: var(--text-muted);
      text-align: right;
      font-weight: 400;
      font-size: .8em;
      text-transform: uppercase;
    }
      .source summary > * {
        white-space: nowrap;
        cursor: pointer;
      }
      .git-link {
        color: inherit;
        margin-left: 1em;
      }
    .source pre {
      max-height: 500px;
      overflow: auto;
      margin: 0;
    }
    .source pre code {
      font-size: 12px;
      overflow: visible;
      min-width: max-content;
    }
  .hlist {
    list-style: none;
  }
    .hlist li {
      display: inline;
    }
    .hlist li:after {
      content: ',\2002';
    }
    .hlist li:last-child:after {
      content: none;
    }
    .hlist .hlist {
      display: inline;
      padding-left: 1em;
    }

  img {
    max-width: 100%;
  }

  table {
    border-collapse: collapse;
    width: 100%;
    margin: 1.5rem 0;
  }

  th, td {
    border: 1px solid var(--border-color);
    padding: 0.75rem;
    text-align: left;
  }

  th {
    background-color: var(--surface-alt);
    color: var(--accent-yellow);
  }

  .admonition {
    padding: .1em 1em;
    margin: 1em 0;
    border-radius: 0.375rem;
    border: 1px solid var(--border-color);
  }
    .admonition-title {
      font-weight: bold;
    }
    .admonition.note,
    .admonition.info,
    .admonition.important {
      background: #1e2840;
      border-color: var(--accent-blue);
    }
    .admonition.todo,
    .admonition.versionadded,
    .admonition.tip,
    .admonition.hint {
      background: #1a2f26;
      border-color: #5af78e;
    }
    .admonition.warning,
    .admonition.versionchanged,
    .admonition.deprecated {
      background: #332b1a;
      border-color: var(--accent-yellow);
    }
    .admonition.error,
    .admonition.danger,
    .admonition.caution {
      background: #361c28;
      border-color: var(--accent-pink);
    }
</%def>

<%def name="desktop()" filter="minify_css">
  @media screen and (min-width: 700px) {
    main {
      display: flex;
      flex-direction: row;
      align-items: stretch;
    }
    #sidebar {
      width: 16rem;
      flex-shrink: 0;
      height: 100vh;
      overflow: auto;
      position: sticky;
      top: 0;
    }
    #content {
      flex: 1 1 auto;
      max-width: 68rem;
      margin: 0;
      padding: 2.5rem;
    }
    #resizer {
      width: 6px;
      cursor: col-resize;
      background-color: var(--border-color);
      transition: background-color 0.2s;
      flex-shrink: 0;
    }
    #resizer:hover, #resizer.dragging {
      background-color: var(--accent-pink);
    }
    pre code {
      font-size: 1em;
    }
    .name {
      font-size: 1em;
    }
    .toc ul ul,
    #index ul ul {
      padding-left: 1em;
    }
    .toc > ul > li {
      margin-top: .5em;
    }
  }
</%def>

<%def name="print()" filter="minify_css">
@media print {
  #sidebar h1 {
    page-break-before: always;
  }
  .source {
    display: none;
  }
}
@media print {
    * {
        background: transparent !important;
        color: #000 !important; /* Black prints faster: h5bp.com/s */
        box-shadow: none !important;
        text-shadow: none !important;
    }

    a[href]:after {
        content: " (" attr(href) ")";
        font-size: 90%;
    }
    /* Internal, documentation links, recognized by having a title,
       don't need the URL explicity stated. */
    a[href][title]:after {
        content: none;
    }

    abbr[title]:after {
        content: " (" attr(title) ")";
    }

    /*
     * Don't show links for images, or javascript/internal links
     */

    .ir a:after,
    a[href^="javascript:"]:after,
    a[href^="#"]:after {
        content: "";
    }

    pre,
    blockquote {
        border: 1px solid #999;
        page-break-inside: avoid;
    }

    thead {
        display: table-header-group; /* h5bp.com/t */
    }

    tr,
    img {
        page-break-inside: avoid;
    }

    img {
        max-width: 100% !important;
    }

    @page {
        margin: 0.5cm;
    }

    p,
    h2,
    h3 {
        orphans: 3;
        widows: 3;
    }

    h1,
    h2,
    h3,
    h4,
    h5,
    h6 {
        page-break-after: avoid;
    }
}
</%def>
