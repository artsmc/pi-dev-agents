# Large-Document Retrieval via PageIndex

PageIndex (MCP server `pageindex`, reachable through the `mcp` tool) indexes a PDF or
Markdown file once, then serves its hierarchical section tree and per-section content —
so you pull only the sections you need instead of reading the whole file.

**Measured (50KB / 1,308-line README):** full read = 50KB (hits pi's Read truncation);
targeted fetch of 2 relevant sections = 2.5KB (~95% reduction). One-time index cost ≈ 8s.

## When to use

- Doc **> ~20KB**, **stable** (approved specs, vendor docs, big READMEs, PDFs), and
  queried **for sections** rather than read cover-to-cover
- PDFs (pi's Read can't parse them; PageIndex can)
- Repeat access across a phase: index once, fetch sections per task

## When NOT to use

- Small files (< 20KB) — just `Read` them
- Files that change often (memory-bank files, active code) — the index goes stale
- Never request the **full document structure** of a big doc in one call — the tree
  with summaries can be LARGER than the file itself (measured: 68KB tree for a 50KB doc)

## Calls (via the `mcp` tool)

```
mcp({ tool: "pageindex_pageindex_index_document",       args: { path: "/abs/path/doc.md" } })
  → { doc_id: "...", status: "indexed" }

mcp({ tool: "pageindex_pageindex_list_documents" })            # what's already indexed
mcp({ tool: "pageindex_pageindex_get_document",          args: { doc_id } })   # metadata only
mcp({ tool: "pageindex_pageindex_get_document_structure", args: { doc_id } })  # ⚠ big for big docs
mcp({ tool: "pageindex_pageindex_get_page_content",      args: { doc_id, pages: "312-334" } })
```

Workflow: `list_documents` (reuse an existing index) → index if missing → skim structure
top levels for the line numbers/pages of the target section → `get_page_content` for
just that range. Re-index after the source file is edited.
