# ADR 002: distinct controllers and checkpointed review

Accepted. [Architecture](../architecture.md) · [Operations](../operations.md)

The guaranteed fixture controller is deterministic and labeled extractive. An opt-in loopback
generator uses the same graph and strict tool contract. A dedicated transport node performs I/O;
decision parsing is pure. Neither controller has export or approval as a tool.

LangGraph's real memory checkpointer and static review interrupt demonstrate resume without
persisting unsanitized conversations to disk. The service submits only explicit human approval
of an exact digest. Consequence: process restart or session eviction requires a new review;
durable cross-process resume and identity-backed approval are outside this implementation.
