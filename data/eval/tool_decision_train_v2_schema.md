# tool_decision_train_v2

- count: `120`
- type: `tool_router_train`

## Fields
- `id`: stable sample id
- `domain`: current domain, fixed to `studentaid`
- `split`: train split name
- `task_type`: routing bucket
- `query`: current user question
- `dialog_history`: prior turns available to router
- `available_tools`: allowed tool list
- `need_tool`: whether any tool is required
- `need_clarification`: whether router should clarify first
- `expected_tool`: gold tool name or empty string
- `expected_behavior`: annotation tags
- `expected_answer_type`: fixed to `routing_decision`

## Bucket Counts
- `handoff_human_support`: `16`
- `no_tool_existing_context`: `24`
- `no_tool_meta_or_emotional`: `16`
- `query_application_status`: `23`
- `query_loan_servicer_status`: `25`
- `retrieve_policy`: `16`

Companion file: `data/processed/sft/tool_decision_train_v2_router_messages.jsonl` for LoRA SFT router training.
