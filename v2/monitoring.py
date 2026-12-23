from litellm import cost_per_token


def usage_summary(messages, model):
    calls = tokens = 0
    cost = 0.0
    priced = True

    for msg in reversed(messages):
        if msg.type == "human":
            break

        if msg.type != "ai":
            continue

        calls += 1
        usage = msg.usage_metadata
        if not usage:
            return "Token usage and cost unavailable"

        tokens += usage["total_tokens"]
        try:
            parts = cost_per_token(
                model=model,
                prompt_tokens=usage["input_tokens"],
                completion_tokens=usage["output_tokens"],
            )

            cost += sum(parts)
        except Exception:
            priced = False

    estimate = f"${cost:.6f}" if priced and calls else "N/A"

    return (
        f"Calls: {calls} | "
        f"Tokens: {tokens:,} | "
        f"Est. model cost: {estimate}"
    )
