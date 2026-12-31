# Belief revision for LLM agents (DBR)

Research on how LLM agents decide what leaves, enters and is written to memory, based on Data-oriented Belief Revision (Paglieri). Independent research by Felipe Luiz Bill; the papers are to be released as preprints on TechRxiv.

| Folder | Content | Status |
|---|---|---|
| `study1-forgetting-contraction/` | Study 1: what leaves the context (forgetting, contraction, compaction). Systematic mapping, protocol and results. | Mapping done ([list of the 279 studies](study1-forgetting-contraction/mapping/README.md)) |
| `study2-focus-selection/` | Study 2: what enters the context from heterogeneous sources (focus and selection by credibility). | Mapping protocol v1, to run |
| `study3-knowledge-extraction/` | Study 3: extraction and consolidation of formal knowledge from the agent's final context. | Mapping protocol v1, to run |
| `study4-embedding-contrast/` | Study 4: support and contrast between context blocks (the input of credibility) computed from embeddings: four methods against classification by the LLM provider, compared by AUC and by agent performance on SWE-bench. | Experimental protocol v1, to run; synthetic pilot done |
| `benchmark-obsolescence/` | Benchmark shared by Studies 1 to 4: code-agent tasks with natural and planted obsolescence, and chunk pairs labelled as support, contrast or neutral, with and without numeric values (mapping of existing benchmarks and construction protocol). | Protocol v2, to run |

Build any `.tex`: `pdflatex <file>`, `bibtex <file>`, then `pdflatex` twice.
