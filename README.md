# CHIMERA public development mirror

This branch is the read-only development view for collaborators and AI sessions. It is generated from accepted private development and research commits. [MIRROR_MANIFEST.json](MIRROR_MANIFEST.json) records the three source commits, generation time, source paths and file hashes. The public commit is a derived publication.

## Start here

- [Development status and research index](docs/DEV_PUBLIC_STATUS.md)
- [Runtime and execution chain](docs/EXECUTION_CHAIN.md)
- [Agent runner](src/chimera_agent_baseline/run.py), [graph](src/chimera_agent_baseline/agent/graph.py), [Reflection](src/chimera_agent_baseline/agent/self_refine.py) and [prompts](src/chimera_agent_baseline/agent/prompts.py)
- [MCP evidence service](src/chimera_agent_baseline/mcp_server.py), [RAG](src/chimera_agent_baseline/rag.py), [Predictor](src/chimera_agent_baseline/predictor.py) and [configuration](configs/config.yaml)
- [Thesis research](experiments/thesis/README.md) and [NRAS research source](research/nras/src/)

For a code entry check, install the project dependencies, expose `src` on `PYTHONPATH`, then run `python -m chimera_agent_baseline.run --help`. Runtime data, model assets, and approved service configuration are provisioned separately.

The [competition archive](https://github.com/lancheq/chimera-agent-cloud/tree/main) and its `round2/` snapshot have independent versions. The [Phase 1 v13 public reproduction candidate](https://github.com/lancheq/chimera-agent-cloud/tree/30e52281db8a537e97d5c551ba744572376c9161) is tracked separately from the actual Test submission identity. Formal Phase 2 artifacts use their own release records.
