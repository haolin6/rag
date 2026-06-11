# AgentMockInterview-Informed Goal Plan

## Goal

Upgrade the public-service policy customer-support project into a locally demoable full-stack Agent project with a real review loop, model-tiering plan, eval gates, and evidence-safe interview materials.

## Phase 1: Multi-Agent Review Loop

Deliverables:

- `src/review/multiagent_review.py`
- `src/runtime/engine.py::run_with_review`
- `src/runtime/cli.py chat --review-loop`
- `data/eval/multiagent_review_v1.jsonl`

Acceptance:

- `eval-review` runs successfully.
- `unsupported_claim_detection_accuracy = 1.0`
- `review_override_count >= 2`
- `exact_expectation_pass_rate = 1.0`

## Phase 2: Web Demo

Deliverables:

- `src/web/app.py`
- `web/static/index.html`
- `web/static/app.js`
- `web/static/styles.css`

Acceptance:

- `GET /api/health` returns `status=ok`.
- `POST /api/chat` returns router decision, final response, citations, and review verdict.
- Local demo is available at `http://127.0.0.1:8000`.

## Phase 3: Model Tiering and Claim Boundary

Deliverables:

- `docs/model_tiering_and_cost_control.md`
- `docs/multiagent_review_loop_design.md`
- `docs/context_memory_skills_mcp_notes.md`
- `AGENTS.md`
- Updated verification and interview notes.

Acceptance:

- The docs state that online large-model training is not needed for this stage.
- Stronger API/local models are positioned as gated upgrades, not default requirements.
- Unsafe claims are explicitly listed.

## Phase 4: Regression

Acceptance:

- Python compile check passes for changed source modules.
- `eval-review` passes.
- Existing `eval-router` and `eval-agent` still run in the project venv.
- FastAPI endpoint smoke test passes.

## Phase 5: Interview Use

Acceptance:

- The project can be described as: routed-agent + RAG + reviewer multi-agent loop + Web demo + eval gates.
- The boundary is clear: not production-grade, not online large-model training, not strict broad-domain generalization.
- Any metric or claim maps to a file under `reports/`, `data/eval/`, `docs/`, or source code.
