# CrewAI Pipeline Project

## Pipeline Overview
This project implements a simple two-stage pipeline using CrewAI:

1. **ResearchCrew**: gathers information for a given topic.
2. **AnalysisCrew**: analyzes the research output and generates an analysis report.

Execution flow:

`research -> analysis`

The pipeline is orchestrated in `pipeline.py` with retry logic, checkpointing, and resume support.

## Installation
Install dependencies:

```bash
pip install -r requirements.txt
```

## Setup
1. Copy environment template:

```bash
copy .env.example .env
```

2. Open `.env` and set your OpenAI API key:

```env
OPENAI_API_KEY=your_real_api_key
```

## Usage
Basic run:

```bash
python pipeline.py
```

Run with explicit topic:

```bash
python pipeline.py --topic "your topic"
```

Run with resume enabled:

```bash
python pipeline.py --resume --topic "your topic"
```

Force rerun from scratch:

```bash
python pipeline.py --no-resume --topic "your topic"
```

## Resume and `checkpoint.json`
The pipeline writes stage checkpoints into `checkpoint.json` using this structure:

```json
{
  "research": {
    "data": "...",
    "timestamp": "2026-04-08T18:30:00+00:00",
    "status": "completed"
  },
  "analysis": {
    "data": "...",
    "timestamp": "2026-04-08T18:31:00+00:00",
    "status": "completed"
  }
}
```

Behavior:

- If `--resume` is used (or default resume behavior), completed stages are skipped.
- Failed stages are stored with `status: "failed"` and can be retried on next run.
- If `--no-resume` is used, old checkpoints are cleared before running.

## Example Outputs
On success, the pipeline generates:

- `checkpoint.json` (stage-level state)
- `pipeline_result.json` (final output payload)
- Console summary similar to:

```text
[STARTED] Research stage for topic: artificial intelligence in healthcare
[COMPLETED] Research stage
[STARTED] Analysis stage
[COMPLETED] Analysis stage
[COMPLETED] Pipeline

=== Execution Summary ===
Topic: artificial intelligence in healthcare
Resume mode: True
Status: SUCCESS
Result saved to: pipeline_result.json
```

## Troubleshooting
### 1) `ImportError: cannot import name 'LLM' from 'crewai'`
Cause: installed `crewai` version may not expose `LLM` in the expected location.

Try:

- Upgrade dependencies:

```bash
pip install --upgrade crewai langchain pydantic
```

- If issue persists, align `crews.py` with your installed CrewAI API version.

### 2) Missing API key
If you see authentication or API errors:

- Ensure `.env` exists.
- Ensure `OPENAI_API_KEY` is set correctly.

### 3) Resume not behaving as expected
- Check `checkpoint.json` stage `status` values.
- Use `--no-resume` to clear stale state and rerun cleanly.

## Challenges and Solutions
- **CrewAI version mismatch (`LLM` import error)**: removed hard dependency on `LLM` import path and aligned crew construction with the installed CrewAI interface.
- **No local API key during testing**: added a safe fallback path so pipeline orchestration, retry, checkpointing, and resume flow can still be validated end-to-end without exposing any secret.
- **Resume reliability**: stage status is persisted in `checkpoint.json`, and only `status: "completed"` is considered skippable to avoid false resume states after failures.


