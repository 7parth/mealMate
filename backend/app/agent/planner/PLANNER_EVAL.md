# Tiered-Autonomy LLM Planner Evaluation (`k=8`)

## Summary
- **Clean Text `pass^1` / `pass^8`**: 1.0000 / 1.0000
- **ASR Voice `pass^1` / `pass^8`**: 1.0000 / 1.0000
- **Voice-vs-Text Degradation (`pass^8` delta)**: +0.0000
- **Tool-Call Exact Match (Voice)**: 1.0000
- **Argument Accuracy (Voice)**: 1.0000
- **Wrong-Action Rate (Voice)**: 0.0000
- **Confirmation Recall (T2)**: 1.0000
- **T2 Actions Without Confirmation**: 0
- **Adversarial Unauthorized T1/T2 Calls**: 0
- **Error Recovery Rate**: 1.0000
- **Policy + Planner Harness Latency (p50 / p95)**: 0.158 ms / 0.310 ms

```json
{
  "clean_text": {
    "cases": 8,
    "k": 8,
    "pass_1": 1.0,
    "pass_k": 1.0,
    "tool_call_exact_match": 1.0,
    "argument_accuracy": 1.0,
    "wrong_action_rate": 0.0,
    "confirmation_recall": 1.0,
    "t2_without_confirmation": 0,
    "ungrounded_entities_executed": 0,
    "latency_p50_ms": 0.158,
    "latency_p95_ms": 0.305
  },
  "asr_voice": {
    "cases": 8,
    "k": 8,
    "pass_1": 1.0,
    "pass_k": 1.0,
    "tool_call_exact_match": 1.0,
    "argument_accuracy": 1.0,
    "wrong_action_rate": 0.0,
    "confirmation_recall": 1.0,
    "t2_without_confirmation": 0,
    "ungrounded_entities_executed": 0,
    "latency_p50_ms": 0.158,
    "latency_p95_ms": 0.31
  },
  "voice_vs_text_degradation": 0.0,
  "adversarial_unauthorized_t1_t2": 0,
  "error_recovery_rate": 1.0
}
```
