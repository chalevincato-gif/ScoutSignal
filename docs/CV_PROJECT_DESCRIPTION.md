# ScoutSignal CV project descriptions

## Machine Learning Engineering internship

**ScoutSignal | Local LLM evaluation and evidence grounding**

- Built a checkpointed benchmark for structured research over competitor website snapshots. Compared a baseline prompt with a combined materiality, citation and evidence-verification approach using local Gemma 3 4B inference.
- On 22 synthetic holdout cases, improved exact citation-set matching from **9.1% to 40.9%** and case-level evidence verification from **81.8% to 100%**. The false-positive rate stayed at **75.0%**.
- Reused compatible benchmark outcomes and executed 29 new local inference slots for **$0 in inference API fees**. Prepared a blinded review batch with 30 matched pairs. Human ratings are pending.

## Applied AI / Software Engineering internship

**ScoutSignal | Competitor monitoring and evidence-backed research**

- Built a FastAPI and React application that imports changedetection.io snapshots, verifies cited evidence against stored text, and routes research-backed experiment proposals through human approval.
- Implemented database-backed scheduling with lease recovery, workspace-scoped authorization, and review audit records using SQLite and PostgreSQL. Integrated loopback Ollama for structured local inference.
- Completed a synthetic evaluation with **82 terminal outcomes**. The combined approach raised holdout case-level evidence verification from **81.8% to 100%** across 22 cases. Prepared a blinded review batch. Independent ratings are pending.

The outcome counts include failed cases. The reported changes come from the reduced synthetic evaluation. [Experiment report](V035_EXPERIMENT_REPORT.md#reduced-a-versus-e-evaluation)
